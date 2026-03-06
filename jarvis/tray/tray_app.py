"""
jarvis/tray/tray_app.py
Windows system tray integration using pystray.
Runs in its own thread; communicates with the Qt app via callbacks.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

import pystray
from PIL import Image, ImageDraw

from jarvis.config import settings
from jarvis.utils.logger import get_logger

log = get_logger(__name__)


def _create_default_icon(size: int = 64) -> Image.Image:
    """Generate a simple circular icon if no icon file is found."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((4, 4, size - 4, size - 4), fill="#2563eb")
    # Draw "J" in the center
    draw.text((size // 2 - 8, size // 2 - 12), "J", fill="white")
    return img


class TrayApp:
    """
    System tray icon controller.

    Callbacks (set by caller):
        on_activate        — "Activate Jarvis" menu item
        on_show_window     — "Open Interface"
        on_stop_listening  — "Stop Listening"
        on_exit            — "Exit"
    """

    on_activate: Callable[[], None] | None = None
    on_show_window: Callable[[], None] | None = None
    on_stop_listening: Callable[[], None] | None = None
    on_exit: Callable[[], None] | None = None

    def __init__(self) -> None:
        icon_path = settings.ASSETS_DIR / "icon.png"
        if icon_path.exists():
            image = Image.open(icon_path)
        else:
            log.warning("icon.png not found, using generated icon.")
            image = _create_default_icon()

        menu = pystray.Menu(
            pystray.MenuItem("Активировать Джарвис", self._cb_activate),
            pystray.MenuItem("Открыть интерфейс", self._cb_show, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Остановить прослушку", self._cb_stop_listening),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Выход", self._cb_exit),
        )

        self._icon = pystray.Icon(
            name=settings.APP_NAME,
            icon=image,
            title=settings.APP_NAME,
            menu=menu,
        )
        log.info("TrayApp initialised.")

    # ---------------------------------------------------------------- #
    #  Lifecycle
    # ---------------------------------------------------------------- #

    def run_detached(self) -> None:
        """Start the tray icon in a background daemon thread."""
        t = threading.Thread(target=self._icon.run, daemon=True)
        t.start()
        log.info("TrayApp running in background thread.")

    def update_tooltip(self, text: str) -> None:
        self._icon.title = f"{settings.APP_NAME} — {text}"

    def stop(self) -> None:
        self._icon.stop()
        log.info("TrayApp stopped.")

    # ---------------------------------------------------------------- #
    #  Internal callbacks
    # ---------------------------------------------------------------- #

    def _cb_activate(self, icon, item) -> None:
        if self.on_activate:
            self.on_activate()

    def _cb_show(self, icon, item) -> None:
        if self.on_show_window:
            self.on_show_window()

    def _cb_stop_listening(self, icon, item) -> None:
        if self.on_stop_listening:
            self.on_stop_listening()

    def _cb_exit(self, icon, item) -> None:
        icon.stop()
        if self.on_exit:
            self.on_exit()
