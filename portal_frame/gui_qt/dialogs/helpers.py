"""Helpers shared across the Qt dialog widgets.

TextVar gives _wall_vars/_roof_vars dict-of-vars parity with the Tk
StringVar pattern, so the same pure synthesis function can read both
codebases without an adapter shim.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLineEdit, QWidget

from portal_frame.gui_qt.theme import COLORS, FONT_MONO


class TextVar(QObject):
    """Minimal StringVar analogue: get/set with a `changed(str)` signal."""

    changed = Signal(str)

    def __init__(self, initial: str = "") -> None:
        super().__init__()
        self._value = str(initial)

    def get(self) -> str:
        return self._value

    def set(self, value) -> None:
        new = str(value)
        if new != self._value:
            self._value = new
            self.changed.emit(new)


def styled_line_edit(parent: QWidget, var: TextVar, width: int = 60) -> QLineEdit:
    """QLineEdit two-way-bound to a TextVar."""
    le = QLineEdit(var.get(), parent)
    le.setFont(FONT_MONO)
    le.setFixedWidth(width)
    le.setStyleSheet(
        f"QLineEdit {{ background: {COLORS['bg_input']};"
        f" color: {COLORS['fg_bright']};"
        f" border: 1px solid {COLORS['border']};"
        f" padding: 1px 3px; }}"
        f"QLineEdit:focus {{ border: 1px solid {COLORS['accent']}; }}"
    )
    # textChanged fires for both user edits and programmatic setText() calls.
    # Guard against the feedback loop: var.set() is a no-op when the value is
    # already identical, so the only extra work is a redundant string compare.
    le.textChanged.connect(var.set)
    var.changed.connect(lambda s, w=le: w.setText(s) if w.text() != s else None)
    return le
