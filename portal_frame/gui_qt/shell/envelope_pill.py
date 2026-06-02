"""EnvelopePill — Section-style envelope value, hairline above.

Layout:
  eyebrow label
  large value      unit
  combo · member · position

QSS does not support `letter-spacing`, so tracking is applied
programmatically via theme.font(letter_spacing_em=0.08).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.num import FsNum
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class EnvelopePill(QWidget):
    def __init__(self, label: str, value: str, unit: str, combo: str,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            f"EnvelopePill {{ border-top: 1px solid {T['rule']}; "
            f"background: transparent; }}"
        )
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 8, 0, 8)
        v.setSpacing(3)

        lbl = QLabel(label.upper())
        lbl.setStyleSheet(
            f"color: {T['steel03']}; background: transparent;"
        )
        lbl.setFont(_font(10, weight=QFont.Weight.Normal,
                          family=FONTS["detail"],
                          letter_spacing_em=0.08))
        v.addWidget(lbl)

        # Value row: large number + small unit
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self._num = FsNum(value, size=20, weight=400)
        row.addWidget(self._num)
        u = QLabel(unit)
        u.setStyleSheet(
            f"color: {T['steel03']}; background: transparent;"
        )
        u.setFont(_font(11, weight=QFont.Weight.Normal,
                        family=FONTS["detail"]))
        u.setAlignment(Qt.AlignmentFlag.AlignBottom)
        row.addWidget(u)
        row.addStretch(1)
        v.addLayout(row)

        sub = QLabel(combo.upper())
        sub.setStyleSheet(
            f"color: {T['steel03']}; background: transparent;"
        )
        sub.setFont(_font(10, weight=QFont.Weight.Normal,
                          family=FONTS["detail"],
                          letter_spacing_em=0.08))
        v.addWidget(sub)
