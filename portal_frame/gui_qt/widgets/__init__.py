"""Reusable Qt widgets — mirrors gui/widgets.py.

LabeledLineEdit: label + QLineEdit + optional unit suffix.
LabeledCombo:    label + QComboBox (M1: simple, non-searchable).

The searchable combo with substring filter + popup listbox from
``gui/widgets.py`` is deferred to M2 when actual tabs need it.
"""
from __future__ import annotations

from typing import Callable, Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from portal_frame.gui_qt.theme import COLORS, FONT, FONT_MONO, FONT_SMALL


class LabeledLineEdit(QWidget):
    """A label + QLineEdit + optional unit suffix.

    Mirrors ``LabeledEntry`` from ``gui/widgets.py``. Public API:
    ``get() -> float`` (returns 0.0 on parse failure for parity),
    ``text() -> str``, ``set(value)``, ``bind_change(callback)``,
    and a ``value_changed`` Qt signal emitting the raw text on
    every keystroke.
    """

    value_changed = Signal(str)

    def __init__(
        self,
        label: str,
        default: str = "",
        unit: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self._label = QLabel(label)
        self._label.setFont(FONT)
        layout.addWidget(self._label)

        self.edit = QLineEdit(str(default))
        self.edit.setFont(FONT_MONO)
        self.edit.setMinimumWidth(80)
        self.edit.textChanged.connect(self.value_changed.emit)
        layout.addWidget(self.edit, stretch=1)

        if unit:
            unit_label = QLabel(unit)
            unit_label.setFont(FONT_SMALL)
            unit_label.setStyleSheet(f"color: {COLORS['fg_dim']};")
            layout.addWidget(unit_label)

    def get(self) -> float:
        try:
            return float(self.edit.text())
        except ValueError:
            return 0.0

    def text(self) -> str:
        return self.edit.text()

    def set(self, value) -> None:
        self.edit.setText(str(value))

    def bind_change(self, callback: Callable[[], None]) -> None:
        self.value_changed.connect(lambda _: callback())


class LabeledCombo(QWidget):
    """A label + QComboBox (M1: simple, non-searchable).

    Mirrors the basic select-from-list functionality of ``LabeledCombo``
    from ``gui/widgets.py``. The searchable popup with substring filter
    is deferred to M2 when actual tabs need it.

    Public API: ``get() -> str``, ``set(value)``, ``set_values(values)``,
    ``bind_change(callback)``, and a ``value_changed`` signal emitting
    the new text on selection.
    """

    value_changed = Signal(str)

    def __init__(
        self,
        label: str,
        values: Iterable[str] | None = None,
        default: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self._label = QLabel(label)
        self._label.setFont(FONT)
        layout.addWidget(self._label)

        self.combo = QComboBox()
        self.combo.setFont(FONT_MONO)
        self.combo.setMinimumWidth(120)
        if values:
            self.combo.addItems(list(values))
        if default:
            idx = self.combo.findText(default)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)
        self.combo.currentTextChanged.connect(self.value_changed.emit)
        layout.addWidget(self.combo, stretch=1)

    def get(self) -> str:
        return self.combo.currentText()

    def set(self, value: str) -> None:
        idx = self.combo.findText(value)
        if idx >= 0:
            self.combo.setCurrentIndex(idx)

    def set_values(self, values: Iterable[str]) -> None:
        current = self.get()
        self.combo.blockSignals(True)
        self.combo.clear()
        items = list(values)
        self.combo.addItems(items)
        self.combo.blockSignals(False)
        if current in items:
            self.set(current)
        elif items:
            self.set(items[0])

    def bind_change(self, callback: Callable[[], None]) -> None:
        self.value_changed.connect(lambda _: callback())
