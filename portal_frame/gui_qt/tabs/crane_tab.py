"""Crane tab — gantry crane loading inputs (Gc, Qc, Hc transverse)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import COLORS, FONT_MONO, FONT_SMALL
from portal_frame.gui_qt.widgets.fs import FsBtnGhost, FsCheck, FsField, FsSection
from portal_frame.models.crane import CraneInputs, CraneTransverseCombo


class CraneTab(QWidget):
    """Gantry crane inputs: Gc/Qc vertical loads + dynamic ULS/SLS Hc rows."""

    inputs_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # ── Crane (enable + bracket data) ────────────────────────────────────
        crane_sec = FsSection("Crane")
        layout.addWidget(crane_sec)

        self.enabled = FsCheck("Enable Gantry Crane Loading")
        self.enabled.toggled.connect(self._on_enable_toggled)
        crane_sec.addWidget(self.enabled)

        self._content = QWidget()
        c_layout = QVBoxLayout(self._content)
        c_layout.setContentsMargins(0, 0, 0, 0)
        c_layout.setSpacing(6)

        self.rail_height = FsField("Rail Height", value=3.0, unit="m",
                                   step=0.1, minimum=0.0, maximum=50.0)
        c_layout.addWidget(self.rail_height)

        self.gc_left  = FsField("Gc Left Bracket",  value=0.0, unit="kN",
                                step=1.0, minimum=0.0, maximum=1e6)
        self.gc_right = FsField("Gc Right Bracket", value=0.0, unit="kN",
                                step=1.0, minimum=0.0, maximum=1e6)
        c_layout.addWidget(self.gc_left)
        c_layout.addWidget(self.gc_right)

        self.qc_left  = FsField("Qc Left Bracket",  value=0.0, unit="kN",
                                step=1.0, minimum=0.0, maximum=1e6)
        self.qc_right = FsField("Qc Right Bracket", value=0.0, unit="kN",
                                step=1.0, minimum=0.0, maximum=1e6)
        c_layout.addWidget(self.qc_left)
        c_layout.addWidget(self.qc_right)
        crane_sec.addWidget(self._content)

        # ── Hc — transverse ULS ──────────────────────────────────────────────
        uls_sec = FsSection("Hc — transverse ULS")
        layout.addWidget(uls_sec)

        self._uls_container = QVBoxLayout()
        self._uls_container.setSpacing(2)
        uls_sec.addLayout(self._uls_container)
        self._uls_rows: list[tuple[QWidget, QLineEdit, QLineEdit, QLineEdit]] = []

        uls_btns = QHBoxLayout()
        b_add_uls = FsBtnGhost("+ Add ULS Row", dense=True)
        b_add_uls.clicked.connect(self.add_uls_row)
        b_rem_uls = FsBtnGhost("− Remove Last", dense=True)
        b_rem_uls.clicked.connect(self.remove_last_uls_row)
        uls_btns.addWidget(b_add_uls)
        uls_btns.addWidget(b_rem_uls)
        uls_btns.addStretch(1)
        uls_sec.addLayout(uls_btns)

        # ── Hc — transverse SLS ──────────────────────────────────────────────
        sls_sec = FsSection("Hc — transverse SLS")
        layout.addWidget(sls_sec)

        self._sls_container = QVBoxLayout()
        self._sls_container.setSpacing(2)
        sls_sec.addLayout(self._sls_container)
        self._sls_rows: list[tuple[QWidget, QLineEdit, QLineEdit, QLineEdit]] = []

        sls_btns = QHBoxLayout()
        b_add_sls = FsBtnGhost("+ Add SLS Row", dense=True)
        b_add_sls.clicked.connect(self.add_sls_row)
        b_rem_sls = FsBtnGhost("− Remove Last", dense=True)
        b_rem_sls.clicked.connect(self.remove_last_sls_row)
        sls_btns.addWidget(b_add_sls)
        sls_btns.addWidget(b_rem_sls)
        sls_btns.addStretch(1)
        sls_sec.addLayout(sls_btns)

        layout.addStretch(1)
        self._content.setVisible(False)

        # Wire param fields to signal
        for w in (self.rail_height, self.gc_left, self.gc_right,
                  self.qc_left, self.qc_right):
            w.value_changed.connect(lambda *_: self.inputs_changed.emit())

    # ---- Public API --------------------------------------------------------

    def get_inputs(self) -> CraneInputs | None:
        """Return CraneInputs when enabled, else None."""
        if not self.enabled.is_checked():
            return None
        return CraneInputs(
            rail_height=self.rail_height.value(),
            dead_left=self.gc_left.value(),
            dead_right=self.gc_right.value(),
            live_left=self.qc_left.value(),
            live_right=self.qc_right.value(),
            transverse_uls=self._collect_rows(self._uls_rows),
            transverse_sls=self._collect_rows(self._sls_rows),
        )

    # ---- State persistence -------------------------------------------------

    def get_state(self) -> dict:
        return {
            "enabled":     self.enabled.is_checked(),
            "rail_height": self.rail_height.text(),
            "gc_left":     self.gc_left.text(),
            "gc_right":    self.gc_right.text(),
            "qc_left":     self.qc_left.text(),
            "qc_right":    self.qc_right.text(),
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
        if "uls_rows" in state:
            while self._uls_rows:
                self._remove_last(self._uls_rows)
            for row_data in state["uls_rows"]:
                self.add_uls_row()
                _, name_edit, left_edit, right_edit = self._uls_rows[-1]
                name_edit.setText(row_data.get("name", ""))
                left_edit.setText(row_data.get("left", "0.0"))
                right_edit.setText(row_data.get("right", "0.0"))
        if "sls_rows" in state:
            while self._sls_rows:
                self._remove_last(self._sls_rows)
            for row_data in state["sls_rows"]:
                self.add_sls_row()
                _, name_edit, left_edit, right_edit = self._sls_rows[-1]
                name_edit.setText(row_data.get("name", ""))
                left_edit.setText(row_data.get("left", "0.0"))
                right_edit.setText(row_data.get("right", "0.0"))
        if "enabled" in state:
            self.enabled.set_checked(bool(state["enabled"]))

    def add_uls_row(self) -> None:
        self._add_row(self._uls_container, self._uls_rows, "Hc")

    def add_sls_row(self) -> None:
        self._add_row(self._sls_container, self._sls_rows, "Hcs")

    def remove_last_uls_row(self) -> None:
        self._remove_last(self._uls_rows)

    def remove_last_sls_row(self) -> None:
        self._remove_last(self._sls_rows)

    # ---- Internal ----------------------------------------------------------

    def _on_enable_toggled(self, checked: bool) -> None:
        self._content.setVisible(checked)
        self.inputs_changed.emit()

    def _add_row(self, container, rows_list, prefix: str) -> None:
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
        if not rows_list:
            return
        row_widget, *_ = rows_list.pop()
        row_widget.setParent(None)
        row_widget.deleteLater()
        self.inputs_changed.emit()

    def _collect_rows(self, rows_list: list) -> list[CraneTransverseCombo]:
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
