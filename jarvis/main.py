"""
jarvis/main.py
Application entry point — Ollama offline edition.

Startup sequence:
  1. Qt app created
  2. Ollama pre-flight check (dialog if not running)
  3. Main window shown immediately
  4. Assistant created — AI brain loads in a background thread
     and emits Qt signals back to the window for progress/ready/error
  5. Background services started (API, Telegram, tray)
  6. Qt event loop
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from jarvis.config import settings
from jarvis.utils.logger import get_logger

log = get_logger("jarvis.main")


def _ollama_preflight() -> bool:
    """Show a blocking error dialog if Ollama is not reachable."""
    from jarvis.services.ollama_service import check_ollama_running
    if check_ollama_running():
        return True
    box = QMessageBox()
    box.setWindowTitle("Джарвис — Ollama не запущена")
    box.setIcon(QMessageBox.Critical)
    box.setText(
        "<b>Сервер Ollama не запущен.</b><br><br>"
        "Джарвис требует запущенный Ollama локально.<br><br>"
        "<b>Как исправить:</b><br>"
        "1. Установите Ollama → <a href='https://ollama.com'>https://ollama.com</a><br>"
        "2. Откройте терминал и выполните: <code>ollama serve</code><br>"
        "3. Перезапустите Джарвис"
    )
    box.exec()
    return False


def main() -> int:
    log.info("=" * 60)
    log.info(
        "Starting %s v%s  [Ollama offline]  host=%s  model=%s",
        settings.APP_NAME, settings.APP_VERSION,
        settings.OLLAMA_HOST, settings.OLLAMA_MODEL,
    )
    log.info("=" * 60)

    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName(settings.APP_NAME)
    qt_app.setApplicationVersion(settings.APP_VERSION)
    qt_app.setQuitOnLastWindowClosed(False)

    if not _ollama_preflight():
        return 1

    # ---------------------------------------------------------------- #
    #  Create assistant (brain loads in background thread)
    # ---------------------------------------------------------------- #
    from jarvis.core.assistant import Assistant
    from jarvis.gui.main_window import MainWindow

    # Temporary signal storage until window is ready
    _signal_queue: list[tuple[str, str]] = []

    assistant = Assistant(
        on_ai_progress=lambda m: _signal_queue.append(("progress", m)),
        on_ai_ready=lambda m: _signal_queue.append(("ready", m)),
        on_ai_error=lambda e: _signal_queue.append(("error", e)),
    )

    # ---------------------------------------------------------------- #
    #  Create and show main window
    # ---------------------------------------------------------------- #
    window = MainWindow(assistant)

    # Re-wire assistant callbacks to emit Qt signals directly
    assistant._cb_progress = lambda m: window.signals.ai_progress.emit(m)
    assistant._cb_ready = lambda m: window.signals.ai_ready.emit(m)
    assistant._cb_error = lambda e: window.signals.ai_error.emit(e)

    # Flush any events that fired before the window existed
    for ev_type, ev_data in _signal_queue:
        if ev_type == "progress":
            window.signals.ai_progress.emit(ev_data)
        elif ev_type == "ready":
            window.signals.ai_ready.emit(ev_data)
        elif ev_type == "error":
            window.signals.ai_error.emit(ev_data)
    _signal_queue.clear()

    window.show()

    # ---------------------------------------------------------------- #
    #  Background services
    # ---------------------------------------------------------------- #
    try:
        from jarvis.api.server import start_server
        start_server()
    except Exception as exc:
        log.warning("API server failed to start: %s", exc)

    try:
        from jarvis.telegram.bot import start_bot
        start_bot()
    except Exception as exc:
        log.warning("Telegram bot failed to start: %s", exc)

    # Telethon user client — personal account, contacts + notifications
    try:
        if settings.TELEGRAM_API_ID and settings.TELEGRAM_API_HASH and settings.TELEGRAM_PHONE:
            from jarvis.telegram.user_client import TelegramUserClient
            from pathlib import Path

            BASE_DIR = Path(__file__).resolve().parents[1]

            def _on_new_tg_message(name: str, text: str) -> None:
                assistant.voice.speak(f"Вам сообщение от {name}: {text}")

            def _on_contacts_ready(contacts: dict) -> None:
                from jarvis.commands.system_commands import update_telegram_contacts
                update_telegram_contacts(contacts)

            # Qt-safe bridge: signals cross from Telethon thread → main thread
            import queue as _queue
            from PySide6.QtCore import QObject, Signal, Slot, Qt
            from PySide6.QtWidgets import QInputDialog, QLineEdit

            class _AuthBridge(QObject):
                _code_sig = Signal()
                _pw_sig = Signal()

                def __init__(self) -> None:
                    super().__init__()
                    self._q: _queue.Queue[str] = _queue.Queue()
                    self._code_sig.connect(self._show_code_dialog, Qt.QueuedConnection)
                    self._pw_sig.connect(self._show_pw_dialog, Qt.QueuedConnection)

                @Slot()
                def _show_code_dialog(self) -> None:
                    text, ok = QInputDialog.getText(
                        None,
                        "Telegram — подтверждение",
                        "Введите код из Telegram (пришёл в приложение):",
                    )
                    self._q.put(text.strip() if ok else "")

                @Slot()
                def _show_pw_dialog(self) -> None:
                    text, ok = QInputDialog.getText(
                        None,
                        "Telegram — двухфакторная аутентификация",
                        "Введите облачный пароль Telegram (2FA):",
                        QLineEdit.Password,
                    )
                    self._q.put(text if ok else "")

                def ask_code(self) -> str:
                    self._code_sig.emit()
                    return self._q.get()

                def ask_password(self) -> str:
                    self._pw_sig.emit()
                    return self._q.get()

            _auth_bridge = _AuthBridge()

            def _ask_code() -> str:
                return _auth_bridge.ask_code()

            def _ask_password() -> str:
                return _auth_bridge.ask_password()

            _tg_user_client = TelegramUserClient(
                api_id=settings.TELEGRAM_API_ID,
                api_hash=settings.TELEGRAM_API_HASH,
                phone=settings.TELEGRAM_PHONE,
                session_path=str(BASE_DIR / "jarvis_user"),
            )
            _tg_user_client.start(
                on_message_cb=_on_new_tg_message,
                on_contacts_ready_cb=_on_contacts_ready,
                ask_code_cb=_ask_code,
                ask_password_cb=_ask_password,
            )
        else:
            log.info("Telegram User API not configured — skipping user client.")
    except Exception as exc:
        log.warning("Telegram user client failed to start: %s", exc)

    tray = None
    try:
        from jarvis.tray.tray_app import TrayApp
        tray = TrayApp()

        def _show_window():
            if window.isHidden():
                window.show(); window.raise_(); window.activateWindow()

        tray.on_activate = assistant.start_listening
        tray.on_show_window = _show_window
        tray.on_stop_listening = assistant.stop_listening
        tray.on_exit = qt_app.quit
        tray.run_detached()
    except Exception as exc:
        log.warning("Tray failed to start: %s", exc)

    log.info("GUI ready — entering Qt event loop.")
    exit_code = qt_app.exec()

    assistant.shutdown()
    if tray:
        try:
            tray.stop()
        except Exception:
            pass
    log.info("Goodbye.")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
