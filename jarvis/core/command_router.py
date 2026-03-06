"""
jarvis/core/command_router.py
Maps spoken / typed commands to handler functions.
Returns a CommandResult with a text reply and optional TTS text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from jarvis.utils.helpers import sanitize_command
from jarvis.utils.logger import get_logger

log = get_logger(__name__)


@dataclass
class CommandResult:
    reply: str
    speak: str = ""
    action: str = ""          # optional machine-readable action tag
    success: bool = True

    def __post_init__(self):
        if not self.speak:
            # Default TTS text = reply (strip markdown/code blocks)
            self.speak = re.sub(r"```.*?```", "", self.reply, flags=re.DOTALL).strip()


Route = tuple[re.Pattern, Callable[[re.Match], CommandResult]]


class CommandRouter:
    """
    Central dispatcher.  Modules register their routes via `register`.
    The router tries each pattern in order and returns the first match.
    If no command matches, returns None (caller should fall back to AI).
    """

    def __init__(self) -> None:
        self._routes: list[Route] = []

    def register(self, pattern: str) -> Callable:
        """
        Decorator factory.  Usage::

            @router.register(r"open (.+)")
            def handler(m: re.Match) -> CommandResult:
                ...
        """
        compiled = re.compile(pattern, re.IGNORECASE)

        def decorator(handler: Callable[[re.Match], CommandResult]) -> Callable:
            self._routes.append((compiled, handler))
            log.debug("Registered command pattern: %s", pattern)
            return handler

        return decorator

    def route(self, text: str) -> CommandResult | None:
        """
        Match *text* against registered patterns.
        Returns CommandResult or None if no pattern matched.
        """
        clean = sanitize_command(text)
        log.info("Routing: %r", clean)
        for pattern, handler in self._routes:
            m = pattern.fullmatch(clean)
            if m:
                log.info("Command matched: %r -> %s", clean, pattern.pattern[:60])
                try:
                    return handler(m)
                except Exception as exc:
                    log.exception("Handler error for pattern %s", pattern.pattern)
                    return CommandResult(
                        reply=f"Error executing command: {exc}",
                        success=False,
                    )
        log.info("No pattern matched for: %r -> sending to AI", clean)
        return None
