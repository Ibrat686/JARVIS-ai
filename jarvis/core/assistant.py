"""
jarvis/core/assistant.py
Central Jarvis orchestrator — Ollama offline edition.
AI brain is initialised asynchronously so the GUI stays responsive
even while a model is being downloaded.
"""

from __future__ import annotations

import threading
from typing import Callable

from jarvis.config import settings
from jarvis.core.command_router import CommandResult, CommandRouter
from jarvis.core.speech_engine import SpeechEngine
from jarvis.core.voice_engine import VoiceEngine
from jarvis.utils.logger import get_logger

log = get_logger(__name__)


class Assistant:
    """
    Top-level assistant.

    AI progress / ready / error are reported via three callbacks
    that main.py re-wires to Qt signals after the window is created.
    Access them as:  assistant._cb_progress / _cb_ready / _cb_error
    """

    # GUI / CLI callbacks
    on_reply: Callable[[CommandResult], None] | None = None
    on_listening_changed: Callable[[bool], None] | None = None
    on_log: Callable[[str], None] | None = None

    def __init__(
        self,
        on_ai_progress: Callable[[str], None] | None = None,
        on_ai_ready: Callable[[str], None] | None = None,
        on_ai_error: Callable[[str], None] | None = None,
    ) -> None:
        self.voice = VoiceEngine()
        self.brain = None
        self.router = CommandRouter()
        self._speech = SpeechEngine(
            on_text=self._handle_speech,
            on_error=self._handle_speech_error,
        )
        # Mute microphone while Jarvis speaks (prevents echo feedback loop)
        self.voice.on_speaking_start = self._speech.mute
        self.voice.on_speaking_end = self._speech.unmute

        # Follow-up mode: after wake word alone, next speech is a command
        self._awaiting_command = False
        self._awaiting_timer: threading.Timer | None = None
        self._lock = threading.Lock()
        self._register_commands()

        # Mutable callback slots — main.py can replace these after window init
        self._cb_progress: Callable[[str], None] | None = on_ai_progress
        self._cb_ready: Callable[[str], None] | None = on_ai_ready
        self._cb_error: Callable[[str], None] | None = on_ai_error

        # Start brain init in background
        self._init_thread = threading.Thread(
            target=self._init_brain, daemon=True
        )
        self._init_thread.start()
        log.info("Assistant created — AI brain loading in background.")

    # ---------------------------------------------------------------- #
    #  Brain init (background thread)
    # ---------------------------------------------------------------- #

    def _init_brain(self) -> None:
        try:
            from jarvis.core.ai_brain import AIBrain

            def _progress(msg: str) -> None:
                if self._cb_progress:
                    self._cb_progress(msg)

            brain = AIBrain(progress_cb=_progress)
            self.brain = brain
            log.info("AIBrain ready — model: %s", brain.model_name)
            if self._cb_ready:
                self._cb_ready(brain.model_name)
        except Exception as exc:
            log.error("AIBrain init failed: %s", exc)
            if self._cb_error:
                self._cb_error(str(exc))

    # ---------------------------------------------------------------- #
    #  Lifecycle
    # ---------------------------------------------------------------- #

    def start_listening(self) -> None:
        self._speech.start()
        self._emit_listening(True)

    def stop_listening(self) -> None:
        self._speech.stop()
        self._emit_listening(False)

    def shutdown(self) -> None:
        self.stop_listening()
        self.voice.shutdown()
        log.info("Assistant shut down.")

    @property
    def is_listening(self) -> bool:
        return self._speech.is_running

    # ---------------------------------------------------------------- #
    #  Process text (from GUI / API / Telegram)
    # ---------------------------------------------------------------- #

    def process_text(self, text: str) -> CommandResult:
        with self._lock:
            result = self.router.route(text)
            if result is None:
                if self.brain is None:
                    result = CommandResult(
                        reply="AI-движок ещё загружается. Подождите немного.",
                        speak="Подождите, модель ещё загружается.",
                        success=False,
                    )
                else:
                    try:
                        reply = self.brain.chat(text)
                        result = CommandResult(reply=reply)
                    except RuntimeError as exc:
                        result = CommandResult(reply=str(exc), success=False)

        self._emit_reply(result)
        self.voice.speak(result.speak)
        return result

    # ---------------------------------------------------------------- #
    #  Speech callbacks
    # ---------------------------------------------------------------- #

    # Russian STT sometimes transcribes "Jarvis" differently
    _WAKE_VARIANTS = {"jarvis", "джарвис", "жарвис", "jarvis"}

    def _handle_speech(self, text: str) -> None:
        text_lower = text.lower()

        # Follow-up mode: accept command without wake word
        if self._awaiting_command:
            self._cancel_awaiting()
            log.info("Follow-up command: %r", text)
            self._emit_log(f"Voice: {text}")
            self.process_text(text)
            return

        # Check all wake word variants
        wake = settings.WAKE_WORD.lower()
        all_wakes = self._WAKE_VARIANTS | {wake}
        found = next((w for w in all_wakes if w in text_lower), None)
        if not found:
            return

        command = text_lower.split(found, 1)[-1].strip()
        if not command:
            # Wake word alone — enter follow-up mode for 10 seconds
            self.voice.speak("Да? Чем могу помочь?")
            self._start_awaiting()
            return

        log.info("Voice command: %r", command)
        self._emit_log(f"Voice: {command}")
        self.process_text(command)

    def _start_awaiting(self) -> None:
        """Enter follow-up mode: next speech within 10s treated as command."""
        self._awaiting_command = True
        if self._awaiting_timer:
            self._awaiting_timer.cancel()
        self._awaiting_timer = threading.Timer(10.0, self._cancel_awaiting)
        self._awaiting_timer.start()
        log.debug("Follow-up mode: waiting for command (10s)…")

    def _cancel_awaiting(self) -> None:
        self._awaiting_command = False
        if self._awaiting_timer:
            self._awaiting_timer.cancel()
            self._awaiting_timer = None

    def _handle_speech_error(self, message: str) -> None:
        log.error("Speech error: %s", message)
        self._emit_log(f"[Speech error] {message}")

    # ---------------------------------------------------------------- #
    #  Command registration
    # ---------------------------------------------------------------- #

    def _register_commands(self) -> None:
        from jarvis.commands.system_commands import register as r_sys
        from jarvis.commands.file_commands import register as r_file
        from jarvis.commands.web_commands import register as r_web
        from jarvis.commands.phone_commands import register as r_phone
        from jarvis.commands.tv_commands import register as r_tv

        # Order matters: most-specific patterns must be registered FIRST.
        # phone/tv are independent; file & web have specific "найди/открой" patterns
        # that must win over sys's broad "открой\s+(.+)" catch-all.
        r_phone(self.router)
        r_tv(self.router)
        r_file(self.router)   # "открой папку", "найди файл" — before sys's catch-all
        r_web(self.router)    # "открой ютуб/гугл" — before sys's catch-all
        r_sys(self.router)    # general "открой X" / shutdown / volume — LAST
        log.info("All command modules registered.")

    # ---------------------------------------------------------------- #
    #  Emit helpers
    # ---------------------------------------------------------------- #

    def _emit_reply(self, r: CommandResult) -> None:
        if self.on_reply:
            try:
                self.on_reply(r)
            except Exception:
                log.exception("on_reply callback error")

    def _emit_listening(self, state: bool) -> None:
        if self.on_listening_changed:
            try:
                self.on_listening_changed(state)
            except Exception:
                log.exception("on_listening_changed callback error")

    def _emit_log(self, msg: str) -> None:
        if self.on_log:
            try:
                self.on_log(msg)
            except Exception:
                log.exception("on_log callback error")
