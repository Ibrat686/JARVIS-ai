"""
jarvis/commands/tv_commands.py
Smart TV control commands.
"""

from __future__ import annotations

import re

from jarvis.core.command_router import CommandResult, CommandRouter
from jarvis.services.tv_service import TVService
from jarvis.utils.logger import get_logger

log = get_logger(__name__)


def register(router: CommandRouter) -> None:
    tv = TVService()

    @router.register(r"(?:tv |television )?power on(?: tv| television)?")
    def _h_on(m: re.Match) -> CommandResult:
        ok, msg = tv.power_on()
        return CommandResult(reply=msg, success=ok, action="tv_power_on")

    @router.register(r"(?:tv |television )?(?:power off|turn off)(?: tv| television)?")
    def _h_off(m: re.Match) -> CommandResult:
        ok, msg = tv.power_off()
        return CommandResult(reply=msg, success=ok, action="tv_power_off")

    @router.register(r"tv volume up")
    def _h_vol_up(m: re.Match) -> CommandResult:
        ok, msg = tv.volume_up()
        return CommandResult(reply=msg, success=ok, action="tv_vol_up")

    @router.register(r"tv volume down")
    def _h_vol_down(m: re.Match) -> CommandResult:
        ok, msg = tv.volume_down()
        return CommandResult(reply=msg, success=ok, action="tv_vol_down")

    @router.register(r"open youtube on (?:the )?tv")
    def _h_yt(m: re.Match) -> CommandResult:
        ok, msg = tv.open_youtube()
        return CommandResult(reply=msg, success=ok, action="tv_youtube")

    log.info("TV commands registered.")
