"""
jarvis/gui/main_window.py
Main Jarvis desktop window.
Shows AI engine (Ollama) info and model download progress.
"""

from __future__ import annotations

import threading

from PySide6.QtCore import Qt, QThread, Signal, QObject
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from jarvis.config import settings
from jarvis.core.assistant import Assistant
from jarvis.core.command_router import CommandResult
from jarvis.gui.chat_widget import ChatWidget
from jarvis.gui.settings_window import SettingsWindow
from jarvis.gui.status_panel import StatusPanel
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

MAIN_STYLE = """
QMainWindow, QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Segoe UI", sans-serif;
}
QPushButton {
    background-color: #1e40af;
    color: white;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-size: 12px;
}
QPushButton:hover { background-color: #1d4ed8; }
QPushButton:pressed { background-color: #1e3a8a; }
QPushButton:disabled { background-color: #334155; color: #64748b; }
QLineEdit {
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
}
QLineEdit:focus { border: 1px solid #3b82f6; }
QPlainTextEdit {
    background-color: #0d1929;
    color: #64748b;
    border: 1px solid #1e293b;
    border-radius: 6px;
    font-family: "Consolas", monospace;
    font-size: 11px;
}
QListWidget {
    background-color: #1e293b;
    color: #94a3b8;
    border: 1px solid #334155;
    border-radius: 6px;
    font-size: 11px;
}
QProgressBar {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 4px;
    height: 8px;
    text-align: center;
    color: #e2e8f0;
    font-size: 10px;
}
QProgressBar::chunk { background-color: #2563eb; border-radius: 4px; }
QSplitter::handle { background-color: #334155; }
QLabel { color: #94a3b8; font-size: 12px; }
"""


class _Signals(QObject):
    reply_ready = Signal(object)      # CommandResult
    log_message = Signal(str)
    listening_changed = Signal(bool)
    ai_progress = Signal(str)         # model download progress
    ai_ready = Signal(str)            # model name when ready
    ai_error = Signal(str)            # error message


class _ProcessThread(QThread):
    def __init__(self, assistant: Assistant, text: str, signals: _Signals) -> None:
        super().__init__()
        self._assistant = assistant
        self._text = text
        self._signals = signals

    def run(self) -> None:
        result = self._assistant.process_text(self._text)
        self._signals.reply_ready.emit(result)


class MainWindow(QMainWindow):
    def __init__(self, assistant: Assistant) -> None:
        super().__init__()
        self._assistant = assistant
        self._signals = _Signals()
        self._thread: _ProcessThread | None = None

        self._wire_assistant()
        self._build_ui()
        self.setWindowTitle(f"{settings.APP_NAME} v{settings.APP_VERSION}")
        self.setMinimumSize(1050, 680)
        self.setStyleSheet(MAIN_STYLE)
        log.info("MainWindow created.")

    # ---------------------------------------------------------------- #
    #  Wire callbacks
    # ---------------------------------------------------------------- #

    def _wire_assistant(self) -> None:
        self._assistant.on_reply = lambda r: self._signals.reply_ready.emit(r)
        self._assistant.on_log = lambda m: self._signals.log_message.emit(m)
        self._assistant.on_listening_changed = lambda s: self._signals.listening_changed.emit(s)

        self._signals.reply_ready.connect(self._on_reply)
        self._signals.log_message.connect(self._on_log)
        self._signals.listening_changed.connect(self._on_listening_changed)
        self._signals.ai_progress.connect(self._on_ai_progress)
        self._signals.ai_ready.connect(self._on_ai_ready)
        self._signals.ai_error.connect(self._on_ai_error)

    # ---------------------------------------------------------------- #
    #  Build UI
    # ---------------------------------------------------------------- #

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        # Status panel
        self._status_panel = StatusPanel()
        root.addWidget(self._status_panel)

        # Model download progress bar (hidden by default)
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 0)  # indeterminate
        self._progress_bar.setVisible(False)
        self._progress_label = QLabel("")
        self._progress_label.setVisible(False)
        self._progress_label.setStyleSheet("color: #f59e0b; font-size: 11px;")
        prog_row = QHBoxLayout()
        prog_row.addWidget(self._progress_label)
        prog_row.addWidget(self._progress_bar)
        root.addLayout(prog_row)

        # Splitter: chat | sidebar
        splitter = QSplitter(Qt.Horizontal)

        # --- Left: chat area ---
        chat_container = QWidget()
        chat_layout = QVBoxLayout(chat_container)
        chat_layout.setContentsMargins(0, 0, 0, 0)
        chat_layout.setSpacing(6)

        self._chat = ChatWidget()
        chat_layout.addWidget(self._chat)

        input_row = QHBoxLayout()
        self._input = QLineEdit()
        self._input.setPlaceholderText("Введите команду или вопрос… (Enter — отправить)")
        self._input.returnPressed.connect(self._send_text)
        self._send_btn = QPushButton("Send")
        self._send_btn.clicked.connect(self._send_text)
        input_row.addWidget(self._input)
        input_row.addWidget(self._send_btn)
        chat_layout.addLayout(input_row)
        splitter.addWidget(chat_container)

        # --- Right: sidebar ---
        sidebar = QWidget()
        sidebar.setMaximumWidth(280)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(8)

        self._listen_btn = QPushButton("🎤  Начать слушать")
        self._listen_btn.clicked.connect(self._toggle_listen)
        self._settings_btn = QPushButton("⚙  Настройки")
        self._settings_btn.clicked.connect(self._open_settings)
        self._clear_btn = QPushButton("🗑  Очистить чат")
        self._clear_btn.clicked.connect(self._clear_chat)

        # AI engine info box
        ai_box = QWidget()
        ai_box.setStyleSheet("background:#1e293b; border-radius:6px; padding:4px;")
        ai_box_layout = QVBoxLayout(ai_box)
        ai_box_layout.setContentsMargins(8, 6, 8, 6)
        ai_box_layout.setSpacing(2)
        ai_title = QLabel("AI Движок")
        ai_title.setStyleSheet("color:#64748b; font-size:10px; font-weight:bold;")
        self._ai_engine_label = QLabel("Ollama (локально)")
        self._ai_engine_label.setStyleSheet("color:#e2e8f0; font-size:12px;")
        self._ai_model_label = QLabel("Модель: инициализация…")
        self._ai_model_label.setStyleSheet("color:#f59e0b; font-size:11px;")
        ai_box_layout.addWidget(ai_title)
        ai_box_layout.addWidget(self._ai_engine_label)
        ai_box_layout.addWidget(self._ai_model_label)

        sidebar_layout.addWidget(self._listen_btn)
        sidebar_layout.addWidget(self._settings_btn)
        sidebar_layout.addWidget(self._clear_btn)
        sidebar_layout.addWidget(ai_box)

        hist_label = QLabel("История команд")
        self._history_list = QListWidget()
        self._history_list.itemDoubleClicked.connect(self._replay_history)
        sidebar_layout.addWidget(hist_label)
        sidebar_layout.addWidget(self._history_list)

        log_label = QLabel("Журнал")
        self._log_view = QPlainTextEdit()
        self._log_view.setReadOnly(True)
        self._log_view.setMaximumHeight(180)
        sidebar_layout.addWidget(log_label)
        sidebar_layout.addWidget(self._log_view)

        splitter.addWidget(sidebar)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter)

        # Greeting
        self._chat.add_message(
            f"Привет! Я {settings.APP_NAME}. Работаю полностью офлайн через Ollama. Чем могу помочь?",
            role="jarvis",
        )

    # ---------------------------------------------------------------- #
    #  AI initialisation callbacks (called from assistant init thread)
    # ---------------------------------------------------------------- #

    def _on_ai_progress(self, message: str) -> None:
        self._progress_label.setText(message)
        self._progress_label.setVisible(True)
        self._progress_bar.setVisible(True)
        self._status_panel.set_ai_progress(message)
        self._status_panel.set_status("LOADING MODEL…", "#f59e0b")
        self._send_btn.setEnabled(False)

    def _on_ai_ready(self, model_name: str) -> None:
        self._progress_label.setVisible(False)
        self._progress_bar.setVisible(False)
        self._ai_model_label.setText(f"Модель: {model_name}")
        self._ai_model_label.setStyleSheet("color:#22c55e; font-size:11px;")
        self._status_panel.set_ai_info(model_name)
        self._status_panel.set_status("ГОТОВ", "#22c55e")
        self._send_btn.setEnabled(True)
        self._chat.add_message(f"Ollama готова · модель: **{model_name}**", role="system")
        # Auto-start microphone listening
        if not self._assistant.is_listening:
            self._assistant.start_listening()

    def _on_ai_error(self, message: str) -> None:
        self._progress_label.setVisible(False)
        self._progress_bar.setVisible(False)
        self._ai_model_label.setText("Модель: ОШИБКА")
        self._ai_model_label.setStyleSheet("color:#ef4444; font-size:11px;")
        self._status_panel.set_ai_info("ОШИБКА", "#ef4444")
        self._status_panel.set_status("ОШИБКА", "#ef4444")
        self._send_btn.setEnabled(False)
        self._chat.add_message(f"[Ошибка Ollama] {message}", role="system")

    # Expose signals so main.py can emit them
    @property
    def signals(self) -> _Signals:
        return self._signals

    # ---------------------------------------------------------------- #
    #  Slots
    # ---------------------------------------------------------------- #

    def _send_text(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self._chat.add_message(text, role="user")
        self._history_list.insertItem(0, text)
        self._status_panel.set_status("ДУМАЮ…", "#f59e0b")
        self._send_btn.setEnabled(False)

        self._thread = _ProcessThread(self._assistant, text, self._signals)
        self._thread.finished.connect(lambda: self._send_btn.setEnabled(True))
        self._thread.start()

    def _on_reply(self, result: CommandResult) -> None:
        self._chat.add_message(result.reply, role="jarvis")
        self._status_panel.set_status("READY", "#22c55e" if result.success else "#ef4444")

    def _on_log(self, message: str) -> None:
        self._log_view.appendPlainText(message)
        doc = self._log_view.document()
        if doc.blockCount() > 200:
            cursor = self._log_view.textCursor()
            cursor.movePosition(QTextCursor.Start)
            cursor.select(QTextCursor.LineUnderCursor)
            cursor.removeSelectedText()
            cursor.deleteChar()

    def _on_listening_changed(self, active: bool) -> None:
        self._status_panel.set_mic(active)
        if active:
            self._listen_btn.setText("🛑  Остановить")
            self._status_panel.set_status("СЛУШАЮ", "#22c55e")
        else:
            self._listen_btn.setText("🎤  Начать слушать")
            self._status_panel.set_status("ГОТОВ", "#22c55e")

    def _toggle_listen(self) -> None:
        if self._assistant.is_listening:
            self._assistant.stop_listening()
        else:
            self._assistant.start_listening()

    def _open_settings(self) -> None:
        SettingsWindow(self).exec()

    def _clear_chat(self) -> None:
        self._chat.clear()
        self._assistant.brain.reset_history()
        self._chat.add_message("История чата очищена.", role="system")

    def _replay_history(self, item: QListWidgetItem) -> None:
        self._input.setText(item.text())

    def closeEvent(self, event) -> None:
        event.ignore()
        self.hide()
        log.info("MainWindow hidden to tray.")
