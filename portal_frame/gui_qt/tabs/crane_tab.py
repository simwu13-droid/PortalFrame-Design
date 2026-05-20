"""Crane tab — gantry crane loading inputs (Gc, Qc, Hc transverse)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import COLORS, FONT_HEADER, FONT_MONO, FONT_SMALL
from portal_frame.gui_qt.widgets import LabeledLineEdit
from portal_frame.models.crane import CraneInputs, CraneTransverseCombo


class CraneTab(QWidget):
    """Gantry crane inputs: Gc/Qc vertical loads + dynamic ULS/SLS Hc rows."""

    inputs_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        header = QLabel("GANTRY CRANE LOADING")
        header.setFont(FONT_HEADER)
        layout.addWidget(header)

        self.enabled = QCheckBox("Enable Gantry Crane Loading")
        self.enabled.toggled.connect(self._on_enable_toggled)
        layout.addWidget(self.enabled)

        self._content = QWidget()
        c_layout = QVBoxLayout(self._content)
        c_layout.setContentsMargins(0, 0, 0, 0)
        c_layout.setSpacing(6)

        params_h = QLabel("CRANE PARAMETERS")
        params_h.setFont(FONT_HEADER)
        c_layout.addWidget(params_h)

        self.rail_height = LabeledLineEdit("Rail Height", default="3.0", unit="m")
        c_layout.addWidget(self.rail_height)

        gc_h = QLabel("CRANE DEAD LOAD (Gc) -- unfactored")
        gc_h.setFont(FONT_HEADER)
        c_layout.addWidget(gc_h)
        self.gc_left = LabeledLineEdit("Gc Left Bracket", default="0.0", unit="kN")
        self.gc_right = LabeledLineEdit("Gc Right Bracket", default="0.0", unit="kN")
        c_layout.addWidget(self.gc_left)
        c_layout.addWidget(self.gc_right)

        qc_h = QLabel("CRANE LIVE LOAD (Qc) -- unfactored")
        qc_h.setFont(FONT_HEADER)
        c_layout.addWidget(qc_h)
        self.qc_left = LabeledLineEdit("Qc Left Bracket", default="0.0", unit="kN")
        self.qc_right = LabeledLineEdit("Qc Right Bracket", default="0.0", unit="kN")
        c_layout.addWidget(self.qc_left)
        c_layout.addWidget(self.qc_right)

        # ULS transverse rows
        uls_h = QLabel("TRANSVERSE ULS (Hc) -- pre-factored from manufacturer")
        uls_h.setFont(FONT_HEADER)
        c_layout.addWidget(uls_h)
        self._uls_container = QVBoxLayout()
        self._uls_container.setSpacing(2)
        c_layout.addLayout(self._uls_container)
        self._uls_rows: list[tuple[QWidget, QLineEdit, QLineEdit, QLineEdit]] = []
        uls_btns = QHBoxLayout()
        b_add_uls = QPushButton("+ Add ULS Row")
        b_add_uls.clicked.connect(self.add_uls_row)
        b_rem_uls = QPushButton("- Remove Last")
        b_rem_uls.clicked.connect(self.remove_last_uls_row)
        uls_btns.addWidget(b_add_uls)
        uls_btns.addWidget(b_rem_uls)
        uls_btns.addStretch(1)
        c_layout.addLayout(uls_btns)

        # SLS transverse rows
        sls_h = QLabel("TRANSVERSE SLS (Hc) -- pre-factored from manufacturer")
        sls_h.setFont(FONT_HEADER)
        c_layout.addWidget(sls_h)
        self._sls_container = QVBoxLayout()
        self._sls_container.setSpacing(2)
        c_layout.addLayout(self._sls_container)
        self._sls_rows: list[tuple[QWidget, QLineEdit, QLineEdit, QLineEdit]] = []
        sls_btns = QHBoxLayout()
        b_add_sls = QPushButton("+ Add SLS Row")
        b_add_sls.clicked.connect(self.add_sls_row)
        b_rem_sls = QPushButton("- Remove Last")
        b_rem_sls.clicked.connect(self.remove_last_sls_row)
        sls_btns.addWidget(b_add_sls)
        sls_btns.addWidget(b_rem_sls)
        sls_btns.addStretch(1)
        c_layout.addLayout(sls_btns)

        layout.addWidget(self._content)
        layout.addStretch(1)
        self._content.setVisible(False)

        # Wire param fields to signal
        for w in (self.rail_height, self.gc_left, self.gc_right,
                  self.qc_left, self.qc_right):
            w.value_changed.connect(lambda *_: self.inputs_changed.emit())

    # ---- Public API --------------------------------------------------------

    def get_inputs(self) -> CraneInputs | None:
        """Return CraneInputs when enabled, else None."""
        if not self.enabled.isChecked():
            return None
        return CraneInputs(
            rail_height=self.rail_height.get(),
            dead_left=self.gc_left.get(),
            dead_right=self.gc_right.get(),
            live_left=self.qc_left.get(),
            live_right=self.qc_right.get(),
            transverse_uls=self._collect_rows(self._uls_rows),
            transverse_sls=self._collect_rows(self._sls_rows),
        )

    # ---- State persistence -------------------------------------------------

    def get_state(self) -> dict:
        """Return a flat dict of every user-input widget value."""
        return {
            "enabled": self.enabled.isChecked(),
            "rail_height": self.rail_height.text(),
            "gc_left": self.gc_left.text(),
            "gc_right": self.gc_right.text(),
            "qc_left": self.qc_left.text(),
            "qc_right": self.qc_right.text(),
            "uls_rows": [
                {"name": name.text(), "left": left.text(), "right": right.text()}
                for _, name, left, right in self._uls_rows
            ],
            "sls_rows": [
                {"name": name.text(), "left": left.text(), "right": right.text()}
                for _, name, left, right in self._sls_rows
            ],
        }

    def set_state(self, state: dict) -> None:
        """Apply a state dict. Unknown keys are silently ignored."""
        if "rail_height" in state:
            self.rail_height.set(str(state["rail_height"]))
        if "gc_left" in state:
            self.gc_left.set(str(state["gc_left"]))
        if "gc_right" in state:
            self.gc_right.set(str(state["gc_right"]))
        if "qc_left" in state:
            self.qc_left.set(str(state["qc_left"]))
        if "qc_right" in state:
            self.qc_right.set(str(state["qc_right"]))
        # Rebuild ULS rows
        if "uls_rows" in state:
            while self._uls_rows:
                self._remove_last(self._uls_rows)
            for row_data in state["uls_rows"]:
                self.add_uls_row()
                _, name_edit, left_edit, right_edit = self._uls_rows[-1]
                name_edit.setText(row_data.get("name", ""))
                left_edit.setText(row_data.get("left", "0.0"))
                right_edit.setText(row_data.get("right", "0.0"))
        # Rebuild SLS rows
        if "sls_rows" in state:
            while self._sls_rows:
                self._remove_last(self._sls_rows)
            for row_data in state["sls_rows"]:
                self.add_sls_row()
                _, name_edit, left_edit, right_edit = self._sls_rows[-1]
                name_edit.setText(row_data.get("name", ""))
                left_edit.setText(row_data.get("left", "0.0"))
                right_edit.setText(row_data.get("right", "0.0"))
        # enabled last so content panel visibility is set correctly
        if "enabled" in state:
            self.enabled.setChecked(bool(state["enabled"]))

    def add_uls_row(self) -> None:
        """Append a new ULS transverse (Hc) row."""
        self._add_row(self._uls_container, self._uls_rows, "Hc")

    def add_sls_row(self) -> None:
        """Append a new SLS transverse (Hc) row."""
        self._add_row(self._sls_container, self._sls_rows, "Hcs")

    def remove_last_uls_row(self) -> None:
        """Remove the most-recently-added ULS row."""
        self._remove_last(self._uls_rows)

    def remove_last_sls_row(self) -> None:
        """Remove the most-recently-added SLS row."""
        self._remove_last(self._sls_rows)

    # ---- Internal ----------------------------------------------------------

    def _on_enable_toggled(self, checked: bool) -> None:
        self._content.setVisible(checked)
        self.inputs_changed.emit()

    def _add_row(
        self,
        container: QVBoxLayout,
        rows_list: list,
        prefix: str,
    ) -> None:
        """Build one name/left/right row and append it to rows_list."""
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(4)

        idx = len(rows_list) + 1
        name_edit = QLineEdit(f"{prefix}{idx}")
        name_edit.setFont(FONT_MONO)
        name_edit.setFixedWidth(80)

        left_lbl = QLabel("L:")
        left_lbl.setFont(FONT_SMALL)
        left_edit = QLineEdit("0.0")
        left_edit.setFont(FONT_MONO)
        left_edit.setFixedWidth(80)

        right_lbl = QLabel("R:")
        right_lbl.setFont(FONT_SMALL)
        right_edit = QLineEdit("0.0")
        right_edit.setFont(FONT_MONO)
        right_edit.setFixedWidth(80)

        unit_lbl = QLabel("kN")
        unit_lbl.setFont(FONT_SMALL)
        unit_lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")

        for w in (name_edit, left_lbl, left_edit, right_lbl, right_edit, unit_lbl):
            row_layout.addWidget(w)
        row_layout.addStretch(1)

        container.addWidget(row_widget)
        rows_list.append((row_widget, name_edit, left_edit, right_edit))

        for e in (name_edit, left_edit, right_edit):
            e.textChanged.connect(lambda *_: self.inputs_changed.emit())
        self.inputs_changed.emit()

    def _remove_last(self, rows_list: list) -> None:
        """Remove the last row widget from the list."""
        if not rows_list:
            return
        row_widget, *_ = rows_list.pop()
        row_widget.setParent(None)
        row_widget.deleteLater()
        self.inputs_changed.emit()

    def _collect_rows(self, rows_list: list) -> list[CraneTransverseCombo]:
        """Parse all rows into CraneTransverseCombo instances, skipping bad floats."""
        combos: list[CraneTransverseCombo] = []
        for _, name_edit, left_edit, right_edit in rows_list:
            try:
                combos.append(CraneTransverseCombo(
                    name=name_edit.text(),
                    left=float(left_edit.text()),
                    right=float(right_edit.text()),
                ))
            except ValueError:
                pass
        return combos
