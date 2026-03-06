"""
jarvis/services/ai_service.py
Thin service wrapper used by the API and Telegram bot.
Uses Ollama local LLM — no API keys needed.
"""

from __future__ import annotations

from jarvis.core.ai_brain import AIBrain
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

_brain: AIBrain | None = None


def get_brain() -> AIBrain:
    global _brain
    if _brain is None:
        _brain = AIBrain()
    return _brain


def ask(question: str) -> str:
    """Ask the local LLM a question and return the reply."""
    return get_brain().chat(question)
