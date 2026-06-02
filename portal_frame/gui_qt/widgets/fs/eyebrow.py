"""FsEyebrow — uppercase tracked label, optional right meta.

Per pf-controls.jsx::FS.Eyebrow — used as the title of every section,
the header of every rail block, the empty-state caption, the dim-editor
title. Always uppercase, always tracked 0.16em, always Steel-04 colour.

QSS does not support `letter-spacing`, so tracking is applied
programmatically via theme.font(letter_spacing_em=...).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class FsEyebrow(QWidget):
    def __init__(self, text: str, right_text: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)

        self._label = QLabel(text.upper())
        self._label.setStyleSheet(f"color: {T['steel04']}; background: transparent;")
        self._label.setFont(_font(10, weight=QFont.Weight.Medium,
                                  family=FONTS["detail"],
                                  letter_spacing_em=0.16))
        h.addWidget(self._label, 0)

        h.addStretch(1)

        self._right = QLabel(right_text.upper() if right_text else "")
        self._right.setStyleSheet(f"color: {T['steel03']}; background: transparent;")
        self._right.setFont(_font(10, weight=QFont.Weight.Medium,
                                  family=FONTS["detail"],
                                  letter_spacing_em=0.08))
        self._right.setVisible(bool(right_text))
        h.addWidget(self._right, 0, Qt.AlignmentFlag.AlignRight)

    def set_right(self, text: str) -> None:
        self._right.setText(text.upper() if text else "")
        self._right.setVisible(bool(text))
