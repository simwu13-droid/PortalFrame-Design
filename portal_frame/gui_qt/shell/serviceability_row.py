"""ServiceabilityRow — one SLS check row in the rail."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class ServiceabilityRow(QWidget):
    def __init__(self, label: str, case: str, value_mm: float,
                 limit_text: str, ratio: float,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if ratio > 1.0:
            col = T["fail"]
        elif ratio > 0.95:
            col = T["warn"]
        else:
            col = T["energy"]
        self.setStyleSheet(
            f"ServiceabilityRow {{ border-top: 1px solid {T['rule']}; "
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

        bar = QWidget()
        bar.setFixedHeight(3)
        pct = min(100, int(abs(ratio) * 100))
        stop = max(0.001, min(0.999, pct / 100.0))
        bar.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 {col}, stop:{stop:.3f} {col}, "
            f"stop:{stop:.3f} {T['input']}, stop:1 {T['input']});"
        )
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
