# Qt M8 — Member Optimiser Dialog Port — Design Spec

**Date:** 2026-05-22
**Status:** Approved
**Milestone:** Qt M8 (final feature-parity gap between the Qt and Tk UIs)

---

## 1. Goal

Port the Tk **Member Optimiser** dialog (`gui/dialogs/optimiser_dialog.py`) to the
Qt UI. After M8, the Qt app reaches full feature parity with Tk and the Tk UI can
be retired.

The optimiser searches for the lightest passing stiffener layout for the column
and/or rafter using the existing backend `standards/stiffener_optimiser.py`
(`find_lightest_layout`). That backend is **engine-agnostic and unchanged** — M8
is purely a new Qt front-end plus the wiring to feed it.

## 2. Scope

**In scope:** A Qt modal dialog with identical functionality and flow to the Tk
dialog, opened from a new "Member Optimization" button on the Frame tab.

**Minor Qt polish** (agreed): controls grouped in `QGroupBox`es; the
section-family checkbox list inside a `QScrollArea` so it never overflows. No
behaviour changes.

**Out of scope:** Any change to `standards/stiffener_optimiser.py`; new optimiser
features; the Tk dialog (left untouched until Tk retirement).

## 3. Background — what the Tk dialog does

`OptimiserDialog` (Tk) is a modal `Toplevel` that:

1. Lets the user pick which members to optimise (Column / Rafter checkboxes).
2. Lets the user pick a **section family** — a set of candidate sections — via a
   checkbox list. Sections sharing the base section's leading numeric stem are
   pre-ticked (`_related_to_base`).
3. Exposes solver settings: max-segments per member (1–3), break-point snap
   (0.25/0.5/1.0 m), CPU cores (1..cpu_count), and solver mode
   (optimal / fast / quickest).
4. Runs `find_lightest_layout` on a background thread, showing a progress bar,
   live status (`done/total layouts`), and an elapsed-time counter.
5. On completion shows a one-line preview per member and relabels the **Run**
   button to **Accept**. **Accept** applies the result; **Cancel** discards.
6. When "Member varies along beam" is OFF (`allow_splits=False`), max-segments
   selectors are forced to 1 and disabled — only uniform single-section layouts
   are searched, and the winning section is written to the base section combo
   rather than the multi-segment editor.

The backend contract (unchanged):

```python
# standards/stiffener_optimiser.py
@dataclass
class OptimiserInputs:
    geometry: PortalFrameGeometry
    loads: LoadInput
    supports: SupportCondition
    column_section_name: str
    rafter_section_name: str
    section_library: dict
    L_col: float
    L_raf: float
    sls_apex_ratio_wind: int = 180
    sls_apex_ratio_eq: int = 360
    sls_apex_ratio_dead: int = 0
    sls_drift_ratio_wind: int = 150
    sls_drift_ratio_eq: int = 300
    sls_drift_ratio_eq_uls: int = 0
    drift_kdm: float = 1.2

@dataclass
class OptimiserResult:
    column_layout: StiffenerLayout | None
    rafter_layout: StiffenerLayout | None
    mass_kg: float

SOLVER_MODES = ("optimal", "fast", "quickest")

def find_lightest_layout(
    inputs: OptimiserInputs, *,
    column_family: list[str], rafter_family: list[str],
    column_max_segments: int = 2, rafter_max_segments: int = 2,
    snap_m: float = 0.5, min_seg_m: float = 0.5,
    progress: Optional[Callable[[int, int], bool]] = None,
    workers: int = 1, mode: str = "optimal",
    optimise_column: bool = True, optimise_rafter: bool = True,
    held_column_layout: StiffenerLayout | None = None,
    held_rafter_layout: StiffenerLayout | None = None,
) -> OptimiserResult | None
```

`progress(done, total)` is called after each candidate; returning `False`
cancels the search. The function returns `None` if no layout passes.

## 4. Architecture

Three concerns, three units:

| Unit | File | Responsibility |
|------|------|----------------|
| `build_optimiser_inputs` | `gui_qt/analysis_runner.py` (modify) | Pure function — compose `OptimiserInputs` from primitives. No PySide6. |
| `OptimiserWorker` | `gui_qt/dialogs/optimiser_worker.py` (new) | `QObject` run on a `QThread`; wraps `find_lightest_layout`, emits Qt signals. No UI code. |
| `OptimiserDialog` | `gui_qt/dialogs/optimiser_dialog.py` (new) | `QDialog` — UI, validation, Run→Accept→Cancel flow. No threading code beyond owning the worker/thread. |

Wiring:

- `gui_qt/tabs/frame_tab.py` (modify) — add the "Member Optimization" button and
  an `optimise_requested = Signal()`.
- `gui_qt/app.py` (modify) — connect the signal, build inputs, open the dialog,
  apply the result.

The dialog needs wind/earthquake/crane inputs (other tabs) and the section
library (`app._sections`); the Frame tab does not own those. So the Frame tab
only **emits a request** and `app` orchestrates — consistent with how `app`
already drives `_on_render` / `_on_analyse`.

### Why a worker on a QThread (chosen approach)

`find_lightest_layout` can run for several seconds and itself uses a
`ProcessPoolExecutor`. The worker-object-on-`QThread` pattern keeps the dialog
file purely UI and the worker file purely threading. Qt signals marshal safely
across the thread boundary. Cancellation is a flag the `progress` callback
checks — identical semantics to the Tk version (the in-flight chunk completes,
no further chunks are submitted).

## 5. Component detail

### 5.1 `build_optimiser_inputs` — `gui_qt/analysis_runner.py`

A new pure function mirroring the existing `build_request` parameter style.

To avoid logic drift, geometry construction is extracted into a module-level
helper `_compose_geometry(...)` that **both** `build_request` and
`build_optimiser_inputs` call. `build_optimiser_inputs` reuses `build_request`
for `load_input` and `supports` (one extra, negligible geometry rebuild).

```python
def _compose_geometry(
    *, span: float, eave_height: float, roof_pitch: float,
    roof_pitch_2: float | None, bay_spacing: float, roof_type: str,
    crane: CraneInputs | None,
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
    canopy_left: CanopyConfig | None,
    canopy_right: CanopyConfig | None,
) -> PortalFrameGeometry:
    """Build the PortalFrameGeometry shared by build_request and the optimiser."""
    geometry = PortalFrameGeometry(
        span=span, eave_height=eave_height, roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2, bay_spacing=bay_spacing, roof_type=roof_type,
        crane_rail_height=crane.rail_height if crane is not None else None,
    )
    geometry.column_stiffeners = column_layout
    geometry.rafter_stiffeners = rafter_layout
    if canopy_left is not None:
        geometry.canopy_left = canopy_left
    if canopy_right is not None:
        geometry.canopy_right = canopy_right
    return geometry


def build_optimiser_inputs(
    *,
    span: float, eave_height: float, roof_pitch: float, bay_spacing: float,
    column_section_name: str, rafter_section_name: str,
    sections: dict[str, CFS_Section],
    roof_pitch_2: float | None = None, roof_type: str = "gable",
    supports: SupportCondition | None = None,
    dead_load_roof: float = 0.0, dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
    wind_cases: list | None = None,
    earthquake: EarthquakeInputs | None = None,
    crane: CraneInputs | None = None,
    column_layout: StiffenerLayout | None = None,
    rafter_layout: StiffenerLayout | None = None,
    canopy_left: CanopyConfig | None = None,
    canopy_right: CanopyConfig | None = None,
    sls_apex_ratio_wind: int = 180, sls_apex_ratio_eq: int = 360,
    sls_drift_ratio_wind: int = 150, sls_drift_ratio_eq: int = 300,
) -> OptimiserInputs:
    """Compose OptimiserInputs from explicit primitive inputs.

    Raises KeyError if either section name is missing from `sections`.
    """
    req = build_request(
        span=span, eave_height=eave_height, roof_pitch=roof_pitch,
        bay_spacing=bay_spacing, column_section_name=column_section_name,
        rafter_section_name=rafter_section_name, sections=sections,
        roof_pitch_2=roof_pitch_2, roof_type=roof_type, supports=supports,
        dead_load_roof=dead_load_roof, dead_load_wall=dead_load_wall,
        live_load_roof=live_load_roof, wind_cases=wind_cases,
        earthquake=earthquake, crane=crane,
        column_layout=column_layout, rafter_layout=rafter_layout,
        canopy_left=canopy_left, canopy_right=canopy_right,
    )
    geometry = _compose_geometry(
        span=span, eave_height=eave_height, roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2, bay_spacing=bay_spacing, roof_type=roof_type,
        crane=crane, column_layout=column_layout, rafter_layout=rafter_layout,
        canopy_left=canopy_left, canopy_right=canopy_right,
    )
    return OptimiserInputs(
        geometry=geometry,
        loads=req.load_input,
        supports=req.supports,
        column_section_name=column_section_name,
        rafter_section_name=rafter_section_name,
        section_library=sections,
        L_col=eave_height,   # mirrors app.py design-check fallback
        L_raf=1.5,           # mirrors app.py design-check fallback
        sls_apex_ratio_wind=sls_apex_ratio_wind,
        sls_apex_ratio_eq=sls_apex_ratio_eq,
        sls_drift_ratio_wind=sls_drift_ratio_wind,
        sls_drift_ratio_eq=sls_drift_ratio_eq,
    )
```

**Effective lengths.** Qt has no `Le` inputs; `app.py`'s design-check path
already falls back to `L_col = eave_height`, `L_raf = 1.5`. `build_optimiser_inputs`
uses the same fallback so the optimiser and the design checks agree.

**SLS ratios.** `OptimiserInputs.sls_apex_ratio_dead`,
`sls_drift_ratio_eq_uls`, and `drift_kdm` are not exposed in the Qt UI; they keep
their dataclass defaults (`0`, `0`, `1.2`) — `0` means "no check", matching the
existing Qt behaviour.

`build_request` is refactored so its own geometry block calls `_compose_geometry`
(behaviour unchanged — verified by existing tests still passing).

### 5.2 `OptimiserWorker` — `gui_qt/dialogs/optimiser_worker.py` (new, ~70 lines)

```python
from PySide6.QtCore import QObject, Signal


class OptimiserWorker(QObject):
    """Runs find_lightest_layout off the GUI thread.

    Construct with all search parameters, move to a QThread, connect `run`
    to the thread's `started` signal. Emits `progress`, `finished`, `error`.
    """

    progress = Signal(int, int)        # done, total
    finished = Signal(object)          # OptimiserResult | None
    error = Signal(str)

    def __init__(self, inputs, *, column_family, rafter_family,
                 column_max_segments, rafter_max_segments, snap_m,
                 workers, mode, optimise_column, optimise_rafter,
                 held_column_layout, held_rafter_layout):
        super().__init__()
        self._inputs = inputs
        self._kwargs = dict(
            column_family=column_family, rafter_family=rafter_family,
            column_max_segments=column_max_segments,
            rafter_max_segments=rafter_max_segments, snap_m=snap_m,
            workers=workers, mode=mode,
            optimise_column=optimise_column, optimise_rafter=optimise_rafter,
            held_column_layout=held_column_layout,
            held_rafter_layout=held_rafter_layout,
        )
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        from portal_frame.standards.stiffener_optimiser import find_lightest_layout

        def _progress_cb(done: int, total: int) -> bool:
            self.progress.emit(done, total)
            return not self._cancel

        try:
            result = find_lightest_layout(
                self._inputs, progress=_progress_cb, **self._kwargs)
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))
            return
        self.finished.emit(result)
```

`find_lightest_layout` is imported lazily inside `run()` so the dialog module
stays cheap to import.

### 5.3 `OptimiserDialog` — `gui_qt/dialogs/optimiser_dialog.py` (new, ~290 lines)

**Two pure helpers ported verbatim from the Tk module** (no tk dependency):

- `_format_layout(layout, label) -> str` — one-line layout summary for the
  preview (`"Column: 63020S2 [0.00-2.50 m] + 63020N [2.50-6.00 m]"`, or
  `"Column: 63020N (uniform 6.00 m)"`, or `"Column: (no stiffener)"`).
- `_related_to_base(base_name, all_names) -> set[str]` — sections sharing the
  leading numeric stem, stem followed by a non-digit (so `50020` does not match
  `500200`).

**Constructor:**

```python
class OptimiserDialog(QDialog):
    def __init__(self, parent, *, inputs: OptimiserInputs,
                 available_sections: list[str],
                 column_base_name: str = "",
                 rafter_base_name: str = "",
                 held_column_layout: StiffenerLayout | None = None,
                 held_rafter_layout: StiffenerLayout | None = None,
                 allow_splits: bool = True):
```

**Result contract.** The dialog is run with `exec()`. On **Accept** it sets
three attributes then calls `self.accept()`:

- `self.optimiser_result: OptimiserResult` — the winning layout.
- `self.apply_column: bool` — whether the user opted to update the column.
- `self.apply_rafter: bool` — whether the user opted to update the rafter.

`apply_column`/`apply_rafter` are captured from the Optimise checkboxes **at Run
time** (not Accept time), matching Tk's `_last_apply`. On **Cancel** the dialog
calls `self.reject()` and these attributes are not set (`optimiser_result`
defaults to `None`).

**UI layout** — `QVBoxLayout`, three `QGroupBox`es then the progress area then
the buttons (`QDialogButtonBox` is not used — a custom row gives the
Run↔Accept relabel):

1. **GroupBox "Members to optimise"** — `QCheckBox` Column + Rafter, both
   checked by default.
2. **GroupBox "Section family"** — a `QScrollArea` (`widgetResizable=True`,
   max height ~160 px) wrapping a widget with one `QCheckBox` per
   `available_sections` entry. Pre-ticked = `_related_to_base(column_base_name,
   …) | _related_to_base(rafter_base_name, …)`.
3. **GroupBox "Solver settings"** — `QGridLayout`:
   - Max segments — Column `QComboBox` `[1,2,3]`, Rafter `QComboBox` `[1,2,3]`.
     Default `2` when `allow_splits`, else `1` and **both disabled**; a dim hint
     label `"(splits disabled — toggle 'Member varies along beam' to enable)"`
     shows when disabled.
   - Break-point snap (m) — `QComboBox` `[0.25, 0.5, 1.0]`, default `0.5`.
   - CPU cores — `QComboBox` `1..os.cpu_count()`, default `min(4, cpu_count)`,
     with a `"(machine has N)"` label.
   - Solver mode — `QComboBox` with labels mapped to internal values:
     `"Optimal (provably optimal)" → "optimal"`,
     `"Fast (>=99% accuracy)" → "fast"`,
     `"Quickest (~90-95% accuracy)" → "quickest"`. Default Optimal.
4. **Progress area** — `QProgressBar`; a status `QLabel` (left) and an elapsed
   `QLabel` (right) on one row; a word-wrapped preview `QLabel` below.
5. **Button row** — `Cancel` and the action button (`Run`, relabels to
   `Accept`), right-aligned.

The dialog is modal: `setModal(True)` (the caller uses `exec()`).
Styling reuses `gui_qt/theme.py` constants and follows the dark-theme
stylesheets already used by `frame_tab.py` widgets.

**Run flow (`_on_run`):**

1. Validate: ≥1 member checked, ≥1 section ticked. On failure set the status
   label and return (no dialog/popup).
2. Read settings. `column_family = family if opt_col else []`,
   `rafter_family = family if opt_rafter else []`.
3. Store `self._apply_column, self._apply_rafter = opt_col, opt_rafter`.
4. Disable all input widgets; set status `"Searching…"`, progress to busy.
5. Create a `QThread` and an `OptimiserWorker`; `worker.moveToThread(thread)`.
   Connect `thread.started → worker.run`; `worker.progress → _on_progress`;
   `worker.finished → _on_finished`; `worker.error → _on_error`;
   `worker.finished`/`worker.error → thread.quit`;
   `thread.finished → thread.deleteLater` and `worker.deleteLater`.
   Keep references (`self._thread`, `self._worker`) so they are not GC'd.
6. Start a `QTimer` (100 ms) updating the elapsed label; record
   `time.perf_counter()` start.
7. `thread.start()`.

**Progress (`_on_progress(done, total)`):** set progress bar range/value and
status `"{done}/{total} layouts evaluated"`.

**Finish (`_on_finished(result)`):** stop the elapsed timer; freeze the final
elapsed text. If `result is None`: status `"No passing layout found."`, clear
preview, re-enable inputs, action button stays `Run`. Otherwise: status
`"Best layout: {mass:.1f} kg total mass — Accept to apply, Cancel to discard."`;
preview = `_format_layout` lines for whichever sides `_apply_column`/
`_apply_rafter` are true; relabel the action button to `Accept`
(`clicked → _on_accept`). Inputs stay disabled (the search is done; the user
either accepts or cancels).

**Error (`_on_error(msg)`):** stop the timer, status `"Error: {msg}"`,
re-enable inputs, action button stays `Run`.

**Accept (`_on_accept`):** set `optimiser_result`, `apply_column`,
`apply_rafter`; `self.accept()`.

**Cancel / close.** `reject()` is overridden (and `closeEvent` routed to it):
if a worker thread is running, call `worker.cancel()`, then `thread.quit()` and
`thread.wait()` so the in-flight chunk finishes before the dialog is destroyed
(prevents a freed-dialog crash from a late signal). Then call the base
`reject()`. `thread.wait()` may block briefly (one chunk) — acceptable and
matches the Tk "in-flight chunk completes" behaviour.

### 5.4 Frame tab wiring — `gui_qt/tabs/frame_tab.py`

Add a class-level signal and a button in the MEMBER SECTIONS block, placed after
the stiffener editors and before the SUPPORTS header:

```python
optimise_requested = Signal()
...
self.optimise_btn = QPushButton("Member Optimization")
self.optimise_btn.clicked.connect(self.optimise_requested.emit)
layout.addWidget(self.optimise_btn)
```

The button is **always visible**, regardless of the "Member varies along beam"
toggle — matching Tk.

### 5.5 App wiring — `gui_qt/app.py`

Connect the signal in `_build_central`:

```python
self.frame_tab.optimise_requested.connect(self._open_optimiser)
```

New method `_open_optimiser`:

```python
def _open_optimiser(self) -> None:
    from PySide6.QtWidgets import QDialog, QMessageBox
    from portal_frame.gui_qt.analysis_runner import build_optimiser_inputs
    from portal_frame.gui_qt.dialogs.optimiser_dialog import OptimiserDialog

    try:
        inputs = {**self.frame_tab.get_inputs(),
                  **self.gravity_tab.get_inputs(),
                  **self.deflection_tab.get_inputs()}
        supports = SupportCondition(
            left_base=inputs["left_base"], right_base=inputs["right_base"],
            fixity_percent=inputs["fixity_percent"],
            sls_partial_only=inputs["sls_partial_only"])
        opt_inputs = build_optimiser_inputs(
            span=inputs["span"], eave_height=inputs["eave_height"],
            roof_pitch=inputs["roof_pitch"], roof_pitch_2=inputs["roof_pitch_2"],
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
        self, inputs=opt_inputs,
        available_sections=list(self._sections.keys()),
        column_base_name=inputs["column_section"],
        rafter_base_name=inputs["rafter_section"],
        held_column_layout=held_col, held_rafter_layout=held_raf,
        allow_splits=allow_splits)

    if dlg.exec() == QDialog.DialogCode.Accepted:
        self._apply_optimiser_result(
            dlg.optimiser_result, dlg.apply_column, dlg.apply_rafter,
            allow_splits)
```

New method `_apply_optimiser_result`:

```python
def _apply_optimiser_result(self, result, apply_column, apply_rafter,
                            allow_splits) -> None:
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

(`column_layout`/`rafter_layout` may be `None` for a side that searched to "no
stiffener" or was held — those are skipped, matching Tk. `LabeledCombo.set` is
the existing setter on `column_section`/`rafter_section`.)

## 6. Error handling

| Failure | Handling |
|---------|----------|
| Missing section / bad geometry while building inputs | `build_optimiser_inputs` raises → caught in `_open_optimiser` → `QMessageBox.warning`, dialog not opened. |
| No member or no section selected at Run | `_on_run` sets the status label, returns; no search starts. |
| Exception inside `find_lightest_layout` | `OptimiserWorker.error` → `_on_error` → status `"Error: …"`, inputs re-enabled, Run stays Run. |
| No passing layout found | `find_lightest_layout` returns `None` → `_on_finished(None)` → status `"No passing layout found."`, Run stays Run. |
| Dialog closed mid-search | `reject()` cancels the worker, `thread.wait()`s for the in-flight chunk, then destroys cleanly. |

## 7. Testing

| Test | Type | What it checks |
|------|------|----------------|
| `build_optimiser_inputs` returns a populated `OptimiserInputs` | Unit (pytest) | geometry/loads/supports/section names/library/SLS ratios all set; `L_col == eave_height`, `L_raf == 1.5`. |
| `build_optimiser_inputs` raises `KeyError` for a missing section | Unit | Bad `column_section_name` raises. |
| `build_request` output unchanged after `_compose_geometry` refactor | Unit | Existing `analysis_runner` / topology tests still pass. |
| `_related_to_base` stem matching | Unit | `"63020N"` → `{63020N,63020S1,63020S2}`; `"50020"` excludes `"500200"`. |
| `_format_layout` rendering | Unit | `None` → `"(no stiffener)"`; single segment → `"(uniform X m)"`; multi-segment → `" + "`-joined ranges. |
| GUI smoke test | Manual / scripted | Launch app, no `Traceback` on stderr; open dialog, Run, Accept, confirm the layout is applied and the canvas re-renders. |

The dialog and worker are GUI/threaded and not unit-tested directly; the pure
helpers and `build_optimiser_inputs` carry the automated coverage. Per the
project GUI-smoke-test rule, the launch test greps stderr for `Traceback`.

## 8. File-size budget

| File | Action | Approx size |
|------|--------|-------------|
| `gui_qt/dialogs/optimiser_dialog.py` | new | ~290 lines |
| `gui_qt/dialogs/optimiser_worker.py` | new | ~70 lines |
| `gui_qt/analysis_runner.py` | modify (+`_compose_geometry`, `+build_optimiser_inputs`) | ~110 → ~185 lines |
| `gui_qt/tabs/frame_tab.py` | modify (+button, +signal) | +~6 lines |
| `gui_qt/app.py` | modify (+2 methods, +1 connect) | +~70 lines |
| `tests/test_qt_optimiser_inputs.py` | new | ~90 lines |

All within the ≤500–800-line target.

## 9. Documentation updates

On completion:

- **`docs/PRD.md`** §1.5 — mark M8 complete; note the Qt Member Optimiser
  reaches parity with Tk.
- **`docs/ARCHITECTURE.md`** §13 — record the new `gui_qt/dialogs/optimiser_*`
  modules, the `build_optimiser_inputs` helper, and the M8-complete status.
- **`CLAUDE.md`** — update the Source-of-Truth migration note (M8 complete).

## 10. Out-of-scope / deferred

- No changes to `standards/stiffener_optimiser.py`.
- No `Le` (effective-length) inputs added to the Qt UI — the existing
  `eave_height` / `1.5` fallback is retained for both the optimiser and the
  design checks.
- The Tk `OptimiserDialog` is left in place until the Tk UI is formally retired.
