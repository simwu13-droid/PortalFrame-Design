"""StiffenerEditor — table-only multi-segment section layout editor (M6.7a)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import FONT
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


class StiffenerEditor(QWidget):
    """Multi-segment section layout editor.

    Displays a QTableWidget with From / To / Section columns.
    No drag bar in this revision — table-only editing.
    """

    value_changed = Signal()

    def __init__(
        self,
        section_names: list[str],
        base_section: str,
        total_length_m: float,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._section_names = list(section_names)
        self._total_length = float(total_length_m)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.addWidget(QLabel("Base:"))
        self.base_combo = QComboBox()
        self.base_combo.addItems(self._section_names)
        if base_section in self._section_names:
            self.base_combo.setCurrentText(base_section)
        self.base_combo.currentTextChanged.connect(lambda _: self.value_changed.emit())
        top.addWidget(self.base_combo, stretch=1)
        layout.addLayout(top)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["From (m)", "To (m)", "Section"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.table.itemChanged.connect(lambda _: self.value_changed.emit())
        layout.addWidget(self.table, stretch=1)

        btns = QHBoxLayout()
        self.add_btn = QPushButton("+ Add segment")
        self.add_btn.clicked.connect(self.add_segment)
        self.remove_btn = QPushButton("- Remove selected")
        self.remove_btn.clicked.connect(self.remove_selected_segment)
        btns.addWidget(self.add_btn)
        btns.addWidget(self.remove_btn)
        layout.addLayout(btns)

        self._set_rows([(0.0, self._total_length, base_section)])

    # ── Public API ────────────────────────────────────────────────────

    def get_layout(self) -> StiffenerLayout:
        segments: list[StiffenerSegment] = []
        for r in range(self.table.rowCount()):
            try:
                t0 = float(self._cell_text(r, 0))
                t1 = float(self._cell_text(r, 1))
                sec = self._cell_section(r)
            except (ValueError, TypeError):
                continue
            length = max(0.0, t1 - t0)
            segments.append(StiffenerSegment(length_m=length, section_name=sec))
        if not segments:
            segments = [StiffenerSegment(
                length_m=self._total_length,
                section_name=self.base_combo.currentText(),
            )]
        return StiffenerLayout(
            base_section=self.base_combo.currentText(),
            segments=segments,
        )

    def set_layout(self, layout: StiffenerLayout) -> None:
        if layout.base_section in self._section_names:
            self.base_combo.setCurrentText(layout.base_section)
        rows: list[tuple[float, float, str]] = []
        cursor = 0.0
        for seg in layout.segments:
            rows.append((cursor, cursor + seg.length_m, seg.section_name))
            cursor += seg.length_m
        self._set_rows(rows)

    def set_total_length(self, length_m: float) -> None:
        self._total_length = float(length_m)

    def add_segment(self) -> None:
        last_to = 0.0
        if self.table.rowCount() > 0:
            try:
                last_to = float(self._cell_text(self.table.rowCount() - 1, 1))
            except (ValueError, TypeError):
                pass
        new_to = min(last_to + 0.5, self._total_length)
        self._append_row(last_to, new_to, self.base_combo.currentText())
        self.value_changed.emit()

    def remove_selected_segment(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows or self.table.rowCount() <= 1:
            return
        self.table.removeRow(rows[0].row())
        self.value_changed.emit()

    # ── Private helpers ───────────────────────────────────────────────

    def _cell_text(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text() if item else ""

    def _cell_section(self, row: int) -> str:
        w = self.table.cellWidget(row, 2)
        if isinstance(w, QComboBox):
            return w.currentText()
        item = self.table.item(row, 2)
        return item.text() if item else ""

    def _set_rows(self, rows: list[tuple[float, float, str]]) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for t0, t1, sec in rows:
            self._append_row(t0, t1, sec)
        self.table.blockSignals(False)

    def _append_row(self, t0: float, t1: float, sec: str) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(f"{t0:.2f}"))
        self.table.setItem(r, 1, QTableWidgetItem(f"{t1:.2f}"))
        combo = QComboBox()
        combo.addItems(self._section_names)
        if sec in self._section_names:
            combo.setCurrentText(sec)
        combo.currentTextChanged.connect(lambda _: self.value_changed.emit())
        self.table.setCellWidget(r, 2, combo)
