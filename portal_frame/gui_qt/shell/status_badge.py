"""StatusBadge — small dot + UPPERCASE status text in status colour.

QSS does not support `letter-spacing`, so tracking is applied
programmatically via theme.font(letter_spacing_em=0.08).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class StatusBadge(QWidget):
    def __init__(self, status: str = "PASS",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        self._dot = QLabel()
        self._dot.setFixedSize(8, 8)
        h.addWidget(self._dot)
        self._text = QLabel()
        self._text.setFont(_font(11, weight=QFont.Weight.Medium,
                                 family=FONTS["detail"],
                                 letter_spacing_em=0.08))
        h.addWidget(self._text)
        self.set_status(status)

    def set_status(self, status: str) -> None:
        col_key = {"PASS": "pass", "WARN": "warn",
                   "FAIL": "fail"}.get(status, "steel03")
        col = T[col_key]
        radius = "4px" if status == "PASS" else "1px"
        self._dot.setStyleSheet(
            f"background: {col}; border-radius: {radius};"
        )
        self._text.setText(status)
        self._text.setStyleSheet(f"color: {col}; background: transparent;")
