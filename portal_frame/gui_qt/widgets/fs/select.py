"""FsSelect — custom dropdown. NOT a QComboBox.

Per pf-controls.jsx::FS.Select. Closed state = button styled like an
input. Open state = panel under the button with `card` bg + strong-rule
border + scroll. Options may be plain strings or dicts with `value`,
`label`, `detail`.

Behaviour (Excel-style, restored from the old Tk LabeledCombo):
  - Open the panel → a search field is focused; typing filters the rows
    by case-insensitive substring on label/value.
  - Up / Down move the highlight, Enter commits it, Esc closes.
  - Mouse wheel scrolls the open list; on the *closed* control it cycles
    the selected value up/down (like a native combo box).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLineEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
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


class _SearchField(QLineEdit):
    """Filter input inside the open panel.

    Forwards navigation keys (Up/Down/Enter/Esc) to the owning FsSelect so
    the keyboard can drive the highlighted row; all other keys behave as a
    normal line edit (and drive live filtering via textChanged).
    """

    def __init__(self, owner: "FsSelect") -> None:
        super().__init__()
        self._owner = owner

    def keyPressEvent(self, e):  # noqa: N802
        key = e.key()
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self._owner._move_highlight(1 if key == Qt.Key.Key_Down else -1)
            e.accept()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._owner._commit_highlight()
            e.accept()
            return
        if key == Qt.Key.Key_Escape:
            self._owner._close_panel()
            e.accept()
            return
        super().keyPressEvent(e)


class FsSelect(QWidget):
    value_changed = Signal(str)

    def __init__(self, value: str, options: list,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._opts = _normalise(options)
        self._value = value
        self._panel: _Panel | None = None
        # Open-panel state (reset every open).
        self._rows: list[dict] = []      # [{value,label,detail,btn}]
        self._visible_rows: list[dict] = []
        self._hl_index: int = -1
        self._scroll: QScrollArea | None = None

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

    # ── Mouse wheel ─────────────────────────────────────────────────────────

    def wheelEvent(self, e):  # noqa: N802
        """Cycle the value when the closed control is scrolled.

        Up → previous option, down → next, clamped at the ends. When the
        panel is open this is not used — the panel's own scroll area handles
        wheel events over the list.
        """
        if self._panel is not None and self._panel.isVisible():
            super().wheelEvent(e)
            return
        if not self._opts:
            super().wheelEvent(e)
            return
        idx = self._index_of(self._value)
        if idx < 0:
            idx = 0
        step = -1 if e.angleDelta().y() > 0 else 1
        new_idx = max(0, min(len(self._opts) - 1, idx + step))
        if new_idx != idx:
            self.set_value(self._opts[new_idx]["value"])
        e.accept()

    def _index_of(self, v: str) -> int:
        for i, o in enumerate(self._opts):
            if o["value"] == v:
                return i
        return -1

    # ── Open / close ────────────────────────────────────────────────────────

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
        outer.setSpacing(2)

        # Search / filter field (Excel-style type-to-filter).
        search = _SearchField(self)
        search.setPlaceholderText("Type to filter…")
        search.setStyleSheet(
            f"QLineEdit {{"
            f"  background: {T['input']};"
            f"  color: {T['white']};"
            f"  border: 1px solid {T['rule']};"
            f"  border-radius: 2px;"
            f"  padding: 5px 8px;"
            f"  font-family: '{FONTS['text']}'; font-size: 13px;"
            f"}}"
        )
        search.textChanged.connect(self._apply_filter)
        outer.addWidget(search)
        self._search = search

        scroll = QScrollArea(p)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        scroll.setWidget(inner)
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)

        self._rows = []
        for o in self._opts:
            row = self._make_option_row(o, p)
            col.addWidget(row["btn"])
            self._rows.append(row)
        col.addStretch(1)
        self._scroll = scroll

        outer.addWidget(scroll)
        p.setMinimumWidth(self._btn.width())
        # Height = search field (~34) + rows, capped so long lists scroll.
        p.setMaximumHeight(min(360, 38 * len(self._opts) + 48))

        gp = self._btn.mapToGlobal(self._btn.rect().bottomLeft())
        p.move(gp.x(), gp.y() + 2)
        p.show()
        self._panel = p

        # Seed filter (all visible) + highlight the current value, then focus
        # the search field so typing filters immediately.
        self._apply_filter("")
        search.setFocus(Qt.FocusReason.PopupFocusReason)

    def _close_panel(self) -> None:
        if self._panel:
            self._panel.close()
            self._panel = None
        self._rows = []
        self._visible_rows = []
        self._hl_index = -1
        self._scroll = None
        self._btn.setStyleSheet(self._btn_style(open_=False))

    # ── Rows / filtering / highlight ──────────────────────────────────────────

    def _make_option_row(self, o: dict, panel: QFrame) -> dict:
        btn = QPushButton(panel)
        text = o["label"]
        if o.get("detail"):
            text = f"{o['label']}\n{o['detail']}"
        btn.setText(text)
        btn.clicked.connect(lambda *_a, v=o["value"]: self._pick(v))
        row = {
            "value": o["value"], "label": o["label"],
            "detail": o.get("detail", ""), "btn": btn,
        }
        # Hovering a row moves the keyboard highlight to it for consistency.
        btn.installEventFilter(self)
        btn.setProperty("fsRowValue", o["value"])
        return row

    def eventFilter(self, obj, ev):  # noqa: N802
        if ev.type() == QEvent.Type.Enter:
            v = obj.property("fsRowValue")
            if v is not None:
                for i, r in enumerate(self._visible_rows):
                    if r["value"] == v:
                        self._set_highlight(i, scroll=False)
                        break
        return super().eventFilter(obj, ev)

    def _apply_filter(self, text: str) -> None:
        needle = (text or "").strip().lower()
        self._visible_rows = []
        for r in self._rows:
            hay = f"{r['label']} {r['value']} {r['detail']}".lower()
            match = needle in hay
            r["btn"].setVisible(match)
            if match:
                self._visible_rows.append(r)
        # Highlight the current value if visible, else the first visible row.
        hl = 0
        for i, r in enumerate(self._visible_rows):
            if r["value"] == self._value:
                hl = i
                break
        self._set_highlight(hl if self._visible_rows else -1)

    def _row_style(self, *, highlighted: bool, active: bool) -> str:
        if highlighted:
            bg = "rgba(255,255,255,0.12)"
        elif active:
            bg = "rgba(255,255,255,0.06)"
        else:
            bg = "transparent"
        return (
            f"QPushButton {{"
            f"  background: {bg};"
            f"  color: {T['white']};"
            f"  border: none; border-radius: 2px;"
            f"  padding: 7px 12px; text-align: left;"
            f"  font-family: '{FONTS['text']}'; font-size: 13px;"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.10); }}"
        )

    def _set_highlight(self, index: int, *, scroll: bool = True) -> None:
        self._hl_index = index
        for i, r in enumerate(self._visible_rows):
            r["btn"].setStyleSheet(self._row_style(
                highlighted=(i == index),
                active=(r["value"] == self._value),
            ))
        if scroll and 0 <= index < len(self._visible_rows) and self._scroll:
            self._scroll.ensureWidgetVisible(self._visible_rows[index]["btn"])

    def _move_highlight(self, delta: int) -> None:
        if not self._visible_rows:
            return
        cur = self._hl_index if self._hl_index >= 0 else 0
        new = max(0, min(len(self._visible_rows) - 1, cur + delta))
        self._set_highlight(new)

    def _commit_highlight(self) -> None:
        if 0 <= self._hl_index < len(self._visible_rows):
            self._pick(self._visible_rows[self._hl_index]["value"])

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
