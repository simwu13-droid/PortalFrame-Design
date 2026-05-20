"""Earthquake tab — NZS 1170.5:2004 equivalent static inputs."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import COLORS, FONT_HEADER, FONT_MONO, FONT_SMALL
from portal_frame.gui_qt.widgets import LabeledCombo, LabeledLineEdit
from portal_frame.models.loads import EarthquakeInputs
from portal_frame.standards.earthquake_nzs1170_5 import (
    NZ_FAULT_DISTANCES,
    NZ_HAZARD_FACTORS,
    calculate_earthquake_forces,
)

_DUCTILITY_PRESETS = [
    "Nominally ductile (mu=1.25, Sp=0.925)",
    "Limited ductile (mu=2.0, Sp=0.7)",
    "Ductile (mu=4.0, Sp=0.7)",
    "Elastic (mu=1.0, Sp=1.0)",
    "Custom",
]


class EarthquakeTab(QWidget):
    """Earthquake inputs + live results panel."""

    inputs_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._geom_provider: Callable[[], object] | None = None
        self._crane_provider: Callable[[], object] | None = None
        self._loads_provider: Callable[[], dict] | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        header = QLabel("EARTHQUAKE  (NZS 1170.5:2004)")
        header.setFont(FONT_HEADER)
        layout.addWidget(header)

        self.enabled = QCheckBox("Include earthquake loading")
        self.enabled.toggled.connect(self._on_enable_toggled)
        layout.addWidget(self.enabled)

        self._content = QWidget()
        content_layout = QVBoxLayout(self._content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(6)

        hz_header = QLabel("SEISMIC HAZARD")
        hz_header.setFont(FONT_HEADER)
        content_layout.addWidget(hz_header)

        self.location = LabeledCombo(
            "Location", values=sorted(NZ_HAZARD_FACTORS.keys()),
            default="Wellington",
        )
        self.location.value_changed.connect(lambda *_: self._on_location_change())
        content_layout.addWidget(self.location)

        self.Z = LabeledLineEdit("Z (hazard factor)", default="0.40")
        content_layout.addWidget(self.Z)

        self.fault_dist_label = QLabel("")
        self.fault_dist_label.setFont(FONT_SMALL)
        self.fault_dist_label.setStyleSheet(f"color: {COLORS['warning']};")
        content_layout.addWidget(self.fault_dist_label)

        self.soil = LabeledCombo(
            "Soil Class", values=["A", "B", "C", "D", "E"], default="C")
        content_layout.addWidget(self.soil)

        dp_header = QLabel("DUCTILITY & IMPORTANCE")
        dp_header.setFont(FONT_HEADER)
        content_layout.addWidget(dp_header)

        self.ductility = LabeledCombo(
            "Ductility Preset", values=_DUCTILITY_PRESETS,
            default=_DUCTILITY_PRESETS[0],
        )
        self.ductility.value_changed.connect(lambda *_: self._on_ductility_change())
        content_layout.addWidget(self.ductility)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        self.mu = LabeledLineEdit("mu (ductility)", default="1.25")
        self.Sp = LabeledLineEdit("Sp ULS", default="0.925")
        self.Sp_sls = LabeledLineEdit("Sp SLS (Cl 4.4.4)", default="0.7")
        self.R_uls = LabeledLineEdit("R (ULS return period)", default="1.0")
        self.R_sls = LabeledLineEdit("R (SLS return period)", default="0.25")
        self.near_fault = LabeledLineEdit("N(T,D) near-fault", default="1.0")
        self.extra_mass = LabeledLineEdit("Extra seismic mass", default="0.0", unit="kN")
        self.T1_override = LabeledLineEdit("T1 override (0=auto)", default="0.0", unit="s")
        for row, w in enumerate([
            self.mu, self.Sp, self.Sp_sls, self.R_uls, self.R_sls,
            self.near_fault, self.extra_mass, self.T1_override,
        ]):
            grid.addWidget(w, row, 0)
        content_layout.addLayout(grid)

        calc_header = QLabel("CALCULATED VALUES")
        calc_header.setFont(FONT_HEADER)
        content_layout.addWidget(calc_header)

        self.results_label = QLabel("(enable earthquake loading to see results)")
        self.results_label.setFont(FONT_MONO)
        self.results_label.setStyleSheet(f"color: {COLORS['fg_dim']};")
        self.results_label.setWordWrap(True)
        content_layout.addWidget(self.results_label)

        layout.addWidget(self._content)
        layout.addStretch(1)

        self._content.setVisible(False)

        # Wire input-changed signals after construction
        for w in (self.Z, self.soil, self.mu, self.Sp, self.Sp_sls,
                  self.R_uls, self.R_sls, self.near_fault,
                  self.extra_mass, self.T1_override):
            w.value_changed.connect(lambda *_: self._on_any_value_change())
        self._on_location_change()
        self._on_ductility_change()

    # ---- Providers --------------------------------------------------------

    def set_geometry_provider(self, fn: Callable[[], object]) -> None:
        self._geom_provider = fn

    def set_crane_provider(self, fn: Callable[[], object]) -> None:
        self._crane_provider = fn

    def set_loads_provider(self, fn: Callable[[], dict]) -> None:
        self._loads_provider = fn

    # ---- Public API -------------------------------------------------------

    def get_inputs(self) -> EarthquakeInputs | None:
        if not self.enabled.isChecked():
            return None
        t1 = self.T1_override.get()
        return EarthquakeInputs(
            Z=self.Z.get(),
            soil_class=self.soil.get(),
            R_uls=self.R_uls.get(),
            R_sls=self.R_sls.get(),
            mu=self.mu.get(),
            Sp=self.Sp.get(),
            Sp_sls=self.Sp_sls.get(),
            near_fault=self.near_fault.get(),
            extra_seismic_mass=self.extra_mass.get(),
            T1_override=t1 if t1 > 0 else 0.0,
        )

    # ---- State persistence ------------------------------------------------

    def get_state(self) -> dict:
        """Return a flat dict of every user-input widget value."""
        return {
            "enabled": self.enabled.isChecked(),
            "location": self.location.get(),
            "Z": self.Z.text(),
            "soil": self.soil.get(),
            "ductility": self.ductility.get(),
            "mu": self.mu.text(),
            "Sp": self.Sp.text(),
            "Sp_sls": self.Sp_sls.text(),
            "R_uls": self.R_uls.text(),
            "R_sls": self.R_sls.text(),
            "near_fault": self.near_fault.text(),
            "extra_mass": self.extra_mass.text(),
            "T1_override": self.T1_override.text(),
        }

    def set_state(self, state: dict) -> None:
        """Apply a state dict. Unknown keys are silently ignored."""
        # Set location first so Z auto-fill doesn't overwrite a saved Z
        if "location" in state:
            self.location.set(state["location"])
        if "Z" in state:
            self.Z.set(str(state["Z"]))
        if "soil" in state:
            self.soil.set(state["soil"])
        # Set ductility preset before mu/Sp so preset doesn't overwrite saved values
        if "ductility" in state:
            self.ductility.set(state["ductility"])
        if "mu" in state:
            self.mu.set(str(state["mu"]))
        if "Sp" in state:
            self.Sp.set(str(state["Sp"]))
        if "Sp_sls" in state:
            self.Sp_sls.set(str(state["Sp_sls"]))
        if "R_uls" in state:
            self.R_uls.set(str(state["R_uls"]))
        if "R_sls" in state:
            self.R_sls.set(str(state["R_sls"]))
        if "near_fault" in state:
            self.near_fault.set(str(state["near_fault"]))
        if "extra_mass" in state:
            self.extra_mass.set(str(state["extra_mass"]))
        if "T1_override" in state:
            self.T1_override.set(str(state["T1_override"]))
        # enabled last so _on_enable_toggled sees all values already set
        if "enabled" in state:
            self.enabled.setChecked(bool(state["enabled"]))

    # ---- Handlers ---------------------------------------------------------

    def _on_enable_toggled(self, checked: bool) -> None:
        self._content.setVisible(checked)
        self.refresh_results()
        self.inputs_changed.emit()

    def _on_location_change(self) -> None:
        loc = self.location.get()
        if loc in NZ_HAZARD_FACTORS:
            self.Z.set(NZ_HAZARD_FACTORS[loc])
        d_value = NZ_FAULT_DISTANCES.get(loc)
        if d_value:
            self.fault_dist_label.setText(
                f"D = {d_value} km  (shortest distance to a major fault) — "
                f"set N(T,D) below per Table 3.6"
            )
        else:
            self.fault_dist_label.setText(
                "No specified fault distance — N(T,D) = 1.0"
            )
        self._on_any_value_change()

    def _on_ductility_change(self) -> None:
        preset = self.ductility.get()
        if "Nominally" in preset:
            self.mu.set(1.25)
            self.Sp.set(0.925)
        elif "Limited" in preset:
            self.mu.set(2.0)
            self.Sp.set(0.7)
        elif preset.startswith("Ductile"):
            self.mu.set(4.0)
            self.Sp.set(0.7)
        elif "Elastic" in preset:
            self.mu.set(1.0)
            self.Sp.set(1.0)
        self._on_any_value_change()

    def _on_any_value_change(self) -> None:
        self.refresh_results()
        self.inputs_changed.emit()

    def refresh_results(self) -> None:
        if not self.enabled.isChecked():
            return
        if self._geom_provider is None or self._loads_provider is None:
            self.results_label.setText("(awaiting providers)")
            return
        try:
            geom = self._geom_provider()
            loads = self._loads_provider()
            eq = self.get_inputs()
            if eq is None:
                return
            result = calculate_earthquake_forces(
                geom,
                loads.get("dead_load_roof", 0.0),
                loads.get("dead_load_wall", 0.0),
                eq,
            )
            t1_val = self.T1_override.get()
            t1_label = f"T1 = {result['T1']:.3f} s"
            t1_label += " (user override)" if t1_val > 0 else " (auto)"
            text = (
                f"{t1_label}\n"
                f"Ch(T1) = {result['Ch']:.3f}\n"
                f"k_mu = {result['k_mu']:.3f}\n"
                f"Cd(T1) ULS = {result['Cd_uls']:.4f}\n"
                f"Cd(T1) SLS = {result['Cd_sls']:.4f}\n"
                f"Wt = {result['Wt']:.2f} kN\n"
                f"V_uls = {result['V_uls']:.2f} kN\n"
                f"V_sls = {result['V_sls']:.2f} kN\n"
                f"F_node ULS = {result['F_node']:.2f} kN (per knee)\n"
                f"F_node SLS = {result['F_node_sls']:.2f} kN (per knee)"
            )
            crane = self._crane_provider() if self._crane_provider else None
            if crane is not None:
                gc_total = crane.dead_left + crane.dead_right
                qc_total = crane.live_left + crane.live_right
                crane_wt = gc_total + 0.6 * qc_total
                if crane_wt > 0:
                    fc_uls = result['Cd_uls'] * crane_wt / 2.0
                    fc_sls = result['Cd_sls'] * crane_wt / 2.0
                    text += (
                        f"\n--- Crane seismic (at bracket nodes) ---\n"
                        f"Wt_crane = Gc + 0.6Qc = {gc_total:.1f} + "
                        f"0.6x{qc_total:.1f} = {crane_wt:.2f} kN\n"
                        f"F_crane ULS = {fc_uls:.2f} kN (per bracket)\n"
                        f"F_crane SLS = {fc_sls:.2f} kN (per bracket)"
                    )
            self.results_label.setText(text)
        except Exception as e:  # noqa: BLE001
            self.results_label.setText(f"Error: {e}")
