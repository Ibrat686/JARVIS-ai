"""
jarvis/gui/chat_widget.py
Chat message display widget.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


STYLE_USER = (
    "background-color: #2563eb; color: white; border-radius: 12px;"
    "padding: 8px 12px; max-width: 480px;"
)
STYLE_JARVIS = (
    "background-color: #1e293b; color: #e2e8f0; border-radius: 12px;"
    "padding: 8px 12px; max-width: 480px;"
)
STYLE_SYSTEM = (
    "background-color: #334155; color: #94a3b8; border-radius: 8px;"
    "padding: 4px 10px; font-style: italic; font-size: 11px;"
)


class _Bubble(QWidget):
    """A single chat bubble."""

    def __init__(self, text: str, role: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        timestamp = datetime.now().strftime("%H:%M")

        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        if role == "user":
            label.setStyleSheet(STYLE_USER)
            align = Qt.AlignRight
        elif role == "jarvis":
            label.setStyleSheet(STYLE_JARVIS)
            align = Qt.AlignLeft
        else:  # system
            label.setStyleSheet(STYLE_SYSTEM)
            align = Qt.AlignHCenter

        ts_label = QLabel(timestamp)
        ts_label.setStyleSheet("color: #64748b; font-size: 10px;")

        inner = QVBoxLayout()
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(2)
        inner.addWidget(label)
        inner.addWidget(ts_label, alignment=align)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 2, 8, 2)
        outer.addLayout(inner)
        if role == "user":
            outer.insertStretch(0)
        elif role == "jarvis":
            outer.addStretch()


class ChatWidget(QWidget):
    """Scrollable chat history widget."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._inner = QWidget()
        self._layout = QVBoxLayout(self._inner)
        self._layout.setAlignment(Qt.AlignTop)
        self._layout.setSpacing(4)
        self._layout.setContentsMargins(0, 8, 0, 8)

        scroll = QScrollArea()
        scroll.setWidget(self._inner)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: #0f172a; }")
        self._scroll = scroll

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

    def add_message(self, text: str, role: str = "jarvis") -> None:
        """role: 'user' | 'jarvis' | 'system'"""
        bubble = _Bubble(text, role)
        self._layout.addWidget(bubble)
        # Scroll to bottom
        bar = self._scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def clear(self) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
