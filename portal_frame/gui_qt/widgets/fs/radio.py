"""FsRadio — custom 14 px round radio.

White inner dot when active. Radios are clicked, not unchecked — flip
to another option to deselect. Pair with siblings sharing a state.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QBrush
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class _Dot(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(14, 14)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.checked = False

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(0, 0, -1, -1)
        border = QColor(T["white"] if self.checked else T["steel03"])
        p.setPen(QPen(border, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(rect)
        if self.checked:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(T["white"])))
            inner = rect.adjusted(4, 4, -4, -4)
            p.drawEllipse(inner)

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class FsRadio(QWidget):
    selected = Signal()

    def __init__(self, text: str, checked: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 16, 0)
        h.setSpacing(8)

        self._dot = _Dot(self)
        self._dot.checked = checked
        self._dot.clicked.connect(self.selected.emit)
        h.addWidget(self._dot, 0)

        self._lbl = QLabel(text)
        self._lbl.setStyleSheet(
            f"color: {T['white']};"
            f"background: transparent;"
            f"font-family: '{FONTS['text']}'; font-size: 12.5px;"
        )
        h.addWidget(self._lbl, 0)

    def is_checked(self) -> bool:
        return self._dot.checked

    def set_checked(self, v: bool) -> None:
        """Set checked state silently (no signal). Use setChecked() for signal emission."""
        if v == self._dot.checked:
            return
        self._dot.checked = v
        self._dot.update()

    # ── QRadioButton compatibility shims ─────────────────────────────────────

    def isChecked(self) -> bool:  # noqa: N802
        """QRadioButton compat alias for is_checked()."""
        return self.is_checked()

    def setChecked(self, v: bool) -> None:  # noqa: N802
        """QRadioButton compat: set state AND emit selected so group wiring fires."""
        self.set_checked(v)
        if v:
            self.selected.emit()

    # Inner box/dot absorbs clicks via its own mousePressEvent (it doesn't call super), so this handles only label/whitespace clicks.
    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.selected.emit()
