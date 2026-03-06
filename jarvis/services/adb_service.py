"""
jarvis/services/adb_service.py
Android Debug Bridge wrapper for phone control.
"""

from __future__ import annotations

from jarvis.config import settings
from jarvis.utils.helpers import run_process
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

# Common Android package names
ANDROID_APPS: dict[str, str] = {
    "chrome": "com.android.chrome",
    "youtube": "com.google.android.youtube",
    "telegram": "org.telegram.messenger",
    "whatsapp": "com.whatsapp",
    "spotify": "com.spotify.music",
    "instagram": "com.instagram.android",
    "maps": "com.google.android.apps.maps",
    "camera": "com.android.camera2",
    "settings": "com.android.settings",
    "calculator": "com.android.calculator2",
}


class ADBService:
    def __init__(self) -> None:
        self._serial = settings.ADB_DEVICE_SERIAL or None
        log.info("ADBService initialised (serial=%s)", self._serial or "auto")

    def _adb(self, *args: str) -> tuple[bool, str]:
        """Run an adb command and return (success, output)."""
        cmd = ["adb"]
        if self._serial:
            cmd += ["-s", self._serial]
        cmd += list(args)
        rc, out, err = run_process(cmd, timeout=15)
        if rc == 0:
            return True, out or "OK"
        return False, err or f"ADB error (rc={rc})"

    # ---------------------------------------------------------------- #
    #  Commands
    # ---------------------------------------------------------------- #

    def unlock_screen(self) -> tuple[bool, str]:
        """Wake and unlock the screen (swipe up)."""
        self._adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
        ok, msg = self._adb("shell", "input", "swipe", "540", "1400", "540", "700", "300")
        return ok, "Screen unlocked." if ok else f"Unlock failed: {msg}"

    def take_screenshot(self, dest: str = "/sdcard/jarvis_screenshot.png") -> tuple[bool, str]:
        ok, msg = self._adb("shell", "screencap", "-p", dest)
        if not ok:
            return False, f"Screenshot failed: {msg}"
        # Pull to local PC
        ok2, msg2 = self._adb("pull", dest, ".")
        return ok2, "Screenshot saved." if ok2 else f"Pull failed: {msg2}"

    def start_screen_record(
        self,
        dest: str = "/sdcard/jarvis_record.mp4",
        duration: int = 30,
    ) -> tuple[bool, str]:
        ok, msg = self._adb("shell", "screenrecord", f"--time-limit={duration}", dest)
        return ok, f"Recording started ({duration}s)." if ok else f"Record failed: {msg}"

    def open_app(self, app_name: str) -> tuple[bool, str]:
        package = ANDROID_APPS.get(app_name.lower())
        if not package:
            return False, f"Unknown app: {app_name}. Add its package to ANDROID_APPS."
        ok, msg = self._adb(
            "shell", "monkey", "-p", package,
            "-c", "android.intent.category.LAUNCHER", "1",
        )
        return ok, f"Opened {app_name}." if ok else f"Failed to open {app_name}: {msg}"

    def device_status(self) -> tuple[bool, str]:
        ok, msg = self._adb("devices")
        return ok, msg
