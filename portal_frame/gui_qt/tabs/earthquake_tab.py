"""Earthquake tab — NZS 1170.5:2004 equivalent static inputs."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QLabel,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import COLORS, FONT_MONO, FONT_SMALL
from portal_frame.gui_qt.widgets.fs import (
    FsCheck,
    FsField,
    FsSection,
    FsSegmented,
    FsSelect,
)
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

        # ── Site & soil ──────────────────────────────────────────────────────
        site = FsSection("Site & soil", right_text="NZS 1170.5")
        layout.addWidget(site)

        self.enabled = FsCheck("Include earthquake loading")
        self.enabled.toggled.connect(self._on_enable_toggled)
        site.addWidget(self.enabled)

        self._content = QWidget()
        content_layout = QVBoxLayout(self._content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(6)

        self.location = FsSelect(
            value="Wellington",
            options=sorted(NZ_HAZARD_FACTORS.keys()),
        )
        self.location.value_changed.connect(lambda *_: self._on_location_change())
        content_layout.addWidget(self.location)

        self.Z = FsField("Z (hazard factor)", value=0.40, step=0.01,
                         minimum=0.0, maximum=1.0)
        content_layout.addWidget(self.Z)

        self.fault_dist_label = QLabel("")
        self.fault_dist_label.setFont(FONT_SMALL)
        self.fault_dist_label.setStyleSheet(f"color: {COLORS['warning']};")
        content_layout.addWidget(self.fault_dist_label)

        self.soil = FsSegmented(
            value="C",
            options=["A", "B", "C", "D", "E"],
        )
        content_layout.addWidget(self.soil)
        site.addWidget(self._content)

        # ── Ductility & spectral ─────────────────────────────────────────────
        dp = FsSection("Ductility & spectral")
        layout.addWidget(dp)

        self.ductility = FsSelect(
            value=_DUCTILITY_PRESETS[0],
            options=_DUCTILITY_PRESETS,
        )
        self.ductility.value_changed.connect(lambda *_: self._on_ductility_change())
        dp.addWidget(self.ductility)

        self.mu         = FsField("mu (ductility)",        value=1.25, step=0.05,
                                  minimum=1.0, maximum=10.0)
        self.Sp         = FsField("Sp ULS",                value=0.925, step=0.01,
                                  minimum=0.0, maximum=1.0)
        self.Sp_sls     = FsField("Sp SLS (Cl 4.4.4)",    value=0.7, step=0.01,
                                  minimum=0.0, maximum=1.0)
        self.R_uls      = FsField("R (ULS return period)", value=1.0, step=0.05,
                                  minimum=0.0, maximum=2.0)
        self.R_sls      = FsField("R (SLS return period)", value=0.25, step=0.05,
                                  minimum=0.0, maximum=2.0)
        self.near_fault = FsField("N(T,D) near-fault",     value=1.0, step=0.05,
                                  minimum=1.0, maximum=3.0)
        self.extra_mass = FsField("Extra seismic mass",    value=0.0, unit="kN",
                                  step=1.0, minimum=0.0, maximum=1e6)
        self.T1_override = FsField("T1 override (0=auto)", value=0.0, unit="s",
                                   step=0.05, minimum=0.0, maximum=10.0)
        for w in (self.mu, self.Sp, self.Sp_sls, self.R_uls, self.R_sls,
                  self.near_fault, self.extra_mass, self.T1_override):
            dp.addWidget(w)

        # ── Computed (live) ──────────────────────────────────────────────────
        computed = FsSection("Computed", right_text="live")
        layout.addWidget(computed)

        self.results_label = QLabel("(enable earthquake loading to see results)")
        self.results_label.setFont(FONT_MONO)
        self.results_label.setStyleSheet(f"color: {COLORS['fg_dim']};")
        self.results_label.setWordWrap(True)
        computed.addWidget(self.results_label)

        layout.addStretch(1)

        self._content.setVisible(False)

        # Wire input-changed signals after construction
        for w in (self.Z, self.mu, self.Sp, self.Sp_sls,
                  self.R_uls, self.R_sls, self.near_fault,
                  self.extra_mass, self.T1_override):
            w.value_changed.connect(lambda *_: self._on_any_value_change())
        self.soil.value_changed.connect(lambda *_: self._on_any_value_change())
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
        if not self.enabled.is_checked():
            return None
        t1 = self.T1_override.value()
        return EarthquakeInputs(
            Z=self.Z.value(),
            soil_class=self.soil.value(),
            R_uls=self.R_uls.value(),
            R_sls=self.R_sls.value(),
            mu=self.mu.value(),
            Sp=self.Sp.value(),
            Sp_sls=self.Sp_sls.value(),
            near_fault=self.near_fault.value(),
            extra_seismic_mass=self.extra_mass.value(),
            T1_override=t1 if t1 > 0 else 0.0,
        )

    # ---- State persistence ------------------------------------------------

    def get_state(self) -> dict:
        """Return a flat dict of every user-input widget value."""
        return {
            "enabled":    self.enabled.is_checked(),
            "location":   self.location.value(),
            "Z":          self.Z.text(),
            "soil":       self.soil.value(),
            "ductility":  self.ductility.value(),
            "mu":         self.mu.text(),
            "Sp":         self.Sp.text(),
            "Sp_sls":     self.Sp_sls.text(),
            "R_uls":      self.R_uls.text(),
            "R_sls":      self.R_sls.text(),
            "near_fault": self.near_fault.text(),
            "extra_mass": self.extra_mass.text(),
            "T1_override": self.T1_override.text(),
        }

    def set_state(self, state: dict) -> None:
        """Apply a state dict. Unknown keys are silently ignored."""
        if "location" in state:
            self.location.set_value(state["location"])
        if "Z" in state:
            self.Z.set(str(state["Z"]))
        if "soil" in state:
            self.soil.set_value(state["soil"])
        if "ductility" in state:
            self.ductility.set_value(state["ductility"])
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
        if "enabled" in state:
            self.enabled.set_checked(bool(state["enabled"]))

    # ---- Handlers ---------------------------------------------------------

    def _on_enable_toggled(self, checked: bool) -> None:
        self._content.setVisible(checked)
        self.refresh_results()
        self.inputs_changed.emit()

    def _on_location_change(self) -> None:
        loc = self.location.value()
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
        preset = self.ductility.value()
        if "Nominally" in preset:
            self.mu.set_value(1.25)
            self.Sp.set_value(0.925)
        elif "Limited" in preset:
            self.mu.set_value(2.0)
            self.Sp.set_value(0.7)
        elif preset.startswith("Ductile"):
            self.mu.set_value(4.0)
            self.Sp.set_value(0.7)
        elif "Elastic" in preset:
            self.mu.set_value(1.0)
            self.Sp.set_value(1.0)
        self._on_any_value_change()

    def _on_any_value_change(self) -> None:
        self.refresh_results()
        self.inputs_changed.emit()

    def refresh_results(self) -> None:
        if not self.enabled.is_checked():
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
            t1_val = self.T1_override.value()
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
