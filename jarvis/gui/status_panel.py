"""
jarvis/gui/status_panel.py
Top status bar — shows Jarvis state, mic, AI engine info, and CPU.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget


class StatusPanel(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(48)
        self.setStyleSheet("background-color: #1e293b; border-radius: 8px;")

        self._status_label = QLabel("● JARVIS READY")
        self._status_label.setStyleSheet("color: #22c55e; font-weight: bold; font-size: 13px;")

        self._mic_label = QLabel("🎤 Mic: OFF")
        self._mic_label.setStyleSheet("color: #94a3b8; font-size: 12px;")

        self._ai_label = QLabel("🤖 AI: initialising…")
        self._ai_label.setStyleSheet("color: #f59e0b; font-size: 11px;")

        self._cpu_label = QLabel("CPU: — %")
        self._cpu_label.setStyleSheet("color: #64748b; font-size: 11px;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.addWidget(self._status_label)
        layout.addStretch()
        layout.addWidget(self._ai_label)
        layout.addSpacing(16)
        layout.addWidget(self._cpu_label)
        layout.addSpacing(16)
        layout.addWidget(self._mic_label)

        # Periodic CPU update
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_cpu)
        self._timer.start(3000)

    def set_status(self, text: str, color: str = "#22c55e") -> None:
        self._status_label.setText(f"● {text}")
        self._status_label.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 13px;")

    def set_mic(self, active: bool) -> None:
        if active:
            self._mic_label.setText("🎤 Mic: ON")
            self._mic_label.setStyleSheet("color: #22c55e; font-size: 12px;")
        else:
            self._mic_label.setText("🎤 Mic: OFF")
            self._mic_label.setStyleSheet("color: #94a3b8; font-size: 12px;")

    def set_ai_info(self, model_name: str, color: str = "#22c55e") -> None:
        self._ai_label.setText(f"🤖 Ollama: {model_name}")
        self._ai_label.setStyleSheet(f"color: {color}; font-size: 11px;")

    def set_ai_progress(self, message: str) -> None:
        self._ai_label.setText(f"⬇ {message}")
        self._ai_label.setStyleSheet("color: #f59e0b; font-size: 11px;")

    def _update_cpu(self) -> None:
        try:
            import psutil
            cpu = psutil.cpu_percent()
            self._cpu_label.setText(f"CPU: {cpu:.0f}%")
        except Exception:
            pass
