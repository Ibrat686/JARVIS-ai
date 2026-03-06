"""
jarvis/core/voice_engine.py
Human-like Text-to-Speech using Microsoft Edge TTS (edge-tts).
Falls back to pyttsx3 if edge-tts is unavailable or offline.

edge-tts uses Microsoft's neural voices — sounds very natural.
Default voice: en-US-GuyNeural (male, natural)
"""

from __future__ import annotations

import asyncio
import io
import os
import queue
import subprocess
import tempfile
import threading

from jarvis.config import settings
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

# Best neural voices (human-like)
EDGE_VOICE = "ru-RU-DmitryNeural"       # natural male Russian
EDGE_VOICE_ALT = "ru-RU-SvetlanaNeural" # alternative female Russian

# Edge-tts rate/pitch tuning
EDGE_RATE = "+0%"     # speed: -20% slower, +20% faster
EDGE_PITCH = "+0Hz"   # pitch: -10Hz deeper, +10Hz higher


def _has_edge_tts() -> bool:
    try:
        import edge_tts  # noqa: F401
        return True
    except ImportError:
        return False


class VoiceEngine:
    """
    Human-like TTS engine.
    Queues text for async playback in a dedicated thread.
    """

    def __init__(self) -> None:
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._use_edge = _has_edge_tts()
        # Callbacks wired by Assistant to mute/unmute the SpeechEngine
        self.on_speaking_start: callable = lambda: None
        self.on_speaking_end: callable = lambda: None

        if self._use_edge:
            log.info("VoiceEngine: using edge-tts (voice=%s)", EDGE_VOICE)
        else:
            log.info("VoiceEngine: using pyttsx3 fallback (rate=%d)", settings.TTS_RATE)

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    # ---------------------------------------------------------------- #
    #  Public API
    # ---------------------------------------------------------------- #

    def speak(self, text: str) -> None:
        """Queue *text* for TTS playback (non-blocking)."""
        if text and text.strip():
            # Strip markdown / code blocks before speaking
            import re
            clean = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
            clean = re.sub(r"`[^`]+`", "", clean)
            clean = re.sub(r"\*+", "", clean)
            clean = clean.strip()
            if clean:
                self._queue.put(clean)
                log.debug("TTS queued: %s…", clean[:50])

    def shutdown(self) -> None:
        self._queue.put(None)
        self._thread.join(timeout=5)
        log.info("VoiceEngine shut down.")

    # ---------------------------------------------------------------- #
    #  Background runner
    # ---------------------------------------------------------------- #

    def _run(self) -> None:
        import time
        while True:
            text = self._queue.get()
            if text is None:
                break
            self.on_speaking_start()   # mute microphone
            try:
                if self._use_edge:
                    self._speak_edge(text)
                else:
                    self._speak_pyttsx3(text)
            except Exception as exc:
                log.warning("TTS error: %s — retrying with pyttsx3", exc)
                try:
                    self._speak_pyttsx3(text)
                except Exception as exc2:
                    log.error("TTS fallback also failed: %s", exc2)
            finally:
                time.sleep(0.8)        # let echo/reverb settle
                self.on_speaking_end() # unmute microphone

    # ---------------------------------------------------------------- #
    #  edge-tts (human-like neural voice)
    # ---------------------------------------------------------------- #

    def _speak_edge(self, text: str) -> None:
        """Synthesise with edge-tts and play with pygame or playsound or ffplay."""
        import edge_tts

        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        tmp_path = tmp.name
        tmp.close()

        async def _synth():
            communicate = edge_tts.Communicate(
                text, EDGE_VOICE, rate=EDGE_RATE, pitch=EDGE_PITCH
            )
            await communicate.save(tmp_path)

        # Run async synthesis in a new event loop
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_synth())
        finally:
            loop.close()

        # Play the mp3 file
        self._play_audio(tmp_path)

        try:
            os.unlink(tmp_path)
        except Exception:
            pass

    def _play_audio(self, path: str) -> None:
        """Play audio file — tries multiple methods."""
        # Method 1: pygame (if available)
        try:
            import pygame
            pygame.mixer.init()
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            import time
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)
            pygame.mixer.music.stop()
            pygame.mixer.quit()
            return
        except ImportError:
            pass
        except Exception:
            pass

        # Method 2: playsound (if available)
        try:
            from playsound import playsound
            playsound(path, block=True)
            return
        except ImportError:
            pass
        except Exception:
            pass

        # Method 3: Windows Media Player via PowerShell
        try:
            script = (
                f'(New-Object Media.SoundPlayer "{path}").PlaySync()'
                if path.endswith(".wav")
                else None
            )
            if not script:
                # For mp3 use wmplayer
                subprocess.run(
                    ["powershell", "-Command",
                     f"$player = New-Object System.Windows.Media.MediaPlayer;"
                     f"$player.Open([uri]'{path}');"
                     f"$player.Play();"
                     f"Start-Sleep -Seconds 10"],
                    timeout=15, capture_output=True
                )
                return
        except Exception:
            pass

        # Method 4: ffplay (from ffmpeg)
        try:
            subprocess.run(
                ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path],
                timeout=30, capture_output=True
            )
            return
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

        # Method 5: Windows default player
        try:
            os.startfile(path)
            import time
            time.sleep(3)  # wait approximately
        except Exception as exc:
            log.error("Could not play audio: %s", exc)

    # ---------------------------------------------------------------- #
    #  pyttsx3 fallback
    # ---------------------------------------------------------------- #

    def _speak_pyttsx3(self, text: str) -> None:
        import pyttsx3
        engine = pyttsx3.init()
        engine.setProperty("rate", settings.TTS_RATE)
        engine.setProperty("volume", settings.TTS_VOLUME)
        # Pick best available voice
        voices = engine.getProperty("voices")
        for v in voices:
            if "zira" in v.name.lower() or "david" in v.name.lower():
                engine.setProperty("voice", v.id)
                break
        engine.say(text)
        engine.runAndWait()
        engine.stop()
