"""FsNum — numeric value label, tabular-nums.

Display Pro by default (the brand book treats numerics as part of the
display type, not as code). `mono=True` switches to PP Supply Sans for
IDs / clauses / units.

QSS does not support `font-variant-numeric`; tabular-nums is enabled
via theme.font(tabular=True).
"""
from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QWidget

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class FsNum(QLabel):
    def __init__(self, text: str, *, size: int = 13, weight: int = 400,
                 color: str | None = None, mono: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        family = FONTS["detail"] if mono else FONTS["display"]
        c = color or T["white"]
        self.setStyleSheet(
            f"FsNum {{"
            f"  color: {c};"
            f"  background: transparent;"
            f"}}"
        )
        # font-family + size + weight + tabular nums via QFont
        # (QSS font-variant-numeric is silently ignored by Qt).
        qweight = QFont.Weight.Medium if weight >= 500 else QFont.Weight.Normal
        self.setFont(_font(size, weight=qweight, family=family, tabular=True))
