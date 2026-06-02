"""FsPill — outlined detail chip, mono font, hollow.

Use for: M1..Mn member IDs in the rail, case tags (WIND/EQ/EQ_ULS),
stale-label tag, status badges. Pass `color` to override default steel04.

QSS does not support `letter-spacing`, so tracking is applied
programmatically via theme.font(letter_spacing_em=0.08).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QWidget

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class FsPill(QLabel):
    def __init__(self, text: str, color: str | None = None,
                 dense: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.set_color(color, dense)

    def set_color(self, color: str | None, dense: bool = False) -> None:
        c = color or T["steel04"]
        font_size = 9 if dense else 10
        padding = "1px 5px" if dense else "2px 6px"
        # QLabel (the Qt base class) as the QSS type selector — equivalent to
        # the prior FsPill selector for this single-widget stylesheet, just
        # without depending on the Python subclass name.
        self.setStyleSheet(
            f"QLabel {{"
            f"  color: {c};"
            f"  border: 1px solid {c};"
            f"  border-radius: 2px;"
            f"  padding: {padding};"
            f"  background: transparent;"
            f"}}"
        )
        # Font family/size + 0.08em tracking via QFont (QSS letter-spacing unsupported).
        self.setFont(_font(font_size, weight=QFont.Weight.Normal,
                           family=FONTS["detail"],
                           letter_spacing_em=0.08))
        # Center-align directly — avoids QSS qproperty-alignment which is also
        # unreliable across custom subclasses.
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Force uppercase by mutating text whenever set_color is called.
        self.setText(self.text().upper())

    def setText(self, t: str) -> None:  # noqa: N802
        super().setText(t.upper())
