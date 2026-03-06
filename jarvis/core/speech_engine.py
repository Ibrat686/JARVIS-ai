"""
jarvis/core/speech_engine.py
Speech-to-text engine using sounddevice + Google Web Speech API.
Falls back to PyAudio if sounddevice is unavailable.

Auto-calibrates microphone threshold on startup.
"""

from __future__ import annotations

import io
import queue
import threading
import time
import wave

from jarvis.config import settings
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

# ------------------------------------------------------------------ #
#  Detect audio backend
# ------------------------------------------------------------------ #
_BACKEND = None

try:
    import sounddevice as _sd
    import numpy as _np
    import speech_recognition as _sr
    _BACKEND = "sounddevice"
    log.info("Audio backend: sounddevice")
except ImportError:
    pass

if _BACKEND is None:
    try:
        import pyaudio as _pa  # noqa
        import speech_recognition as _sr
        _BACKEND = "pyaudio"
        log.info("Audio backend: PyAudio")
    except ImportError:
        pass

if _BACKEND is None:
    log.warning(
        "No audio backend — microphone disabled. "
        "Run:  pip install sounddevice numpy"
    )


class SpeechEngine:
    """
    Continuous microphone listener.
    Detects speech above a dynamic threshold, sends to Google STT,
    and calls on_text(recognised_text) callback.
    """

    def __init__(self, on_text: callable, on_error: callable | None = None) -> None:
        self._on_text = on_text
        self._on_error = on_error or (lambda e: log.warning("Speech: %s", e))
        self._stop_event = threading.Event()
        self._muted = threading.Event()   # set = mic suppressed (TTS playing)
        self._thread: threading.Thread | None = None
        self._threshold: int = 20   # will be auto-calibrated

        if _BACKEND in ("sounddevice", "pyaudio"):
            self._recogniser = _sr.Recognizer()

        log.info("SpeechEngine ready (backend=%s)", _BACKEND or "none")

    # ---------------------------------------------------------------- #
    #  Public API
    # ---------------------------------------------------------------- #

    def start(self) -> None:
        if _BACKEND is None:
            self._on_error("No audio backend. Install: pip install sounddevice numpy")
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        target = self._sd_loop if _BACKEND == "sounddevice" else self._pa_loop
        self._thread = threading.Thread(target=target, daemon=True)
        self._thread.start()
        log.info("SpeechEngine started (%s).", _BACKEND)

    def stop(self) -> None:
        self._stop_event.set()
        log.info("SpeechEngine stopped.")

    def mute(self) -> None:
        """Suppress recognition while TTS is playing (prevents echo feedback)."""
        self._muted.set()

    def unmute(self) -> None:
        """Resume recognition after TTS finishes."""
        self._muted.clear()

    @property
    def is_running(self) -> bool:
        return (
            _BACKEND is not None
            and bool(self._thread)
            and self._thread.is_alive()
            and not self._stop_event.is_set()
        )

    # ---------------------------------------------------------------- #
    #  sounddevice loop  (primary backend)
    # ---------------------------------------------------------------- #

    def _sd_loop(self) -> None:
        import sounddevice as sd
        import numpy as np

        RATE = 16000
        CHANNELS = 1
        CHUNK = 512           # ~32ms per chunk for responsive detection

        audio_q: queue.Queue = queue.Queue()

        def _cb(indata, frames, time_info, status):
            audio_q.put(indata.copy())

        try:
            with sd.InputStream(
                samplerate=RATE, channels=CHANNELS,
                dtype="int16", blocksize=CHUNK, callback=_cb,
            ):
                # --- Auto-calibrate threshold ---
                # Wait 1s first so startup TTS doesn't skew calibration
                log.info("Calibrating microphone (wait 1s)…")
                time.sleep(1.0)
                while not audio_q.empty():
                    audio_q.get_nowait()

                calibration_chunks = []
                deadline = time.time() + 2.0
                while time.time() < deadline:
                    try:
                        chunk = audio_q.get(timeout=0.1)
                        rms = int(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
                        calibration_chunks.append(rms)
                    except queue.Empty:
                        pass

                if calibration_chunks:
                    # Use median (not percentile 80) to avoid TTS spikes
                    noise_floor = int(np.median(calibration_chunks))
                    # threshold = noise + small offset, capped at 80
                    self._threshold = min(max(noise_floor + 15, 12), 80)

                log.info(
                    "Mic calibrated — noise_floor=%d  threshold=%d",
                    noise_floor if calibration_chunks else 0,
                    self._threshold,
                )

                # Clear stale audio
                while not audio_q.empty():
                    audio_q.get_nowait()

                # --- Continuous listen loop ---
                while not self._stop_event.is_set():
                    frames_buf: list = []
                    silence_count = 0

                    SILENCE_FRAMES = int(1.5 * RATE / CHUNK)  # 1.5s silence → end
                    MAX_FRAMES = int(10 * RATE / CHUNK)        # 10s max phrase

                    # Wait for voice activity
                    triggered = False
                    while not self._stop_event.is_set():
                        try:
                            chunk = audio_q.get(timeout=0.05)
                        except queue.Empty:
                            continue
                        rms = int(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
                        if rms > self._threshold:
                            triggered = True
                            frames_buf.append(chunk)
                            break

                    if not triggered:
                        continue

                    # Capture until silence
                    while not self._stop_event.is_set():
                        try:
                            chunk = audio_q.get(timeout=0.05)
                        except queue.Empty:
                            silence_count += 1
                            if silence_count >= SILENCE_FRAMES:
                                break
                            continue

                        rms = int(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
                        frames_buf.append(chunk)

                        if rms < self._threshold:
                            silence_count += 1
                        else:
                            silence_count = 0

                        if silence_count >= SILENCE_FRAMES or len(frames_buf) >= MAX_FRAMES:
                            break

                    if len(frames_buf) < 3:   # too short, ignore
                        continue

                    # Convert to WAV and send to Google STT
                    pcm = np.concatenate(frames_buf, axis=0).tobytes()
                    wav_buf = io.BytesIO()
                    with wave.open(wav_buf, "wb") as wf:
                        wf.setnchannels(CHANNELS)
                        wf.setsampwidth(2)
                        wf.setframerate(RATE)
                        wf.writeframes(pcm)
                    wav_buf.seek(0)

                    try:
                        audio_obj = _sr.AudioData(wav_buf.read(), RATE, 2)
                        text = self._recogniser.recognize_google(
                            audio_obj, language=settings.SPEECH_LANGUAGE
                        )
                        if text:
                            if self._muted.is_set():
                                log.debug("STT suppressed (TTS active): %r", text)
                            else:
                                log.info("Recognised: %r", text)
                                self._on_text(text)
                    except _sr.UnknownValueError:
                        pass
                    except _sr.RequestError as exc:
                        self._on_error(f"STT API error: {exc}")

        except Exception as exc:
            self._on_error(f"Microphone error: {exc}")
            log.exception("sounddevice loop crashed")

    # ---------------------------------------------------------------- #
    #  PyAudio loop  (fallback)
    # ---------------------------------------------------------------- #

    def _pa_loop(self) -> None:
        try:
            with _sr.Microphone() as source:
                self._recogniser.adjust_for_ambient_noise(source, duration=1.5)
                log.info("PyAudio mic calibrated.")
                while not self._stop_event.is_set():
                    try:
                        audio = self._recogniser.listen(
                            source, timeout=5, phrase_time_limit=10
                        )
                        text = self._recogniser.recognize_google(
                            audio, language=settings.SPEECH_LANGUAGE
                        )
                        if text:
                            if self._muted.is_set():
                                log.debug("STT suppressed (TTS active): %r", text)
                            else:
                                log.info("Recognised: %r", text)
                                self._on_text(text)
                    except _sr.WaitTimeoutError:
                        pass
                    except _sr.UnknownValueError:
                        pass
                    except _sr.RequestError as exc:
                        self._on_error(f"STT API error: {exc}")
        except OSError as exc:
            self._on_error(f"Microphone error: {exc}")
