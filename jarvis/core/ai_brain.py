"""
jarvis/core/ai_brain.py
AI Brain — uses Ollama local LLM (fully offline).

Manages:
  - model selection / auto-install
  - conversation history (manual context window)
  - synchronous and streaming generation
"""

from __future__ import annotations

from typing import Generator

from jarvis.config import settings
from jarvis.services import ollama_service as ollama
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

SYSTEM_PROMPT = (
    "Ты — Джарвис, продвинутый AI-ассистент для Windows. "
    "Отвечай ВСЕГДА на русском языке, коротко и по делу. "
    "Помогаешь с вопросами, кодом, системными задачами и объяснениями ошибок. "
    "Будь дружелюбным и естественным в речи — как живой человек. "
    "Если пользователь просит открыть приложение или выполнить системное действие, "
    "просто подтверди что выполнил это."
)


class AIBrain:
    """
    Wraps the Ollama local LLM with conversation-history support.
    Supports both synchronous and streaming responses.
    """

    def __init__(self, progress_cb=None) -> None:
        """
        progress_cb(str) — called during model download with status messages.
        """
        self._model: str | None = None
        self._history: list[dict] = []   # {"role": "user"|"assistant", "content": "..."}
        self._context: list | None = None  # Ollama rolling context token IDs

        # Validate Ollama is running
        if not ollama.check_ollama_running():
            raise RuntimeError(
                f"Ollama server is not running at {settings.OLLAMA_HOST}.\n"
                "Please start Ollama: run  `ollama serve`  in a terminal."
            )

        # Ensure a model is available
        model = ollama.ensure_model_installed(progress_cb=progress_cb)
        if not model:
            raise RuntimeError(
                "No Ollama model could be installed. "
                "Check your internet connection or install manually:\n"
                "  ollama pull deepseek-r1"
            )
        self._model = model
        log.info("AIBrain ready (model=%s)", self._model)

    # ---------------------------------------------------------------- #
    #  Public interface
    # ---------------------------------------------------------------- #

    @property
    def model_name(self) -> str:
        return self._model or "unknown"

    def chat(self, user_message: str) -> str:
        """
        Send a user message and return the assistant reply (blocking).
        Raises RuntimeError on failure.
        """
        self._history.append({"role": "user", "content": user_message})
        prompt = self._build_prompt()

        try:
            response = ollama.generate_response(
                prompt=prompt,
                model=self._model,
                system=SYSTEM_PROMPT,
                stream=False,
            )
        except RuntimeError as exc:
            self._history.pop()
            raise

        self._history.append({"role": "assistant", "content": response})
        log.debug("Ollama reply (%d chars): %s…", len(response), response[:80])
        return response

    def stream_chat(self, user_message: str) -> Generator[str, None, None]:
        """
        Streaming version — yields text chunks as they arrive.
        The full reply is appended to history after streaming completes.
        """
        self._history.append({"role": "user", "content": user_message})
        prompt = self._build_prompt()
        full_reply: list[str] = []

        try:
            for chunk in ollama.generate_response(
                prompt=prompt,
                model=self._model,
                system=SYSTEM_PROMPT,
                stream=True,
            ):
                full_reply.append(chunk)
                yield chunk
        except RuntimeError:
            self._history.pop()
            raise

        self._history.append({"role": "assistant", "content": "".join(full_reply)})

    def reset_history(self) -> None:
        """Clear conversation history."""
        self._history.clear()
        self._context = None
        log.info("Conversation history cleared.")

    @property
    def history(self) -> list[dict]:
        return list(self._history)

    # ---------------------------------------------------------------- #
    #  Internal
    # ---------------------------------------------------------------- #

    def _build_prompt(self) -> str:
        """
        Convert history list into a plain-text prompt for Ollama.
        Format:  User: ...\nAssistant: ...\nUser: ...
        """
        parts = []
        for msg in self._history:
            role = "User" if msg["role"] == "user" else "Assistant"
            parts.append(f"{role}: {msg['content']}")
        return "\n".join(parts) + "\nAssistant:"
