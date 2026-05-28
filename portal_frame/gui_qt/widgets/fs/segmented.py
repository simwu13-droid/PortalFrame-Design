"""FsSegmented — contiguous button group with internal hairline dividers.

Active button = white bg + steel01 text. NEVER use energy here; energy
is rationed to primary CTA / PASS / focus halo only.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


def _norm(opts):
    return [
        o if isinstance(o, dict) else {"value": o, "label": str(o)}
        for o in opts
    ]


class FsSegmented(QWidget):
    value_changed = Signal(str)

    def __init__(self, value: str, options: list,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._opts = _norm(options)
        self._value = value
        self._buttons: dict[str, QPushButton] = {}

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.setStyleSheet(
            f"FsSegmented {{ border: 1px solid {T['rule']}; border-radius: 2px; }}"
        )

        for i, o in enumerate(self._opts):
            b = QPushButton(o["label"])
            b.setProperty("seg_value", o["value"])
            b.clicked.connect(lambda *_a, v=o["value"]: self._pick(v))
            border_left = f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            b.setStyleSheet(
                self._btn_style(active=(o["value"] == value), border_left=border_left)
            )
            self._buttons[o["value"]] = b
            h.addWidget(b)

    @staticmethod
    def _btn_style(*, active: bool, border_left: str) -> str:
        bg = T["white"] if active else "transparent"
        fg = T["steel01"] if active else T["steel04"]
        weight = 500 if active else 400
        return (
            f"QPushButton {{"
            f"  background: {bg};"
            f"  color: {fg};"
            f"  border: none; {border_left}"
            f"  padding: 5px 12px;"
            f"  font-family: '{FONTS['text']}'; font-size: 12px;"
            f"  font-weight: {weight};"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.04); }}"
        )

    def value(self) -> str:
        return self._value

    def set_value(self, v: str) -> None:
        if v == self._value or v not in self._buttons:
            return
        self._value = v
        for val, btn in self._buttons.items():
            i = list(self._buttons).index(val)
            border_left = f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            btn.setStyleSheet(self._btn_style(active=(val == v), border_left=border_left))
        self.value_changed.emit(v)

    def _pick(self, v: str) -> None:
        self.set_value(v)
