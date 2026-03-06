"""
jarvis/commands/phone_commands.py
Android phone control via ADB.
"""

from __future__ import annotations

import re

from jarvis.core.command_router import CommandResult, CommandRouter
from jarvis.services.adb_service import ADBService
from jarvis.utils.logger import get_logger

log = get_logger(__name__)


def register(router: CommandRouter) -> None:
    adb = ADBService()

    @router.register(r"(?:phone |android )?unlock (?:phone|device|screen)")
    def _h_unlock(m: re.Match) -> CommandResult:
        ok, msg = adb.unlock_screen()
        return CommandResult(reply=msg, success=ok, action="phone_unlock")

    @router.register(r"(?:phone )?take (?:a )?screenshot")
    def _h_screenshot(m: re.Match) -> CommandResult:
        ok, msg = adb.take_screenshot()
        return CommandResult(reply=msg, success=ok, action="phone_screenshot")

    @router.register(r"(?:phone )?(?:start |begin )?record (?:screen|video)")
    def _h_record(m: re.Match) -> CommandResult:
        ok, msg = adb.start_screen_record()
        return CommandResult(reply=msg, success=ok, action="phone_record")

    @router.register(r"open (?:app )?([\w\.\s]+) (?:on phone|on android)")
    def _h_open_app(m: re.Match) -> CommandResult:
        app = m.group(1).strip()
        ok, msg = adb.open_app(app)
        return CommandResult(reply=msg, success=ok, action="phone_open_app")

    @router.register(r"phone status")
    def _h_phone_status(m: re.Match) -> CommandResult:
        ok, msg = adb.device_status()
        return CommandResult(reply=msg, success=ok, action="phone_status")

    log.info("Phone commands registered.")
