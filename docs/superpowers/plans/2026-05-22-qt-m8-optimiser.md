# Qt M8 — Member Optimiser Dialog Port — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the Tk Member Optimiser dialog to Qt, closing the last feature-parity gap between the Tk and Qt UIs.

**Architecture:** Three units — a pure `build_optimiser_inputs` helper in `gui_qt/analysis_runner.py`, an `OptimiserWorker` `QObject` that runs `find_lightest_layout` on a `QThread`, and an `OptimiserDialog` `QDialog` that owns the UI. The Frame tab gets a "Member Optimization" button + `optimise_requested` signal; `app.py` orchestrates dialog opening and result application.

**Tech Stack:** Python, PySide6, PyVista (existing); the backend optimiser (`standards/stiffener_optimiser.py`) is unchanged.

**Spec:** `docs/superpowers/specs/2026-05-22-qt-m8-optimiser-design.md`

---

## File map

| Path | Action | Responsibility |
|------|--------|----------------|
| `portal_frame/gui_qt/analysis_runner.py` | modify | Extract `_compose_geometry`; add `build_optimiser_inputs`. |
| `portal_frame/gui_qt/dialogs/optimiser_helpers.py` | new | Pure functions: `_related_to_base`, `_format_layout`. No Qt imports. |
| `portal_frame/gui_qt/dialogs/optimiser_worker.py` | new | `OptimiserWorker(QObject)` — runs `find_lightest_layout`, emits signals. |
| `portal_frame/gui_qt/dialogs/optimiser_dialog.py` | new | `OptimiserDialog(QDialog)` — UI + Run/Accept/Cancel flow. |
| `portal_frame/gui_qt/tabs/frame_tab.py` | modify | "Member Optimization" button + `optimise_requested` signal. |
| `portal_frame/gui_qt/app.py` | modify | `_open_optimiser`, `_apply_optimiser_result`, signal wiring. |
| `tests/test_qt_optimiser_inputs.py` | new | Unit tests for `build_optimiser_inputs`. |
| `tests/test_qt_optimiser_helpers.py` | new | Unit tests for the two pure helpers. |
| `docs/PRD.md` | modify | §1.5 — mark M8 complete. |
| `docs/ARCHITECTURE.md` | modify | §13 — record optimiser dialog files. |
| `CLAUDE.md` | modify | Source-of-Truth note — M8 complete. |

---

## Task 1: Extract `_compose_geometry` (behaviour-preserving refactor)

**Files:**
- Modify: `portal_frame/gui_qt/analysis_runner.py`
- Test (existing): `tests/test_gui_qt_analysis_runner.py`

The existing geometry-construction block inside `build_request` is moved into a
module-level helper so `build_optimiser_inputs` (Task 2) can call it without
duplicating logic. No behaviour change — verified by existing tests.

- [ ] **Step 1: Read the current `build_request`**

Run: `python -c "from portal_frame.gui_qt.analysis_runner import build_request; help(build_request)"`
Expected: prints the existing docstring and signature with `dead_load_roof: float = 0.0` etc.

- [ ] **Step 2: Refactor — add `_compose_geometry`, call it from `build_request`**

Replace the geometry block in `portal_frame/gui_qt/analysis_runner.py` (currently lines ~56–70). The new helper sits above `build_request`:

```python
def _compose_geometry(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    roof_pitch_2: float | None,
    bay_spacing: float,
    roof_type: str,
    crane: CraneInputs | None,
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
    canopy_left: CanopyConfig | None,
    canopy_right: CanopyConfig | None,
) -> PortalFrameGeometry:
    """Compose the PortalFrameGeometry shared by build_request and build_optimiser_inputs."""
    geometry = PortalFrameGeometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane_rail_height=crane.rail_height if crane is not None else None,
    )
    geometry.column_stiffeners = column_layout
    geometry.rafter_stiffeners = rafter_layout
    if canopy_left is not None:
        geometry.canopy_left = canopy_left
    if canopy_right is not None:
        geometry.canopy_right = canopy_right
    return geometry
```

Then replace the geometry block inside `build_request` with:

```python
    geometry = _compose_geometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
```

- [ ] **Step 3: Run the existing analysis-runner tests**

Run: `python -m pytest tests/test_gui_qt_analysis_runner.py -v`
Expected: all tests pass (8 tests; same set that passed before the refactor).

- [ ] **Step 4: Run the full test suite as a regression guard**

Run: `python -m pytest tests/ -q`
Expected: same pass count as before the change (no new failures).

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/analysis_runner.py
git commit -m "refactor(qt): extract _compose_geometry from build_request"
```

---

## Task 2: Add `build_optimiser_inputs` (TDD)

**Files:**
- Modify: `portal_frame/gui_qt/analysis_runner.py`
- Test (new): `tests/test_qt_optimiser_inputs.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_qt_optimiser_inputs.py`:

```python
"""Tests for build_optimiser_inputs — composes OptimiserInputs from primitives.
No PySide6 imports — runs headless.
"""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.analysis_runner import build_optimiser_inputs
from portal_frame.io.section_library import load_all_sections
from portal_frame.standards.stiffener_optimiser import OptimiserInputs


@pytest.fixture(scope="module")
def sections():
    return load_all_sections()


def test_build_optimiser_inputs_returns_populated_dataclass(sections):
    col = next(iter(sections))
    raf = next(iter(sections))
    oi = build_optimiser_inputs(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf, sections=sections,
        dead_load_roof=0.30, dead_load_wall=0.10, live_load_roof=0.25,
    )
    assert isinstance(oi, OptimiserInputs)
    assert oi.column_section_name == col
    assert oi.rafter_section_name == raf
    assert oi.section_library is sections
    assert oi.geometry.span == 20.0
    assert oi.geometry.eave_height == 6.0
    assert oi.loads.dead_load_roof == 0.30
    assert oi.loads.dead_load_wall == 0.10
    assert oi.loads.live_load_roof == 0.25


def test_build_optimiser_inputs_effective_lengths_match_app_fallback(sections):
    col = next(iter(sections))
    raf = next(iter(sections))
    oi = build_optimiser_inputs(
        span=20.0, eave_height=7.5, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf, sections=sections,
    )
    # Mirror the existing app.py design-check fallback.
    assert oi.L_col == 7.5
    assert oi.L_raf == 1.5


def test_build_optimiser_inputs_threads_sls_ratios(sections):
    col = next(iter(sections))
    raf = next(iter(sections))
    oi = build_optimiser_inputs(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf, sections=sections,
        sls_apex_ratio_wind=200, sls_apex_ratio_eq=400,
        sls_drift_ratio_wind=180, sls_drift_ratio_eq=360,
    )
    assert oi.sls_apex_ratio_wind == 200
    assert oi.sls_apex_ratio_eq == 400
    assert oi.sls_drift_ratio_wind == 180
    assert oi.sls_drift_ratio_eq == 360


def test_build_optimiser_inputs_threads_supports(sections):
    from portal_frame.models.supports import SupportCondition
    col = next(iter(sections))
    raf = next(iter(sections))
    sup = SupportCondition(left_base="fixed", right_base="fixed")
    oi = build_optimiser_inputs(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf, sections=sections,
        supports=sup,
    )
    assert oi.supports is sup


def test_build_optimiser_inputs_invalid_section_raises(sections):
    raf = next(iter(sections))
    with pytest.raises(KeyError):
        build_optimiser_inputs(
            span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
            column_section_name="NOT_A_SECTION",
            rafter_section_name=raf, sections=sections,
        )
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_qt_optimiser_inputs.py -v`
Expected: ImportError — `cannot import name 'build_optimiser_inputs'`.

- [ ] **Step 3: Implement `build_optimiser_inputs`**

Add to `portal_frame/gui_qt/analysis_runner.py` (after `build_request`). Also add the import for `OptimiserInputs` at the top of the file:

```python
from portal_frame.standards.stiffener_optimiser import OptimiserInputs
```

Then append:

```python
def build_optimiser_inputs(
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
    dead_load_roof: float = 0.0,
    dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
    wind_cases: list | None = None,
    earthquake: EarthquakeInputs | None = None,
    crane: CraneInputs | None = None,
    column_layout: StiffenerLayout | None = None,
    rafter_layout: StiffenerLayout | None = None,
    canopy_left: CanopyConfig | None = None,
    canopy_right: CanopyConfig | None = None,
    sls_apex_ratio_wind: int = 180,
    sls_apex_ratio_eq: int = 360,
    sls_drift_ratio_wind: int = 150,
    sls_drift_ratio_eq: int = 300,
) -> OptimiserInputs:
    """Compose OptimiserInputs from explicit primitive inputs.

    Reuses build_request for load_input/supports composition and
    _compose_geometry for the geometry, so the optimiser sees exactly the
    same model as the main analysis path.

    Raises KeyError if either section name is missing from `sections`.
    L_col / L_raf mirror the app.py design-check fallback
    (eave_height / 1.5) because the Qt UI does not expose effective lengths.
    """
    req = build_request(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        bay_spacing=bay_spacing,
        column_section_name=column_section_name,
        rafter_section_name=rafter_section_name,
        sections=sections,
        roof_pitch_2=roof_pitch_2,
        roof_type=roof_type,
        supports=supports,
        dead_load_roof=dead_load_roof,
        dead_load_wall=dead_load_wall,
        live_load_roof=live_load_roof,
        wind_cases=wind_cases,
        earthquake=earthquake,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
    geometry = _compose_geometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
    return OptimiserInputs(
        geometry=geometry,
        loads=req.load_input,
        supports=req.supports,
        column_section_name=column_section_name,
        rafter_section_name=rafter_section_name,
        section_library=sections,
        L_col=eave_height,
        L_raf=1.5,
        sls_apex_ratio_wind=sls_apex_ratio_wind,
        sls_apex_ratio_eq=sls_apex_ratio_eq,
        sls_drift_ratio_wind=sls_drift_ratio_wind,
        sls_drift_ratio_eq=sls_drift_ratio_eq,
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_qt_optimiser_inputs.py -v`
Expected: 5 passed.

- [ ] **Step 5: Run the full suite**

Run: `python -m pytest tests/ -q`
Expected: prior pass count + 5 new tests, all passing.

- [ ] **Step 6: Commit**

```bash
git add portal_frame/gui_qt/analysis_runner.py tests/test_qt_optimiser_inputs.py
git commit -m "feat(qt-m8): build_optimiser_inputs helper for the optimiser dialog"
```

---

## Task 3: Pure dialog helpers (`_related_to_base`, `_format_layout`)

**Files:**
- Create: `portal_frame/gui_qt/dialogs/optimiser_helpers.py`
- Test (new): `tests/test_qt_optimiser_helpers.py`

These are pure functions kept in their own module so tests do not require Qt
to be initialised. Both are ports of the Tk equivalents.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_qt_optimiser_helpers.py`:

```python
"""Tests for the pure optimiser-dialog helpers (no Qt imports)."""
from __future__ import annotations

from portal_frame.gui_qt.dialogs.optimiser_helpers import (
    _format_layout,
    _related_to_base,
)
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def test_related_to_base_matches_same_stem():
    names = ["63020N", "63020S1", "63020S2", "50020", "270115"]
    out = _related_to_base("63020N", names)
    assert out == {"63020N", "63020S1", "63020S2"}


def test_related_to_base_stem_followed_by_digit_excluded():
    # "50020" should not match "500200" because the stem (50020) is followed
    # by another digit — that means the stem isn't a real stem boundary.
    names = ["50020", "500200"]
    out = _related_to_base("50020", names)
    assert out == {"50020"}


def test_related_to_base_empty_base_returns_empty():
    assert _related_to_base("", ["63020N"]) == set()


def test_related_to_base_base_with_no_digits_falls_back_to_self():
    # Non-numeric base — return just the base if it is in the list.
    assert _related_to_base("ABC", ["ABC", "DEF"]) == {"ABC"}
    assert _related_to_base("ABC", ["DEF"]) == set()


def test_format_layout_none_renders_no_stiffener():
    assert _format_layout(None, "Column") == "Column: (no stiffener)"


def test_format_layout_single_segment_renders_uniform():
    layout = StiffenerLayout(
        base_section="63020N",
        segments=[StiffenerSegment(length_m=6.0, section_name="63020N")],
    )
    text = _format_layout(layout, "Column")
    assert text == "Column: 63020N (uniform 6.00 m)"


def test_format_layout_multi_segment_renders_ranges_joined():
    layout = StiffenerLayout(
        base_section="63020N",
        segments=[
            StiffenerSegment(length_m=2.5, section_name="63020S2"),
            StiffenerSegment(length_m=3.5, section_name="63020N"),
        ],
    )
    text = _format_layout(layout, "Column")
    assert text == "Column: 63020S2 [0.00-2.50 m] + 63020N [2.50-6.00 m]"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_qt_optimiser_helpers.py -v`
Expected: ImportError — module does not exist yet.

- [ ] **Step 3: Implement the helpers**

Create `portal_frame/gui_qt/dialogs/optimiser_helpers.py`:

```python
"""Pure helpers for the optimiser dialog. No Qt imports.

Ported verbatim from gui/dialogs/optimiser_dialog.py so the dialog stays
purely UI and these stay unit-testable without QApplication.
"""
from __future__ import annotations

import re

from portal_frame.models.stiffeners import StiffenerLayout


def _format_layout(layout: StiffenerLayout | None, label: str) -> str:
    """One-line summary of a StiffenerLayout for the dialog preview."""
    if layout is None:
        return f"{label}: (no stiffener)"
    if len(layout.segments) == 1:
        seg = layout.segments[0]
        return f"{label}: {seg.section_name} (uniform {seg.length_m:.2f} m)"
    parts = []
    x = 0.0
    for seg in layout.segments:
        parts.append(f"{seg.section_name} [{x:.2f}-{x + seg.length_m:.2f} m]")
        x += seg.length_m
    return f"{label}: " + " + ".join(parts)


def _related_to_base(base_name: str, all_names: list[str]) -> set[str]:
    """Sections sharing the leading numeric stem with `base_name`.

    e.g. base "63020N" -> matches "63020N", "63020S1", "63020S2".
    Requires the stem to be followed by a non-digit (or end of name) so
    "50020" does not match "500200".
    """
    if not base_name:
        return set()
    m = re.match(r"\d+", base_name)
    if not m:
        return {base_name} if base_name in all_names else set()
    stem = m.group(0)
    out: set[str] = set()
    for n in all_names:
        if n.startswith(stem) and (
                len(n) == len(stem) or not n[len(stem)].isdigit()):
            out.add(n)
    return out
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_qt_optimiser_helpers.py -v`
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/dialogs/optimiser_helpers.py tests/test_qt_optimiser_helpers.py
git commit -m "feat(qt-m8): pure optimiser-dialog helpers (_related_to_base, _format_layout)"
```

---

## Task 4: `OptimiserWorker`

**Files:**
- Create: `portal_frame/gui_qt/dialogs/optimiser_worker.py`

Threaded worker; no UI. Smoke-tested by importing and instantiating — a real
functional test runs as part of the GUI smoke test in Task 7.

- [ ] **Step 1: Create the worker module**

Create `portal_frame/gui_qt/dialogs/optimiser_worker.py`:

```python
"""OptimiserWorker — runs find_lightest_layout on a QThread.

Construct with all search parameters, move the worker to a QThread, connect
`run` to `thread.started`. Emits `progress(done, total)`, `finished(result)`,
and `error(message)`. Cancel by calling `cancel()` — the in-flight chunk
completes, no further chunks are submitted.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from portal_frame.standards.stiffener_optimiser import (
    OptimiserInputs,
    OptimiserResult,
)


class OptimiserWorker(QObject):
    progress = Signal(int, int)         # done, total
    finished = Signal(object)           # OptimiserResult | None
    error = Signal(str)

    def __init__(
        self,
        inputs: OptimiserInputs,
        *,
        column_family: list[str],
        rafter_family: list[str],
        column_max_segments: int,
        rafter_max_segments: int,
        snap_m: float,
        workers: int,
        mode: str,
        optimise_column: bool,
        optimise_rafter: bool,
        held_column_layout=None,
        held_rafter_layout=None,
    ) -> None:
        super().__init__()
        self._inputs = inputs
        self._kwargs = dict(
            column_family=column_family,
            rafter_family=rafter_family,
            column_max_segments=column_max_segments,
            rafter_max_segments=rafter_max_segments,
            snap_m=snap_m,
            workers=workers,
            mode=mode,
            optimise_column=optimise_column,
            optimise_rafter=optimise_rafter,
            held_column_layout=held_column_layout,
            held_rafter_layout=held_rafter_layout,
        )
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        # Imported lazily so the dialog module stays cheap to import.
        from portal_frame.standards.stiffener_optimiser import find_lightest_layout

        def _progress_cb(done: int, total: int) -> bool:
            self.progress.emit(done, total)
            return not self._cancel

        try:
            result: OptimiserResult | None = find_lightest_layout(
                self._inputs, progress=_progress_cb, **self._kwargs)
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))
            return
        self.finished.emit(result)
```

- [ ] **Step 2: Verify the module imports cleanly**

Run: `python -c "from portal_frame.gui_qt.dialogs.optimiser_worker import OptimiserWorker; print(OptimiserWorker.__name__)"`
Expected: prints `OptimiserWorker` and exits 0.

- [ ] **Step 3: Commit**

```bash
git add portal_frame/gui_qt/dialogs/optimiser_worker.py
git commit -m "feat(qt-m8): OptimiserWorker QObject for off-thread optimiser runs"
```

---

## Task 5: `OptimiserDialog`

**Files:**
- Create: `portal_frame/gui_qt/dialogs/optimiser_dialog.py`

The full dialog — UI + Run/Accept/Cancel flow + thread lifecycle.

- [ ] **Step 1: Create the dialog module**

Create `portal_frame/gui_qt/dialogs/optimiser_dialog.py`:

```python
"""OptimiserDialog — modal Qt dialog for the Member Optimization workflow.

Run with QDialog.exec(). On Accept, the dialog sets:
    self.optimiser_result : OptimiserResult
    self.apply_column     : bool   (captured at Run time)
    self.apply_rafter     : bool   (captured at Run time)
On Cancel, optimiser_result stays None.
"""
from __future__ import annotations

import os
import time

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.dialogs.optimiser_helpers import (
    _format_layout,
    _related_to_base,
)
from portal_frame.gui_qt.dialogs.optimiser_worker import OptimiserWorker
from portal_frame.models.stiffeners import StiffenerLayout
from portal_frame.standards.stiffener_optimiser import OptimiserInputs


_MODE_LABELS = {
    "Optimal (provably optimal)": "optimal",
    "Fast (>=99% accuracy)": "fast",
    "Quickest (~90-95% accuracy)": "quickest",
}


class OptimiserDialog(QDialog):
    def __init__(
        self,
        parent,
        *,
        inputs: OptimiserInputs,
        available_sections: list[str],
        column_base_name: str = "",
        rafter_base_name: str = "",
        held_column_layout: StiffenerLayout | None = None,
        held_rafter_layout: StiffenerLayout | None = None,
        allow_splits: bool = True,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Member Optimization")
        self.setModal(True)
        self.resize(540, 620)

        self._inputs = inputs
        self._available_sections = list(available_sections)
        self._column_base_name = column_base_name
        self._rafter_base_name = rafter_base_name
        self._held_column_layout = held_column_layout
        self._held_rafter_layout = held_rafter_layout
        self._allow_splits = allow_splits

        # Result contract — populated only when the user accepts.
        self.optimiser_result: object | None = None
        self.apply_column: bool = False
        self.apply_rafter: bool = False

        # Run-time state.
        self._thread: QThread | None = None
        self._worker: OptimiserWorker | None = None
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(100)
        self._elapsed_timer.timeout.connect(self._tick_elapsed)
        self._start_time: float | None = None
        self._apply_column_at_run = False
        self._apply_rafter_at_run = False

        self._build_ui()

    # ── UI ──────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        outer.addWidget(self._build_members_group())
        outer.addWidget(self._build_family_group())
        outer.addWidget(self._build_solver_group())

        self._progress = QProgressBar()
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        outer.addWidget(self._progress)

        status_row = QHBoxLayout()
        self._status = QLabel("Idle")
        self._elapsed = QLabel("")
        status_row.addWidget(self._status, stretch=1)
        status_row.addWidget(self._elapsed, stretch=0)
        outer.addLayout(status_row)

        self._preview = QLabel("")
        self._preview.setWordWrap(True)
        outer.addWidget(self._preview)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self._cancel_btn)
        self._action_btn = QPushButton("Run")
        self._action_btn.clicked.connect(self._on_run)
        btn_row.addWidget(self._action_btn)
        outer.addLayout(btn_row)

    def _build_members_group(self) -> QGroupBox:
        gb = QGroupBox("Members to optimise")
        h = QHBoxLayout(gb)
        self._opt_column = QCheckBox("Column")
        self._opt_column.setChecked(True)
        self._opt_rafter = QCheckBox("Rafter")
        self._opt_rafter.setChecked(True)
        h.addWidget(self._opt_column)
        h.addWidget(self._opt_rafter)
        h.addStretch(1)
        return gb

    def _build_family_group(self) -> QGroupBox:
        gb = QGroupBox("Section family")
        v = QVBoxLayout(gb)
        defaults = (
            _related_to_base(self._column_base_name, self._available_sections)
            | _related_to_base(self._rafter_base_name, self._available_sections)
        )
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(160)
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setVerticalSpacing(2)
        self._section_checks: dict[str, QCheckBox] = {}
        for i, name in enumerate(self._available_sections):
            cb = QCheckBox(name)
            cb.setChecked(name in defaults)
            self._section_checks[name] = cb
            grid.addWidget(cb, i // 3, i % 3)
        scroll.setWidget(inner)
        v.addWidget(scroll)
        return gb

    def _build_solver_group(self) -> QGroupBox:
        gb = QGroupBox("Solver settings")
        g = QGridLayout(gb)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(6)

        default_seg = 2 if self._allow_splits else 1
        seg_enabled = self._allow_splits

        g.addWidget(QLabel("Max segments — Column"), 0, 0)
        self._col_max_seg = QComboBox()
        self._col_max_seg.addItems(["1", "2", "3"])
        self._col_max_seg.setCurrentText(str(default_seg))
        self._col_max_seg.setEnabled(seg_enabled)
        g.addWidget(self._col_max_seg, 0, 1)

        g.addWidget(QLabel("Rafter"), 0, 2)
        self._raf_max_seg = QComboBox()
        self._raf_max_seg.addItems(["1", "2", "3"])
        self._raf_max_seg.setCurrentText(str(default_seg))
        self._raf_max_seg.setEnabled(seg_enabled)
        g.addWidget(self._raf_max_seg, 0, 3)

        if not self._allow_splits:
            hint = QLabel("(splits disabled — toggle 'Member varies along beam' to enable)")
            hint.setStyleSheet("color: #888;")
            g.addWidget(hint, 1, 0, 1, 4)

        g.addWidget(QLabel("Break-point snap (m)"), 2, 0)
        self._snap = QComboBox()
        self._snap.addItems(["0.25", "0.5", "1.0"])
        self._snap.setCurrentText("0.5")
        g.addWidget(self._snap, 2, 1)

        cpu_max = os.cpu_count() or 1
        g.addWidget(QLabel("CPU cores"), 3, 0)
        self._workers = QComboBox()
        self._workers.addItems([str(i) for i in range(1, cpu_max + 1)])
        self._workers.setCurrentText(str(min(4, cpu_max)))
        g.addWidget(self._workers, 3, 1)
        g.addWidget(QLabel(f"(machine has {cpu_max})"), 3, 2, 1, 2)

        g.addWidget(QLabel("Solver mode"), 4, 0)
        self._mode = QComboBox()
        self._mode.addItems(list(_MODE_LABELS.keys()))
        self._mode.setCurrentText("Optimal (provably optimal)")
        g.addWidget(self._mode, 4, 1, 1, 3)
        return gb

    # ── Run / progress / finish ─────────────────────────────────────────

    def _on_run(self) -> None:
        opt_col = self._opt_column.isChecked()
        opt_raf = self._opt_rafter.isChecked()
        if not (opt_col or opt_raf):
            self._status.setText("Select at least one member to optimise.")
            return
        family = [n for n, cb in self._section_checks.items() if cb.isChecked()]
        if not family:
            self._status.setText("Select at least one section.")
            return

        self._apply_column_at_run = opt_col
        self._apply_rafter_at_run = opt_raf

        col_max_seg = int(self._col_max_seg.currentText())
        raf_max_seg = int(self._raf_max_seg.currentText())
        snap = float(self._snap.currentText())
        workers = int(self._workers.currentText())
        mode = _MODE_LABELS[self._mode.currentText()]
        column_family = family if opt_col else []
        rafter_family = family if opt_raf else []

        self._set_inputs_enabled(False)
        self._action_btn.setEnabled(False)
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        self._status.setText("Searching…")
        self._preview.setText("")
        self._start_time = time.perf_counter()
        self._elapsed.setText("Elapsed: 0.0s")
        self._elapsed_timer.start()

        self._thread = QThread(self)
        self._worker = OptimiserWorker(
            self._inputs,
            column_family=column_family,
            rafter_family=rafter_family,
            column_max_segments=col_max_seg,
            rafter_max_segments=raf_max_seg,
            snap_m=snap,
            workers=workers,
            mode=mode,
            optimise_column=opt_col,
            optimise_rafter=opt_raf,
            held_column_layout=self._held_column_layout,
            held_rafter_layout=self._held_rafter_layout,
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    def _on_progress(self, done: int, total: int) -> None:
        self._progress.setRange(0, max(total, 1))
        self._progress.setValue(done)
        self._status.setText(f"{done}/{total} layouts evaluated")

    def _on_finished(self, result) -> None:
        self._elapsed_timer.stop()
        self._freeze_elapsed()
        self._worker = None
        self._thread = None
        if result is None:
            self._status.setText("No passing layout found.")
            self._preview.setText("")
            self._set_inputs_enabled(True)
            self._action_btn.setEnabled(True)
            self._action_btn.setText("Run")
            try:
                self._action_btn.clicked.disconnect()
            except (TypeError, RuntimeError):
                pass
            self._action_btn.clicked.connect(self._on_run)
            return

        self._status.setText(
            f"Best layout: {result.mass_kg:.1f} kg total mass — "
            "Accept to apply, Cancel to discard.")
        lines: list[str] = []
        if self._apply_column_at_run:
            lines.append(_format_layout(result.column_layout, "Column"))
        if self._apply_rafter_at_run:
            lines.append(_format_layout(result.rafter_layout, "Rafter"))
        self._preview.setText("\n".join(lines))

        self._pending_result = result
        self._action_btn.setText("Accept")
        self._action_btn.setEnabled(True)
        try:
            self._action_btn.clicked.disconnect()
        except (TypeError, RuntimeError):
            pass
        self._action_btn.clicked.connect(self._on_accept)

    def _on_error(self, msg: str) -> None:
        self._elapsed_timer.stop()
        self._freeze_elapsed()
        self._worker = None
        self._thread = None
        self._status.setText(f"Error: {msg}")
        self._preview.setText("")
        self._set_inputs_enabled(True)
        self._action_btn.setEnabled(True)
        self._action_btn.setText("Run")
        try:
            self._action_btn.clicked.disconnect()
        except (TypeError, RuntimeError):
            pass
        self._action_btn.clicked.connect(self._on_run)

    def _on_accept(self) -> None:
        self.optimiser_result = getattr(self, "_pending_result", None)
        self.apply_column = self._apply_column_at_run
        self.apply_rafter = self._apply_rafter_at_run
        self.accept()

    # ── Lifecycle / utility ─────────────────────────────────────────────

    def reject(self) -> None:
        # Cancel any in-flight worker and wait for it to finish so a late
        # signal does not arrive at a deleted dialog.
        if self._worker is not None:
            self._worker.cancel()
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
        self._elapsed_timer.stop()
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt signature)
        self.reject()
        event.accept()

    def _tick_elapsed(self) -> None:
        if self._start_time is None:
            return
        self._elapsed.setText(f"Elapsed: {time.perf_counter() - self._start_time:.1f}s")

    def _freeze_elapsed(self) -> None:
        if self._start_time is None:
            return
        self._elapsed.setText(f"Elapsed: {time.perf_counter() - self._start_time:.1f}s")

    def _set_inputs_enabled(self, enabled: bool) -> None:
        for w in (self._opt_column, self._opt_rafter,
                  self._col_max_seg, self._raf_max_seg,
                  self._snap, self._workers, self._mode):
            w.setEnabled(enabled and (
                w not in (self._col_max_seg, self._raf_max_seg)
                or self._allow_splits))
        for cb in self._section_checks.values():
            cb.setEnabled(enabled)
```

- [ ] **Step 2: Verify the module imports cleanly**

Run: `python -c "from portal_frame.gui_qt.dialogs.optimiser_dialog import OptimiserDialog; print(OptimiserDialog.__name__)"`
Expected: prints `OptimiserDialog` and exits 0.

- [ ] **Step 3: Commit**

```bash
git add portal_frame/gui_qt/dialogs/optimiser_dialog.py
git commit -m "feat(qt-m8): OptimiserDialog with grouped UI and threaded Run/Accept/Cancel flow"
```

---

## Task 6: Frame tab — "Member Optimization" button + signal

**Files:**
- Modify: `portal_frame/gui_qt/tabs/frame_tab.py`

- [ ] **Step 1: Add the signal**

In `portal_frame/gui_qt/tabs/frame_tab.py`, find the existing class-level signal lines (look for `render_requested = Signal()`). Add directly below:

```python
    optimise_requested = Signal()
```

- [ ] **Step 2: Add the button**

In the MEMBER SECTIONS block of the same file, find where the stiffener editors are added (around `layout.addWidget(self.column_editor)` — the line just before `# --- Supports group ---`). After the column-editor `addWidget`, append:

```python
        # M8 — Member Optimization launcher. Always visible regardless of the
        # stiffener toggle, matching the Tk dialog placement.
        from PySide6.QtWidgets import QPushButton
        self.optimise_btn = QPushButton("Member Optimization")
        self.optimise_btn.clicked.connect(self.optimise_requested.emit)
        layout.addWidget(self.optimise_btn)
```

(If `QPushButton` is already imported at module level, drop the inline import and use the existing one.)

- [ ] **Step 3: Sanity-check the import**

Run: `python -c "from portal_frame.gui_qt.tabs.frame_tab import FrameTab; print(hasattr(FrameTab, 'optimise_requested'))"`
Expected: prints `True`.

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/tabs/frame_tab.py
git commit -m "feat(qt-m8): Member Optimization button + optimise_requested signal on Frame tab"
```

---

## Task 7: App wiring + GUI smoke test

**Files:**
- Modify: `portal_frame/gui_qt/app.py`

- [ ] **Step 1: Add `_open_optimiser` and `_apply_optimiser_result`**

Open `portal_frame/gui_qt/app.py`. Add the following two methods to the main window class (alongside `_on_render` / `_on_analyse`):

```python
    def _open_optimiser(self) -> None:
        from PySide6.QtWidgets import QDialog, QMessageBox

        from portal_frame.gui_qt.analysis_runner import build_optimiser_inputs
        from portal_frame.gui_qt.dialogs.optimiser_dialog import OptimiserDialog
        from portal_frame.models.supports import SupportCondition

        try:
            inputs = {
                **self.frame_tab.get_inputs(),
                **self.gravity_tab.get_inputs(),
                **self.deflection_tab.get_inputs(),
            }
            supports = SupportCondition(
                left_base=inputs["left_base"],
                right_base=inputs["right_base"],
                fixity_percent=inputs["fixity_percent"],
                sls_partial_only=inputs["sls_partial_only"],
            )
            opt_inputs = build_optimiser_inputs(
                span=inputs["span"],
                eave_height=inputs["eave_height"],
                roof_pitch=inputs["roof_pitch"],
                roof_pitch_2=inputs["roof_pitch_2"],
                roof_type=inputs.get("roof_type", "gable"),
                bay_spacing=inputs["bay_spacing"],
                column_section_name=inputs["column_section"],
                rafter_section_name=inputs["rafter_section"],
                sections=self._sections,
                dead_load_roof=inputs["dead_load_roof"],
                dead_load_wall=inputs["dead_load_wall"],
                live_load_roof=inputs["live_load_roof"],
                wind_cases=self.wind_tab.get_wind_cases(),
                earthquake=self.eq_tab.get_inputs(),
                crane=self.crane_tab.get_inputs(),
                canopy_left=inputs.get("canopy_left"),
                canopy_right=inputs.get("canopy_right"),
                column_layout=inputs.get("column_layout"),
                rafter_layout=inputs.get("rafter_layout"),
                supports=supports,
                sls_apex_ratio_wind=inputs.get("apex_limit_wind", 180),
                sls_apex_ratio_eq=inputs.get("apex_limit_eq", 360),
                sls_drift_ratio_wind=inputs.get("drift_limit_wind", 150),
                sls_drift_ratio_eq=inputs.get("drift_limit_eq", 300),
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Member Optimization", str(exc))
            return

        allow_splits = self.frame_tab.stiffeners_enabled.isChecked()
        held_col = inputs.get("column_layout") if allow_splits else None
        held_raf = inputs.get("rafter_layout") if allow_splits else None

        dlg = OptimiserDialog(
            self,
            inputs=opt_inputs,
            available_sections=list(self._sections.keys()),
            column_base_name=inputs["column_section"],
            rafter_base_name=inputs["rafter_section"],
            held_column_layout=held_col,
            held_rafter_layout=held_raf,
            allow_splits=allow_splits,
        )

        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._apply_optimiser_result(
                dlg.optimiser_result, dlg.apply_column, dlg.apply_rafter,
                allow_splits,
            )

    def _apply_optimiser_result(
        self, result, apply_column: bool, apply_rafter: bool,
        allow_splits: bool,
    ) -> None:
        if result is None:
            return
        ft = self.frame_tab
        changed = False
        if apply_column and result.column_layout is not None:
            if allow_splits:
                ft.column_editor.set_layout(result.column_layout)
            elif len(result.column_layout.segments) == 1:
                ft.column_section.set(result.column_layout.segments[0].section_name)
            changed = True
        if apply_rafter and result.rafter_layout is not None:
            if allow_splits:
                ft.rafter_editor.set_layout(result.rafter_layout)
            elif len(result.rafter_layout.segments) == 1:
                ft.rafter_section.set(result.rafter_layout.segments[0].section_name)
            changed = True
        if changed:
            self._clear_stale_results()
            self.frame_tab.render_requested.emit()
```

- [ ] **Step 2: Connect the signal**

In `_build_central` (look for where `frame_tab.render_requested.connect(...)` is wired). Add the line:

```python
        self.frame_tab.optimise_requested.connect(self._open_optimiser)
```

- [ ] **Step 3: GUI smoke test — app starts, no traceback**

Run (PowerShell, run in background, then check stderr):

```powershell
python -m portal_frame.run_gui 2> smoke_err.txt &
Start-Sleep -Seconds 4
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt (Get-Date).AddSeconds(-10) } | Stop-Process
```

Run: `Select-String -Path smoke_err.txt -Pattern "Traceback" -SimpleMatch`
Expected: no output (no `Traceback` lines). If any match, read `smoke_err.txt`, fix the failure, repeat this step.

- [ ] **Step 4: Manual interactive smoke (operator action)**

Run: `python -m portal_frame.run_gui`
Then in the running app:
1. Frame tab is selected by default. Press **Member Optimization**.
2. The dialog opens with two members ticked, the related sections pre-ticked, default solver settings.
3. Press **Run**. The progress bar moves, the elapsed counter ticks, status shows `N/M layouts evaluated`.
4. On completion the preview shows one or two lines (e.g. `Column: 63020N (uniform 6.00 m)`) and the action button reads **Accept**.
5. Press **Accept**. The dialog closes, the column/rafter combo updates, the canvas re-renders.
6. Open the dialog again, press **Run**, then **Cancel** mid-run. Dialog closes cleanly. No `Traceback` in the terminal.

If any step fails, fix and repeat. Mark complete only when all six steps pass.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/app.py
git commit -m "feat(qt-m8): wire OptimiserDialog into the Qt app (open + apply result)"
```

---

## Task 8: Documentation updates

**Files:**
- Modify: `docs/PRD.md`
- Modify: `docs/ARCHITECTURE.md`
- Modify: `CLAUDE.md`

- [ ] **Step 1: Update `docs/PRD.md` §1.5**

Find the existing line in §1.5 that names M8 as the next pending milestone (added during M7). Replace it with text noting that M8 (Member Optimiser dialog port) is now complete and the Qt UI has reached full feature parity with Tk. Keep the surrounding context intact — only this status line changes.

- [ ] **Step 2: Update `docs/ARCHITECTURE.md` §13**

In §13 (Migration status), append an entry for **M8 — Member Optimiser dialog port (complete)** and add a short bullet list under it naming:

- `gui_qt/dialogs/optimiser_dialog.py` — modal `QDialog` UI + Run/Accept/Cancel flow.
- `gui_qt/dialogs/optimiser_worker.py` — `OptimiserWorker(QObject)` running `find_lightest_layout` on a `QThread`.
- `gui_qt/dialogs/optimiser_helpers.py` — pure `_related_to_base` / `_format_layout` helpers.
- `gui_qt/analysis_runner.py` — new `build_optimiser_inputs` + extracted `_compose_geometry` shared with `build_request`.
- Wiring: `frame_tab.optimise_requested` → `app._open_optimiser` / `_apply_optimiser_result`.

Mention that the optimiser uses the same `eave_height` / `1.5` effective-length fallback as the existing Qt design-check path.

- [ ] **Step 3: Update `CLAUDE.md` Source-of-Truth note**

In the "Source of Truth" section, replace the existing "M7 (canopy port) is complete and tagged `qt-m7-complete`" line with one that also names M8 as complete (the optimiser dialog port).

- [ ] **Step 4: Run the full test suite one final time**

Run: `python -m pytest tests/ -q`
Expected: all tests pass — same count as after Task 3 plus any tests added during the implementation.

- [ ] **Step 5: Commit**

```bash
git add docs/PRD.md docs/ARCHITECTURE.md CLAUDE.md
git commit -m "docs(qt-m8): mark Member Optimiser dialog port complete (M8)"
```

---

## Done criteria

- All 8 tasks above committed.
- `python -m pytest tests/ -q` is green.
- `python -m portal_frame.run_gui` launches with no `Traceback` and the Member Optimization button opens a working dialog whose Accept applies the layout and triggers a canvas re-render.
- PRD, ARCHITECTURE, and CLAUDE.md reflect M8 complete.