# Qt M5 — Earthquake Tab + Crane Tab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the Earthquake tab and Crane tab from Tk (`portal_frame/gui/tabs/`) to Qt (`portal_frame/gui_qt/tabs/`) with full functional parity, and thread their inputs through `build_request()` so PyNite analysis picks up earthquake + crane load cases.

**Architecture:**
- Each tab is a `QWidget` subclass under `portal_frame/gui_qt/tabs/` exposing a single `get_inputs()` method returning either `None` (disabled) or a backend dataclass (`EarthquakeInputs` / `CraneInputs`).
- An `inputs_changed` Qt signal on each tab triggers analysis invalidation in `app.py`.
- `build_request()` in `portal_frame/gui_qt/analysis_runner.py` grows two optional kwargs (`earthquake`, `crane`) that pass straight through to `LoadInput`.
- EQ tab's live-results panel calls `calculate_earthquake_forces()` from `portal_frame/standards/earthquake_nzs1170_5.py` (pure function — no GUI imports added) and re-renders on every input change; it also pulls Gc/Qc from `crane_tab.get_inputs()` to show crane seismic when crane is enabled.

**Tech Stack:** PySide6 (QWidget, QCheckBox, QGroupBox, QGridLayout, QVBoxLayout, QPushButton, Signal), pytest-qt (`qtbot`).

---

## File Structure

**Create:**
- `portal_frame/gui_qt/tabs/earthquake_tab.py` — `EarthquakeTab(QWidget)` with form fields, enable checkbox, live results panel.
- `portal_frame/gui_qt/tabs/crane_tab.py` — `CraneTab(QWidget)` with enable checkbox, Gc/Qc inputs, dynamic ULS/SLS Hc rows.
- `tests/test_gui_qt_earthquake_tab.py` — pytest-qt tests for EQ tab.
- `tests/test_gui_qt_crane_tab.py` — pytest-qt tests for Crane tab.

**Modify:**
- `portal_frame/gui_qt/analysis_runner.py` — add `earthquake` and `crane` kwargs to `build_request()`, wire into `LoadInput`.
- `portal_frame/gui_qt/app.py` — replace EQ/Crane placeholder `QWidget`s with the new tabs; pass `earthquake=` and `crane=` into `build_request()` in `_on_render` and `_on_analyse`; trigger analysis re-run when either tab emits `inputs_changed`.
- `tests/test_gui_qt_analysis_runner.py` — assert `build_request()` accepts `earthquake=` / `crane=` and threads them onto `req.load_input`.

---

## Task 1: EarthquakeTab — skeleton, form fields, enable toggle

**Files:**
- Create: `portal_frame/gui_qt/tabs/earthquake_tab.py`
- Test: `tests/test_gui_qt_earthquake_tab.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_gui_qt_earthquake_tab.py
"""Tests for EarthquakeTab (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.earthquake_tab import EarthquakeTab
from portal_frame.models.loads import EarthquakeInputs


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_disabled_returns_none(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    assert t.get_inputs() is None
    assert t.enabled.isChecked() is False


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_enabled_returns_inputs(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    eq = t.get_inputs()
    assert isinstance(eq, EarthquakeInputs)
    # Wellington is the default location -> Z=0.40
    assert eq.Z == pytest.approx(0.40)
    assert eq.soil_class == "C"
    assert eq.mu == pytest.approx(1.25)
    assert eq.Sp == pytest.approx(0.925)
    assert eq.R_uls == pytest.approx(1.0)
    assert eq.R_sls == pytest.approx(0.25)


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_location_change_updates_Z(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.location.set("Auckland")
    assert t.Z.get() == pytest.approx(0.13)


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_ductility_preset_updates_mu_Sp(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.ductility.set("Limited ductile (mu=2.0, Sp=0.7)")
    assert t.mu.get() == pytest.approx(2.0)
    assert t.Sp.get() == pytest.approx(0.7)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_gui_qt_earthquake_tab.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'portal_frame.gui_qt.tabs.earthquake_tab'`

- [ ] **Step 3: Write minimal implementation**

```python
# portal_frame/gui_qt/tabs/earthquake_tab.py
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

        # Wire input-changed signals after construction (so handlers see final fields).
        for w in (self.Z, self.soil, self.mu, self.Sp, self.Sp_sls,
                  self.R_uls, self.R_sls, self.near_fault,
                  self.extra_mass, self.T1_override):
            w.value_changed.connect(lambda *_: self._on_any_value_change())
        self._on_location_change()

    # ---- Providers (set by app.py for live-results crane/geom hookup) -----

    def set_geometry_provider(self, fn: Callable[[], object]) -> None:
        self._geom_provider = fn

    def set_crane_provider(self, fn: Callable[[], object]) -> None:
        self._crane_provider = fn

    def set_loads_provider(self, fn: Callable[[], dict]) -> None:
        self._loads_provider = fn

    # ---- Public API --------------------------------------------------------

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

    # ---- Handlers ----------------------------------------------------------

    def _on_enable_toggled(self, checked: bool) -> None:
        self._content.setVisible(checked)
        self._refresh_results()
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
            self.mu.set(1.25); self.Sp.set(0.925)
        elif "Limited" in preset:
            self.mu.set(2.0); self.Sp.set(0.7)
        elif preset.startswith("Ductile"):
            self.mu.set(4.0); self.Sp.set(0.7)
        elif "Elastic" in preset:
            self.mu.set(1.0); self.Sp.set(1.0)
        self._on_any_value_change()

    def _on_any_value_change(self) -> None:
        self._refresh_results()
        self.inputs_changed.emit()

    def _refresh_results(self) -> None:
        # Stub — filled in Task 2 once standards function is wired in.
        if not self.enabled.isChecked():
            return
        self.results_label.setText("(awaiting geometry provider)")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_gui_qt_earthquake_tab.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/tabs/earthquake_tab.py tests/test_gui_qt_earthquake_tab.py
git commit -m "feat(qt-m5): EarthquakeTab skeleton — form fields + enable toggle + signals"
```

---

## Task 2: EarthquakeTab — live results panel

**Files:**
- Modify: `portal_frame/gui_qt/tabs/earthquake_tab.py` (replace `_refresh_results` stub)
- Test: `tests/test_gui_qt_earthquake_tab.py` (append test)

- [ ] **Step 1: Write the failing test**

Append to `tests/test_gui_qt_earthquake_tab.py`:

```python
from portal_frame.models.geometry import PortalFrameGeometry


def _geom():
    return PortalFrameGeometry(
        span=20.0, eave_height=6.0,
        roof_pitch=10.0, roof_pitch_2=10.0,
        bay_spacing=6.0, roof_type="gable",
    )


def _loads():
    return {"dead_load_roof": 0.20, "dead_load_wall": 0.10}


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_results_show_calculated_values(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_geom)
    t.set_loads_provider(_loads)
    t.enabled.setChecked(True)
    text = t.results_label.text()
    assert "T1 =" in text
    assert "Cd(T1) ULS =" in text
    assert "V_uls =" in text
    assert "F_node ULS =" in text


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_results_include_crane_seismic_when_provider_returns_crane(qtbot):
    from portal_frame.models.crane import CraneInputs
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_geom)
    t.set_loads_provider(_loads)
    t.set_crane_provider(lambda: CraneInputs(
        dead_left=10.0, dead_right=10.0,
        live_left=5.0, live_right=5.0,
    ))
    t.enabled.setChecked(True)
    text = t.results_label.text()
    assert "Crane seismic" in text
    assert "F_crane ULS" in text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_gui_qt_earthquake_tab.py -v -k "results_show or crane_seismic"`
Expected: FAIL — `_refresh_results` only outputs the stub text.

- [ ] **Step 3: Write minimal implementation**

Replace the `_refresh_results` stub in `portal_frame/gui_qt/tabs/earthquake_tab.py` with the full live-results logic, and import the standards helper at the top of the file:

Add to imports:

```python
from portal_frame.standards.earthquake_nzs1170_5 import (
    NZ_FAULT_DISTANCES,
    NZ_HAZARD_FACTORS,
    calculate_earthquake_forces,
)
```

Replace `_refresh_results` with:

```python
    def _refresh_results(self) -> None:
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_gui_qt_earthquake_tab.py -v`
Expected: PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/tabs/earthquake_tab.py tests/test_gui_qt_earthquake_tab.py
git commit -m "feat(qt-m5): EQ tab live results — calculate_earthquake_forces + crane seismic"
```

---

## Task 3: CraneTab — skeleton + Gc/Qc inputs + dynamic Hc rows

**Files:**
- Create: `portal_frame/gui_qt/tabs/crane_tab.py`
- Test: `tests/test_gui_qt_crane_tab.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_gui_qt_crane_tab.py
"""Tests for CraneTab (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.crane_tab import CraneTab
from portal_frame.models.crane import CraneInputs


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_disabled_returns_none(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    assert t.get_inputs() is None
    assert t.enabled.isChecked() is False


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_enabled_returns_defaults(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    c = t.get_inputs()
    assert isinstance(c, CraneInputs)
    assert c.rail_height == pytest.approx(3.0)
    assert c.dead_left == pytest.approx(0.0)
    assert c.dead_right == pytest.approx(0.0)
    assert c.live_left == pytest.approx(0.0)
    assert c.live_right == pytest.approx(0.0)
    assert c.transverse_uls == []
    assert c.transverse_sls == []


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_add_uls_row_appends_combo(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    t.add_uls_row()
    rows = t._uls_rows
    assert len(rows) == 1
    name_edit, left_edit, right_edit = rows[0][1], rows[0][2], rows[0][3]
    assert name_edit.text() == "Hc1"
    left_edit.setText("12.5")
    right_edit.setText("-3.2")
    c = t.get_inputs()
    assert len(c.transverse_uls) == 1
    assert c.transverse_uls[0].name == "Hc1"
    assert c.transverse_uls[0].left == pytest.approx(12.5)
    assert c.transverse_uls[0].right == pytest.approx(-3.2)


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_remove_last_row(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    t.add_uls_row()
    t.add_uls_row()
    t.remove_last_uls_row()
    assert len(t._uls_rows) == 1


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_sls_rows_independent(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    t.add_sls_row()
    t._sls_rows[0][1].setText("Hcs1")
    t._sls_rows[0][2].setText("4.0")
    t._sls_rows[0][3].setText("4.0")
    c = t.get_inputs()
    assert len(c.transverse_sls) == 1
    assert c.transverse_sls[0].name == "Hcs1"
    assert c.transverse_sls[0].left == pytest.approx(4.0)


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_inputs_changed_signal_fires_on_toggle(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    sink = []
    t.inputs_changed.connect(lambda: sink.append(1))
    t.enabled.setChecked(True)
    assert sink
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_gui_qt_crane_tab.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

```python
# portal_frame/gui_qt/tabs/crane_tab.py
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
    """Gantry crane inputs."""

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

        uls_h = QLabel("TRANSVERSE ULS (Hc) -- pre-factored from manufacturer")
        uls_h.setFont(FONT_HEADER)
        c_layout.addWidget(uls_h)
        self._uls_container = QVBoxLayout()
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

        sls_h = QLabel("TRANSVERSE SLS (Hc) -- pre-factored from manufacturer")
        sls_h.setFont(FONT_HEADER)
        c_layout.addWidget(sls_h)
        self._sls_container = QVBoxLayout()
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

        for w in (self.rail_height, self.gc_left, self.gc_right,
                  self.qc_left, self.qc_right):
            w.value_changed.connect(lambda *_: self.inputs_changed.emit())

    # ---- Public API --------------------------------------------------------

    def get_inputs(self) -> CraneInputs | None:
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

    def _add_row(
        self,
        container: QVBoxLayout,
        rows_list: list,
        prefix: str,
    ) -> None:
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_gui_qt_crane_tab.py -v`
Expected: PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/tabs/crane_tab.py tests/test_gui_qt_crane_tab.py
git commit -m "feat(qt-m5): CraneTab — Gc/Qc + dynamic ULS/SLS Hc rows"
```

---

## Task 4: build_request() accepts earthquake + crane kwargs

**Files:**
- Modify: `portal_frame/gui_qt/analysis_runner.py:24-79`
- Test: `tests/test_gui_qt_analysis_runner.py` (append)

- [ ] **Step 1: Write the failing test**

Append to `tests/test_gui_qt_analysis_runner.py`:

```python
def test_build_request_threads_earthquake_into_load_input(default_sections):
    from portal_frame.models.loads import EarthquakeInputs
    eq = EarthquakeInputs(Z=0.40, soil_class="C", mu=1.25, Sp=0.925)
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=default_sections["col_name"],
        rafter_section_name=default_sections["raf_name"],
        sections=default_sections["sections"],
        earthquake=eq,
    )
    assert req.load_input.earthquake is eq


def test_build_request_threads_crane_into_load_input(default_sections):
    from portal_frame.models.crane import CraneInputs
    crane = CraneInputs(rail_height=4.0, dead_left=12.0, dead_right=12.0)
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=default_sections["col_name"],
        rafter_section_name=default_sections["raf_name"],
        sections=default_sections["sections"],
        crane=crane,
    )
    assert req.load_input.crane is crane


def test_build_request_defaults_earthquake_and_crane_to_none(default_sections):
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=default_sections["col_name"],
        rafter_section_name=default_sections["raf_name"],
        sections=default_sections["sections"],
    )
    assert req.load_input.earthquake is None
    assert req.load_input.crane is None
```

If `default_sections` is not already an existing fixture in `tests/test_gui_qt_analysis_runner.py`, replace it everywhere with the inline pattern used elsewhere in the same file (read the file first to confirm).

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_gui_qt_analysis_runner.py -v -k "earthquake or crane"`
Expected: FAIL — `build_request()` got an unexpected keyword argument 'earthquake'.

- [ ] **Step 3: Write minimal implementation**

In `portal_frame/gui_qt/analysis_runner.py`, change the `build_request` signature and body. Add two parameters and pass them into `LoadInput`:

```python
def build_request(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    bay_spacing: float,
    column_section_name: str,
    rafter_section_name: str,
    sections: dict[str, CFS_Section],
    roof_pitch_2: float | None = None,
    roof_type: str = "gable",
    supports: SupportCondition | None = None,
    load_input: LoadInput | None = None,
    dead_load_roof: float = 0.0,
    dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
    wind_cases: list | None = None,
    earthquake=None,
    crane=None,
) -> AnalysisRequest:
    col_sec = sections[column_section_name]
    raf_sec = sections[rafter_section_name]

    geometry = PortalFrameGeometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
    )
    topology = geometry.to_topology_with_sections(
        column_section_name, rafter_section_name
    )

    if load_input is None:
        load_input = LoadInput(
            dead_load_roof=dead_load_roof,
            dead_load_wall=dead_load_wall,
            live_load_roof=live_load_roof,
            wind_cases=list(wind_cases) if wind_cases else [],
            earthquake=earthquake,
            crane=crane,
        )

    return AnalysisRequest(
        topology=topology,
        column_section=col_sec,
        rafter_section=raf_sec,
        supports=supports or SupportCondition(),
        load_input=load_input,
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        bay_spacing=bay_spacing,
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_gui_qt_analysis_runner.py -v`
Expected: PASS (all prior tests + 3 new)

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/analysis_runner.py tests/test_gui_qt_analysis_runner.py
git commit -m "feat(qt-m5): build_request accepts earthquake + crane kwargs"
```

---

## Task 5: Wire EarthquakeTab + CraneTab into app.py

**Files:**
- Modify: `portal_frame/gui_qt/app.py`

- [ ] **Step 1: Update tab construction**

In `_build_central()`, replace the loop that adds empty placeholder tabs with explicit construction:

```python
        self.eq_tab = EarthquakeTab()
        self.crane_tab = CraneTab()
        self.tabs.addTab(self.eq_tab, TAB_NAMES[2])
        self.tabs.addTab(self.crane_tab, TAB_NAMES[3])
        self.tabs.addTab(QWidget(), TAB_NAMES[4])  # Combos placeholder remains
```

Remove the `for name in TAB_NAMES[2:]` loop.

Add at the top of the file:

```python
from portal_frame.gui_qt.tabs.earthquake_tab import EarthquakeTab
from portal_frame.gui_qt.tabs.crane_tab import CraneTab
```

- [ ] **Step 2: Wire providers + signals**

In `_wire_signals()`, after the existing connects, add:

```python
        self.eq_tab.set_geometry_provider(self._eq_geometry)
        self.eq_tab.set_crane_provider(self.crane_tab.get_inputs)
        self.eq_tab.set_loads_provider(self._eq_loads)
        self.eq_tab.inputs_changed.connect(self._on_analyse)
        self.crane_tab.inputs_changed.connect(self._on_analyse)
        # When crane changes, EQ results need re-rendering too.
        self.crane_tab.inputs_changed.connect(self.eq_tab._refresh_results)
```

Add two new helpers on `PortalFrameQtApp`:

```python
    def _eq_geometry(self):
        i = self.frame_tab.get_inputs()
        return PortalFrameGeometry(
            span=i["span"],
            eave_height=i["eave_height"],
            roof_pitch=i["roof_pitch"],
            roof_pitch_2=i["roof_pitch_2"],
            bay_spacing=i["bay_spacing"],
            roof_type=i.get("roof_type", "gable"),
        )

    def _eq_loads(self) -> dict:
        i = self.frame_tab.get_inputs()
        return {
            "dead_load_roof": i["dead_load_roof"],
            "dead_load_wall": i["dead_load_wall"],
        }
```

Add the import at the top:

```python
from portal_frame.models.geometry import PortalFrameGeometry
```

- [ ] **Step 3: Pass earthquake + crane into build_request**

In `_on_analyse()`, add the kwargs to the `build_request(...)` call:

```python
            req = build_request(
                # ... existing kwargs ...
                wind_cases=self.wind_tab.get_wind_cases(),
                earthquake=self.eq_tab.get_inputs(),
                crane=self.crane_tab.get_inputs(),
            )
```

Leave `_on_render()` untouched — render only needs topology, not load cases.

- [ ] **Step 4: Smoke-test the GUI**

Run: `python -m portal_frame.run_gui_qt`
Then in a separate shell, check the process is alive AND check stderr for tracebacks (per CLAUDE.md guidance: `tasklist | grep python` alone is not enough). Use:

```powershell
$proc = Start-Process python -ArgumentList "-m","portal_frame.run_gui_qt" -PassThru -RedirectStandardError qt_stderr.log
Start-Sleep -Seconds 4
if (-not $proc.HasExited) { Stop-Process $proc.Id }
Get-Content qt_stderr.log
```

Expected: stderr is empty (or contains only known harmless Qt warnings). No `Traceback` lines.

- [ ] **Step 5: Run the full test suite**

Run: `python -m pytest tests/ -v`
Expected: All 452 prior + 16 new (4 + 6 + 6) tests pass — total 468 passing.

- [ ] **Step 6: Commit**

```bash
git add portal_frame/gui_qt/app.py
git commit -m "feat(qt-m5): wire EarthquakeTab + CraneTab into app — analysis threading"
```

---

## Task 6: Visual gate + tag

- [ ] **Step 1: Launch the Qt app and verify both tabs**

Run: `python -m portal_frame.run_gui_qt`

Manually verify:

1. Earthquake tab opens. Toggle "Include earthquake loading" — the form appears and "(awaiting providers)" is replaced with a calculated results block (T1, Cd_uls, V_uls, F_node, etc.).
2. Change Location from Wellington → Auckland. The Z value drops to 0.13 and the results refresh.
3. Change Ductility preset to "Limited ductile". mu becomes 2.0, Sp becomes 0.7, results refresh.
4. Crane tab opens. Toggle "Enable Gantry Crane Loading" — form appears.
5. Add a ULS row, type `Hc1`, `12.5`, `-3.2`. Add a second row. Remove last. Add an SLS row.
6. Back on Earthquake tab — results now include a `--- Crane seismic ---` block with `F_crane ULS / F_crane SLS` lines.
7. Analyse button on Frame tab still runs (statusbar shows reactions); no Python tracebacks in console.

- [ ] **Step 2: Tag the milestone**

```bash
git tag qt-m5-complete
```

- [ ] **Step 3: Final commit message context (no commit needed if already done)**

Nothing to commit — Task 5 already created the integration commit. Tagging marks completion.

---

## Self-Review Notes

**Spec coverage:** Both Tk tabs covered field-for-field — location/Z/soil/ductility/mu/Sp/Sp_sls/R_uls/R_sls/near_fault/extra_mass/T1_override on EQ; rail_height/Gc/Qc + dynamic Hc rows on crane. Live results panel including crane seismic. Analysis wiring via `build_request()`.

**Placeholder scan:** No TBDs. Every step shows code or exact commands.

**Type consistency:** `EarthquakeInputs` / `CraneInputs` / `CraneTransverseCombo` field names match `portal_frame/models/loads.py` and `portal_frame/models/crane.py`. `get_inputs()` returns `None | EarthquakeInputs` and `None | CraneInputs` consistently.

**Out of scope (deferred):**
- Seismic mass self-weight estimation from sections (Tk's `estimate_member_self_weight`) — for M5 the user enters extra mass directly; auto-SW is a follow-up if visual gate flags it.
- Canvas-side visualisation of EQ forces / crane brackets — those are render-layer concerns; the analysis pipeline carries the cases through to PyNite regardless.
- Persistence (recent files / config save-load of EQ + crane state) — separate milestone.
