"""FsCheck — custom 14 px square checkbox.

Per pf-controls.jsx::FS.Check. Energy fill ONLY if `critical=True`,
else white-on-checked. Click-anywhere-on-label-or-box toggles.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QBrush
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class _Box(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(14, 14)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.checked = False
        self.critical = False

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(0, 0, -1, -1)
        if self.checked:
            fill = QColor(T["energy"] if self.critical else T["white"])
            border = QColor(T["energy"] if self.critical else T["steel04"])
            p.setPen(QPen(border, 1))
            p.setBrush(QBrush(fill))
            p.drawRoundedRect(rect, 2, 2)
            # Tick
            p.setPen(QPen(QColor(T["steel01"]), 1.6, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            poly = [(3, 7), (6, 10), (12, 4)]
            for i in range(len(poly) - 1):
                p.drawLine(poly[i][0], poly[i][1], poly[i + 1][0], poly[i + 1][1])
        else:
            p.setPen(QPen(QColor(T["steel03"]), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, 2, 2)

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class FsCheck(QWidget):
    toggled = Signal(bool)

    def __init__(self, text: str, checked: bool = False,
                 critical: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 5, 0, 5)
        h.setSpacing(10)

        self._box = _Box(self)
        self._box.checked = checked
        self._box.critical = critical
        self._box.clicked.connect(self._flip)
        h.addWidget(self._box, 0)

        self._lbl = QLabel(text)
        self._lbl.setStyleSheet(
            f"color: {T['white']};"
            f"background: transparent;"
            f"font-family: '{FONTS['text']}'; font-size: 12.5px;"
        )
        h.addWidget(self._lbl, 1)
        h.addStretch(1)

    def is_checked(self) -> bool:
        return self._box.checked

    def set_checked(self, v: bool) -> None:
        if v == self._box.checked:
            return
        self._box.checked = v
        self._box.update()
        self.toggled.emit(v)

    def _flip(self) -> None:
        self.set_checked(not self._box.checked)

    # ── QCheckBox compatibility shims ────────────────────────────────────────

    def isChecked(self) -> bool:  # noqa: N802
        """QCheckBox compat alias for is_checked()."""
        return self.is_checked()

    def setChecked(self, v: bool) -> None:  # noqa: N802
        """QCheckBox compat alias for set_checked()."""
        self.set_checked(v)

    # Inner box/dot absorbs clicks via its own mousePressEvent (it doesn't call super), so this handles only label/whitespace clicks.
    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self._flip()
