"""
jarvis/services/tv_service.py
Samsung / LG Smart TV control via REST / WebSocket APIs.
Uses the Samsung SmartThings-style REST endpoint.
"""

from __future__ import annotations

import requests

from jarvis.config import settings
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

TIMEOUT = 5  # seconds


class TVService:
    """
    Basic IP-based TV control.
    Compatible with Samsung Smart TVs (Tizen OS) REST API.
    """

    def __init__(self) -> None:
        self._base = f"http://{settings.TV_IP}:{settings.TV_PORT}/api/v2"
        log.info("TVService initialised (ip=%s, port=%d)", settings.TV_IP, settings.TV_PORT)

    def _key(self, keycode: str) -> tuple[bool, str]:
        """Send a remote key press."""
        url = f"{self._base}/channels/samsung.remote.control"
        payload = {
            "method": "ms.remote.control",
            "params": {
                "Cmd": "Click",
                "DataOfCmd": keycode,
                "Option": "false",
                "TypeOfRemote": "SendRemoteKey",
            },
        }
        try:
            r = requests.post(url, json=payload, timeout=TIMEOUT)
            r.raise_for_status()
            return True, f"Sent key: {keycode}"
        except requests.RequestException as exc:
            log.warning("TV command failed (%s): %s", keycode, exc)
            return False, f"TV unreachable: {exc}"

    def _app(self, app_id: str) -> tuple[bool, str]:
        """Launch a TV app by ID."""
        url = f"{self._base}/applications/{app_id}"
        try:
            r = requests.post(url, timeout=TIMEOUT)
            r.raise_for_status()
            return True, f"Launched app {app_id}."
        except requests.RequestException as exc:
            return False, f"Failed to launch app {app_id}: {exc}"

    # ---------------------------------------------------------------- #
    #  Public commands
    # ---------------------------------------------------------------- #

    def power_on(self) -> tuple[bool, str]:
        return self._key("KEY_POWER")

    def power_off(self) -> tuple[bool, str]:
        return self._key("KEY_POWER")

    def volume_up(self) -> tuple[bool, str]:
        return self._key("KEY_VOLUP")

    def volume_down(self) -> tuple[bool, str]:
        return self._key("KEY_VOLDOWN")

    def open_youtube(self) -> tuple[bool, str]:
        # YouTube app ID for Samsung Smart TVs
        return self._app("111299001912")

    def mute(self) -> tuple[bool, str]:
        return self._key("KEY_MUTE")

    def channel_up(self) -> tuple[bool, str]:
        return self._key("KEY_CHUP")

    def channel_down(self) -> tuple[bool, str]:
        return self._key("KEY_CHDOWN")
