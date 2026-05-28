"""FsSelect — custom dropdown. NOT a QComboBox.

Per pf-controls.jsx::FS.Select. Closed state = button styled like an
input. Open state = panel under the button with `card` bg + strong-rule
border + scroll. Options may be plain strings or dicts with `value`,
`label`, `detail`.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


def _normalise(opts):
    return [
        o if isinstance(o, dict) else {"value": o, "label": str(o)}
        for o in opts
    ]


class _Panel(QFrame):
    """Popup panel that notifies its owner when auto-closed (outside click / Escape).

    Qt's Popup window flag auto-hides on outside click but does not call
    `close()` — so we hook `hideEvent` to reset the owner's reference and
    button styling, preventing orphan-frame accumulation.
    """

    def __init__(self, owner: "FsSelect") -> None:
        super().__init__(owner, Qt.WindowType.Popup)
        self._owner = owner

    def hideEvent(self, e):  # noqa: N802
        super().hideEvent(e)
        owner = self._owner
        if owner is not None and owner._panel is self:
            owner._panel = None
            owner._btn.setStyleSheet(owner._btn_style(open_=False))


class FsSelect(QWidget):
    value_changed = Signal(str)

    def __init__(self, value: str, options: list,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._opts = _normalise(options)
        self._value = value
        self._panel: _Panel | None = None

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)

        self._btn = QPushButton(self._label_for(value))
        self._btn.setStyleSheet(self._btn_style(open_=False))
        self._btn.clicked.connect(self._toggle)
        h.addWidget(self._btn, 1)

    @staticmethod
    def _btn_style(open_: bool) -> str:
        border = T["steel03"] if open_ else T["rule"]
        return (
            f"QPushButton {{"
            f"  background: {T['input']};"
            f"  color: {T['white']};"
            f"  border: 1px solid {border};"
            f"  border-radius: 2px;"
            f"  padding: 5px 10px;"
            f"  text-align: left;"
            f"  font-family: '{FONTS['text']}';"
            f"  font-size: 13px;"
            f"}}"
        )

    def _label_for(self, v: str) -> str:
        for o in self._opts:
            if o["value"] == v:
                return f"{o['label']}  ▾"
        return f"{v}  ▾"

    def value(self) -> str:
        return self._value

    def set_value(self, v: str) -> None:
        if v == self._value:
            return
        self._value = v
        self._btn.setText(self._label_for(v))
        self.value_changed.emit(v)

    def set_options(self, options: list, keep_value: bool = True) -> None:
        self._opts = _normalise(options)
        if not keep_value or self._value not in {o["value"] for o in self._opts}:
            self._value = self._opts[0]["value"] if self._opts else ""
        self._btn.setText(self._label_for(self._value))

    def _toggle(self) -> None:
        if self._panel and self._panel.isVisible():
            self._close_panel()
        else:
            self._open_panel()

    def _open_panel(self) -> None:
        self._btn.setStyleSheet(self._btn_style(open_=True))
        p = _Panel(self)
        p.setStyleSheet(
            f"background: {T['card']};"
            f"border: 1px solid {T['rule_strong']};"
            f"border-radius: 2px;"
        )
        outer = QVBoxLayout(p)
        outer.setContentsMargins(2, 2, 2, 2)
        outer.setSpacing(0)

        scroll = QScrollArea(p)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        scroll.setWidget(inner)
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)

        for o in self._opts:
            row = self._make_option_row(o, p)
            col.addWidget(row)
        col.addStretch(1)

        outer.addWidget(scroll)
        p.setMinimumWidth(self._btn.width())
        p.setMaximumHeight(min(320, 38 * len(self._opts) + 10))

        gp = self._btn.mapToGlobal(self._btn.rect().bottomLeft())
        p.move(gp.x(), gp.y() + 2)
        p.show()
        self._panel = p

    def _close_panel(self) -> None:
        if self._panel:
            self._panel.close()
            self._panel = None
        self._btn.setStyleSheet(self._btn_style(open_=False))

    def _make_option_row(self, o: dict, panel: QFrame) -> QWidget:
        row = QPushButton(panel)
        text = o["label"]
        if o.get("detail"):
            text = f"{o['label']}\n{o['detail']}"
        row.setText(text)
        active = (o["value"] == self._value)
        bg = "rgba(255,255,255,0.06)" if active else "transparent"
        row.setStyleSheet(
            f"QPushButton {{"
            f"  background: {bg};"
            f"  color: {T['white']};"
            f"  border: none; border-radius: 2px;"
            f"  padding: 7px 12px; text-align: left;"
            f"  font-family: '{FONTS['text']}'; font-size: 13px;"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.04); }}"
        )
        row.clicked.connect(lambda *_a, v=o["value"]: self._pick(v))
        return row

    def _pick(self, v: str) -> None:
        self.set_value(v)
        self._close_panel()

    # ── LabeledCombo compatibility shims ────────────────────────────────────

    def get(self) -> str:
        """LabeledCombo compat alias for value()."""
        return self.value()

    def set(self, v: str) -> None:
        """LabeledCombo compat alias for set_value()."""
        self.set_value(v)

    def set_values(self, options: list, keep_value: bool = True) -> None:
        """LabeledCombo compat alias for set_options()."""
        self.set_options(options, keep_value=keep_value)
