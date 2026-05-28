"""FsSection — eyebrow + body wrapped between hairline rules.

This replaces the old "Card" container pattern wholesale. NEVER add
background fill or rounded corners — sections are open with hairlines.

Composition: use add_widget() / add_layout() to populate the body; the
body is a QVBoxLayout the caller can extend.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPen, QColor
from PySide6.QtWidgets import QLayout, QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets.fs.eyebrow import FsEyebrow


class FsSection(QWidget):
    def __init__(self, title: str, right_text: str = "",
                 dense: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 14 if not dense else 12, 0, 10 if not dense else 6)
        outer.setSpacing(10)

        self.eyebrow = FsEyebrow(title, right_text)
        outer.addWidget(self.eyebrow)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(6)
        outer.addLayout(self.body)

    def addWidget(self, w: QWidget) -> None:  # noqa: N802 — Qt naming
        self.body.addWidget(w)

    def addLayout(self, layout: QLayout) -> None:  # noqa: N802
        self.body.addLayout(layout)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        # Bottom hairline rule — separator between sections in a stack.
        painter = QPainter(self)
        painter.setPen(QPen(QColor(255, 255, 255, 26), 1))  # ~ rule (0.10)
        y = self.height() - 1
        painter.drawLine(0, y, self.width(), y)
