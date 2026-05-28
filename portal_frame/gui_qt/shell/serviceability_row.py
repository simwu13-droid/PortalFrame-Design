"""ServiceabilityRow — one SLS check row in the rail."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.shell.design_check_row import UtilBar, bar_color
from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class ServiceabilityRow(QWidget):
    def __init__(self, label: str, case: str, value_mm: float,
                 limit_text: str, ratio: float,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        col = bar_color(abs(ratio))
        self.setStyleSheet(
            f"ServiceabilityRow {{ border-top: 1px solid rgba(255,255,255,0.20); "
            f"background: transparent; }}"
        )
        g = QGridLayout(self)
        g.setHorizontalSpacing(6)
        g.setContentsMargins(0, 8, 0, 8)

        lbl_wrap = QWidget()
        lbl_box = QHBoxLayout(lbl_wrap)
        lbl_box.setContentsMargins(0, 0, 0, 0)
        lbl_box.setSpacing(6)
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {T['white']}; background: transparent;")
        lbl.setFont(_font(12, weight=QFont.Weight.Normal,
                          family=FONTS["text"]))
        lbl_box.addWidget(lbl)
        lbl_box.addWidget(FsPill(case, dense=True))
        lbl_box.addStretch(1)
        g.addWidget(lbl_wrap, 0, 0)
        g.setColumnStretch(0, 14)

        val = QLabel(f"{value_mm:+.1f} mm")
        val.setStyleSheet(f"color: {col}; background: transparent;")
        val.setFont(_font(12, weight=QFont.Weight.Normal,
                          family=FONTS["text"], tabular=True))
        g.addWidget(val, 0, 1)

        lim = QLabel(limit_text)
        lim.setStyleSheet(
            f"color: {T['steel03']}; background: transparent;"
        )
        lim.setFont(_font(10, weight=QFont.Weight.Normal,
                          family=FONTS["detail"]))
        g.addWidget(lim, 0, 2)

        bar = UtilBar(abs(ratio), col)
        g.addWidget(bar, 0, 3)
        g.setColumnStretch(3, 10)

        rat = QLabel(f"{abs(ratio):.2f}")
        rat.setStyleSheet(f"color: {col}; background: transparent;")
        rat.setFont(_font(12, weight=QFont.Weight.Normal,
                          family=FONTS["text"], tabular=True))
        rat.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        g.addWidget(rat, 0, 4)
