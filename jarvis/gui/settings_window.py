"""
jarvis/gui/settings_window.py
Settings dialog — updated for Ollama (no API keys needed).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from jarvis.config import settings
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

DARK_STYLE = """
QDialog { background-color: #0f172a; color: #e2e8f0; }
QGroupBox { color: #94a3b8; border: 1px solid #334155; border-radius: 6px;
            margin-top: 10px; padding-top: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; }
QLabel { color: #cbd5e1; }
QLineEdit, QSpinBox, QDoubleSpinBox {
    background-color: #1e293b; color: #e2e8f0;
    border: 1px solid #334155; border-radius: 4px; padding: 4px 8px;
}
QDialogButtonBox QPushButton {
    background-color: #2563eb; color: white; border-radius: 6px;
    padding: 6px 16px; border: none;
}
QDialogButtonBox QPushButton:hover { background-color: #1d4ed8; }
"""


class SettingsWindow(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Jarvis Settings")
        self.setMinimumWidth(440)
        self.setStyleSheet(DARK_STYLE)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # --- Ollama Settings ---
        ai_group = QGroupBox("AI Engine — Ollama (local)")
        ai_form = QFormLayout(ai_group)
        self._host_edit = QLineEdit(settings.OLLAMA_HOST)
        self._model_edit = QLineEdit(settings.OLLAMA_MODEL)
        hint = QLabel("Use 'auto' to auto-select, or: deepseek-r1 | mistral | llama3")
        hint.setStyleSheet("color:#64748b; font-size:10px;")
        ai_form.addRow("Ollama host:", self._host_edit)
        ai_form.addRow("Model:", self._model_edit)
        ai_form.addRow("", hint)

        # --- Voice Settings ---
        voice_group = QGroupBox("Voice")
        voice_form = QFormLayout(voice_group)
        self._wake_edit = QLineEdit(settings.WAKE_WORD)
        self._lang_edit = QLineEdit(settings.SPEECH_LANGUAGE)
        self._rate_spin = QSpinBox()
        self._rate_spin.setRange(80, 400)
        self._rate_spin.setValue(settings.TTS_RATE)
        self._vol_spin = QDoubleSpinBox()
        self._vol_spin.setRange(0.0, 1.0)
        self._vol_spin.setSingleStep(0.1)
        self._vol_spin.setValue(settings.TTS_VOLUME)
        voice_form.addRow("Wake word:", self._wake_edit)
        voice_form.addRow("Language:", self._lang_edit)
        voice_form.addRow("TTS rate:", self._rate_spin)
        voice_form.addRow("TTS volume:", self._vol_spin)

        # --- API Settings ---
        api_group = QGroupBox("Remote API")
        api_form = QFormLayout(api_group)
        self._api_port_spin = QSpinBox()
        self._api_port_spin.setRange(1024, 65535)
        self._api_port_spin.setValue(settings.API_PORT)
        api_form.addRow("API port:", self._api_port_spin)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        layout.addWidget(ai_group)
        layout.addWidget(voice_group)
        layout.addWidget(api_group)
        layout.addWidget(buttons)

    def _save(self) -> None:
        import os
        os.environ["OLLAMA_HOST"] = self._host_edit.text()
        os.environ["OLLAMA_MODEL"] = self._model_edit.text()
        os.environ["WAKE_WORD"] = self._wake_edit.text()
        os.environ["SPEECH_LANGUAGE"] = self._lang_edit.text()
        os.environ["TTS_RATE"] = str(self._rate_spin.value())
        os.environ["TTS_VOLUME"] = str(self._vol_spin.value())
        os.environ["API_PORT"] = str(self._api_port_spin.value())
        log.info("Settings saved (runtime only).")
        self.accept()
