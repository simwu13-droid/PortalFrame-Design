"""Combos tab — read-only NZ load combination summary + live table."""
from __future__ import annotations

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import FONT_MONO
from portal_frame.gui_qt.widgets.fs import FsSection


_STATIC_TEXT = (
    "ULS-1: 1.35G              (101+)\n"
    "ULS-2: 1.2G + 1.5Q\n"
    "ULS-n: 1.2G + Wu  (per wind case)\n"
    "ULS-n: 0.9G + Wu  (per wind case)\n"
    "ULS-n: 1.0G + E+  (if EQ enabled)\n"
    "ULS-n: 1.0G + E-  (if EQ enabled)\n"
    "SLS-1: G + 0.7Q           (201+)\n"
    "SLS-2: G\n"
    "SLS-n: G + Ws  (per wind case)\n"
    "SLS-n: G + E(s)  (if EQ enabled)\n\n"
    "Table 4.1 roof factors: psi_s=0.7, psi_l=0.0, psi_c=0.0\n"
    "EQ combo: G factor = 1.0 (not 1.2), Q drops out (psi_c=0)"
)


def _category(name: str, desc: str) -> str:
    if name.startswith("ULS"):
        if "E+" in desc or "E-" in desc:
            return "ULS-EQ"
        if "W" in desc:
            return "ULS-Wind"
        return "ULS-GQ"
    if "wind only" in desc.lower():
        return "SLS-Wind Only"
    if "E(s)" in desc or "E+" in desc:
        return "SLS-EQ"
    if "W" in desc:
        return "SLS-Wind"
    return "SLS"


class CombosTab(QWidget):
    combo_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        section = FsSection("Combinations", right_text="AS/NZS 1170.0:2002")
        layout.addWidget(section)

        static = QLabel(_STATIC_TEXT)
        static.setFont(FONT_MONO)
        static.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        section.addWidget(static)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Name", "Description", "Category"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        section.addWidget(self.table)
        layout.addStretch(1)

    def set_combos(self, combos: dict[str, str]) -> None:
        self.table.setRowCount(0)
        for i, (name, desc) in enumerate(combos.items()):
            self.table.insertRow(i)
            self.table.setItem(i, 0, QTableWidgetItem(name))
            self.table.setItem(i, 1, QTableWidgetItem(desc))
            self.table.setItem(i, 2, QTableWidgetItem(_category(name, desc)))

    def clear_combos(self) -> None:
        self.table.setRowCount(0)

    def _on_selection_changed(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        name_item = self.table.item(rows[0].row(), 0)
        if name_item is not None:
            self.combo_selected.emit(name_item.text())
