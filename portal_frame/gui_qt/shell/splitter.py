"""Vertical splitter handle — drag to resize the left rail.

Persists width in QSettings under 'ui/left_rail_width'. Width clamped
to [280, 560]. Uses native QSplitter for the drag mechanics, plus a
custom handle paint for the grab dots.
"""
from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QSplitter, QSplitterHandle, QWidget


_MIN = 280
_MAX = 560
_DEFAULT = 380
_KEY = "ui/left_rail_width"


class _Handle(QSplitterHandle):
    def __init__(self, orientation, parent):
        super().__init__(orientation, parent)
        self.setCursor(Qt.CursorShape.SplitHCursor)

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(255, 255, 255, 26))  # ~ rule
        # Grab dots
        p.setBrush(QColor(255, 255, 255, 140))
        p.setPen(Qt.PenStyle.NoPen)
        cx = self.rect().center().x()
        cy = self.rect().center().y()
        for off in (-9, -3, 3, 9):
            p.drawRect(cx - 1, cy + off, 2, 2)


class RailSplitter(QSplitter):
    def __init__(self, left: QWidget, center: QWidget,
                 right: QWidget | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setHandleWidth(4)
        self.setChildrenCollapsible(False)
        self.addWidget(left)
        self.addWidget(center)
        if right is not None:
            self.addWidget(right)
        self._restore_widths()
        self.splitterMoved.connect(self._persist)

    def createHandle(self):  # noqa: N802
        return _Handle(self.orientation(), self)

    def _restore_widths(self) -> None:
        s = QSettings()
        try:
            w = int(s.value(_KEY, _DEFAULT))
        except (TypeError, ValueError):
            w = _DEFAULT
        w = max(_MIN, min(_MAX, w))
        sizes = [w, 1] if self.count() == 2 else [w, 1, _DEFAULT]
        self.setSizes(sizes)

    def _persist(self) -> None:
        sizes = self.sizes()
        if not sizes:
            return
        w = max(_MIN, min(_MAX, sizes[0]))
        QSettings().setValue(_KEY, w)
