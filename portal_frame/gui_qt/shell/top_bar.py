"""TopBar — fixed-height header: logo + tabs + status pill.

Emits `tab_changed(str)` whenever the user picks a tab. Status pill
state is set by the caller (call `set_status('complete'|'idle'|...)`).

QSS does not support `letter-spacing`, so the wordmark + status pill
tracking is applied programmatically via `theme.font(letter_spacing_em=...)`.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QWidget,
)

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


HEIGHT = 56
TABS = ("Frame", "Gravity", "Wind", "Earthquake", "Crane", "Deflection", "Combos")


class _Mark(QWidget):
    """FS-marked logo square."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(22, 22)

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor(T["white"]))
        f = QFont(FONTS["display"], 9)
        f.setWeight(QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(QColor(T["steel01"]))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "FS")


class _TabButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._active = False
        self._restyle()

    def set_active(self, on: bool) -> None:
        self._active = on
        self._restyle()

    def _restyle(self) -> None:
        color = T["white"] if self._active else T["steel03"]
        weight = 500 if self._active else 400
        underline = (
            f"border-bottom: 2px solid {T['white']};"
            if self._active
            else "border-bottom: 2px solid transparent;"
        )
        self.setStyleSheet(
            f"QPushButton {{"
            f"  background: transparent;"
            f"  color: {color};"
            f"  border: none;"
            f"  {underline}"
            f"  padding: 0 18px;"
            f"  font-family: '{FONTS['text']}'; font-size: 13.5px;"
            f"  font-weight: {weight};"
            f"}}"
            f"QPushButton:hover {{ color: {T['steel04']}; }}"
        )


class TopBar(QWidget):
    tab_changed = Signal(str)
    export_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(HEIGHT)
        self.setStyleSheet(
            f"background: {T['bg']}; border-bottom: 1px solid {T['rule']};"
        )

        h = QHBoxLayout(self)
        h.setContentsMargins(22, 0, 22, 0)
        h.setSpacing(0)

        # Mark + wordmark
        mark = _Mark()
        h.addWidget(mark)
        self._wordmark = QLabel("PORTAL FRAME")
        self._wordmark.setStyleSheet(
            f"color: {T['steel04']};"
            f"padding-left: 10px;"
            f"background: transparent;"
        )
        self._wordmark.setFont(_font(
            10, weight=QFont.Weight.Medium,
            family=FONTS["detail"], letter_spacing_em=0.16,
        ))
        h.addWidget(self._wordmark)
        sep = QWidget()
        sep.setFixedWidth(1)
        sep.setStyleSheet(f"background: {T['rule']}; margin: 14px 22px;")
        h.addWidget(sep)

        # Tabs
        self._tabs: dict[str, _TabButton] = {}
        for name in TABS:
            b = _TabButton(name)
            b.clicked.connect(lambda *_a, n=name: self._pick(n))
            self._tabs[name] = b
            h.addWidget(b)
        self._active = TABS[0]
        self._tabs[self._active].set_active(True)

        h.addStretch(1)

        # Export SpaceGass ghost button (left of status pill)
        from portal_frame.gui_qt.widgets.fs.button import FsBtnGhost
        self.export_btn = FsBtnGhost("Export SpaceGass", dense=True)
        self.export_btn.clicked.connect(self.export_clicked.emit)
        h.addWidget(self.export_btn)

        # Small spacer between export button and status pill
        spacer = QWidget()
        spacer.setFixedWidth(14)
        h.addWidget(spacer)

        # Status pill
        self._status_lbl = QLabel("")
        # Programmatic font with tracked detail letter-spacing.
        self._status_font = _font(
            10, family=FONTS["detail"], letter_spacing_em=0.08,
        )
        self._status_lbl.setFont(self._status_font)
        h.addWidget(self._status_lbl)
        self.set_status("idle")

    def _pick(self, name: str) -> None:
        if name == self._active:
            return
        self._tabs[self._active].set_active(False)
        self._active = name
        self._tabs[name].set_active(True)
        self.tab_changed.emit(name)

    def set_active_tab(self, name: str) -> None:
        if name in self._tabs:
            self._pick(name)

    def set_status(self, status: str) -> None:
        """status in {'idle','analysing','complete','stale'}"""
        states = {
            "idle":      ("NOT ANALYSED",       T["steel03"]),
            "analysing": ("ANALYSING…",    T["steel04"]),
            "complete":  ("ANALYSIS COMPLETE",  T["energy"]),
            "stale":     ("RESULTS STALE",      T["warn"]),
        }
        text, col = states.get(status, states["idle"])
        self._status_lbl.setText(f"●  {text}")
        # Reapply colour via stylesheet; letter-spacing stays via font.
        self._status_lbl.setStyleSheet(
            f"color: {col}; background: transparent;"
        )
        self._status_lbl.setFont(self._status_font)
