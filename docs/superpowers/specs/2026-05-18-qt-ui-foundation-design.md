# Qt + PyVista UI Foundation — Design Spec

**Date:** 2026-05-18
**Branch:** `feature/qt-ui-foundation`
**Author:** brainstorm with Nat (Formsteel)
**Status:** design — awaiting plan

---

## Summary

Rewrite the Portal Frame Design GUI from **Tkinter** to **PySide6 + pyvistaqt
(PyVista/VTK)**, to (a) modernise the UI toolkit and (b) prepare the canvas for
3D and for integration with the sibling `cad3d` project.

**v1 is parity-only.** No UI redesign — the Qt app must do everything the Tk
app does today, in the same arrangement. The prototype redesign (three-column
split, design-check rail, M1–M4 badges, moment overlay, accent palettes,
gable↔mono animation) lands in a separate **v2** effort after Tk is retired.

The rewrite ships as a **parallel build**: `portal_frame/gui_qt/` is built
alongside the existing `portal_frame/gui/`. Both ship from the same backend
(`models`, `standards`, `solvers`, `io`, `analysis`) until Qt reaches parity,
then Tk is deleted in one atomic PR.

## Goals

1. Replace Tkinter with PySide6 + pyvistaqt as the GUI toolkit.
2. Achieve full feature parity with the current Tk app (every tab, dialog,
   canvas overlay, optimiser, design check, export).
3. Use pyvistaqt's `QtInteractor` for the frame canvas from day 1 (2D camera
   in v1) so the v1→v2 transition to 3D is zero rework.
4. Lift orchestration files (`analysis_runner`, `diagram_controller`,
   `wind_generator`) out of `gui/` into a GUI-agnostic
   `portal_frame/orchestration/` package — both GUIs share them.
5. Keep all 244 backend unit tests green throughout.
6. Update sibling `cad3d`'s `CLAUDE.md` to align its long-term direction to
   Qt as well (no other cad3d files touched without explicit instruction).

## Non-goals (v1)

- **UI redesign.** No three-column split, no design-check rail, no M1–M4
  badges, no moment overlay, no accent palettes, no Schematic/Drafting finish.
  These are v2.
- **3D rendering.** Camera locked to top-down orthographic. v1 renders the
  same 2D frame the Tk app renders. 3D is v2.
- **Measuring tape tool.** Good idea (raised during brainstorm), parked for
  v2. Will reuse the v1 overlay-widget tech.
- **New features.** Anything that doesn't exist in today's Tk app is out of
  v1 scope.
- **cad3d implementation work.** Only `cad3d/CLAUDE.md` is touched, to note
  the Qt direction. cad3d's own M1–M6 milestones are out of scope for this
  effort.
- **Distribution-format changes.** PyInstaller single-exe stays. No new
  installer, no app stores.

## Locked decisions (from brainstorm)

| Decision | Choice | Why |
|---|---|---|
| Toolkit | **PySide6** | LGPLv3, free for closed-source commercial distribution (dynamically linked via pip). PyQt6 ruled out — GPL or paid licence. |
| Canvas | **pyvistaqt `QtInteractor`** from day 1 | 2D in v1, 3D in v2 with zero canvas-side rework. |
| Coexistence | **Parallel build** — `gui_qt/` next to `gui/` | Tk keeps working until Qt parity. Lowest risk. |
| v1 scope | **Parity only** | Doing toolkit swap AND redesign in one pass doubles risk and stretches timeline. |
| Build order | **Approach A — vertical slice** | Frame tab end-to-end first (de-risks PyVista canvas), then horizontal expansion. |
| cad3d alignment | **Update `cad3d/CLAUDE.md` only** | Don't touch other cad3d files without explicit instruction. |
| Licence policy | **Free for commercial use only** | MIT / BSD / Apache / LGPL-dynamic acceptable. No GPL, no AGPL, no paid licences. PyInstaller's bootloader exception is acceptable. |

## Architecture

### Module layout

```
portal_frame/
  models/        ── unchanged (GUI-agnostic)
  standards/     ── unchanged
  io/            ── unchanged
  solvers/       ── unchanged
  analysis/      ── unchanged

  orchestration/                NEW — lifted from gui/, no GUI imports
    __init__.py
    analysis_runner.py          was gui/analysis_runner.py
    diagram_controller.py       was gui/diagram_controller.py
    wind_generator.py           was gui/wind_generator.py

  gui/           ── EXISTING Tk app, untouched during rewrite, deleted in M8.
                    `gui/analysis_runner.py` etc. become thin re-export
                    shims to `orchestration/` during the M0 lift.

  gui_qt/                       NEW — Qt + pyvistaqt parity target
    __init__.py
    app.py                      QMainWindow shell, tab orchestration,
                                menu/status/toolbar
    theme.py                    QSS stylesheet + colour tokens
                                (mirrors gui/theme.py)
    widgets.py                  LabeledLineEdit, LabeledCombo
    persistence.py              port of gui/persistence.py
                                (Qt-widget-based; same JSON schema)
    canvas/
      frame_canvas.py           QtInteractor wrapper, pan/zoom/picking,
                                scale_keymap
      frame_render.py           update_frame (PyVista actors)
      diagrams.py               M/V/N/δ overlays as VTK polydata
      loads.py                  UDL bars + point-load arrows
      reactions.py              max/min reaction arrows
      labels.py                 draggable labels (Qt overlay widgets on
                                top of QtInteractor)
      hud.py                    HUD buttons (QToolButton in overlay frame)
      interaction.py            QObject event filters for pan/wheel/keys
                                /tooltips
    tabs/
      frame_tab.py              port of gui/tabs/frame_tab.py
      wind_tab.py               port of gui/tabs/wind_tab.py
      earthquake_tab.py
      crane_tab.py
      combos_tab.py
    dialogs/
      wind_surface_panel.py
      optimiser_dialog.py
      member_popout.py

  run_gui.py        ── EXISTING Tk launcher (untouched)
  run_gui_qt.py     ── NEW Qt launcher

portal_frame_gui.py         ── EXISTING Tk wrapper (untouched)
portal_frame_gui_qt.py      ── NEW Qt wrapper (optional, for parity)
```

**Mapping principle:** every file under `gui_qt/` mirrors a file under `gui/`
by name and responsibility. Parity check becomes mechanical — "for each
`gui/X.py`, does `gui_qt/X.py` exist and pass the same smoke?"

### Dependency additions

Add to `pyproject.toml` (and `requirements.txt` if used):

- `PySide6` (LGPLv3, Qt Company)
- `pyvistaqt` (MIT)

`pyvista` and `vtk` are pulled in transitively by `pyvistaqt`. Existing deps
unchanged.

For tests:

- `pytest-qt` (MIT) — targeted widget tests only.

### Canvas approach (pyvistaqt in 2D)

This is the highest-risk piece. Choices:

- **Plotter setup.** `pyvistaqt.QtInteractor` with `parallel_projection=True`
  and camera locked to look down +Z. Frame lives on the XY plane (Y-up,
  matches Tk app and cad3d convention).
- **Pan/zoom/fit.** Camera-pan, wheel-zoom, `plotter.reset_camera()` for
  fit-to-extents.
- **Members & geometry.** Each member is a `pv.PolyData` actor tagged via
  `actor.SetObjectName(f"member_{mid}")`. Picking returns the actor; we read
  its name to recover the member id. Replaces tkinter's tag string lookups.
- **Loads / diagrams / reactions.** Additive actor groups (`loads`, `forces`,
  `reactions`, `overlay_uls`, `overlay_sls`). Toggle visibility via
  `actor.visibility = bool`; no rebuild.
- **Picking.** `vtkPropPicker` with a small tolerance. Fallback if flaky:
  invisible thick "halo" actor per member for hit-testing.
- **Draggable labels.** Native Qt `QLabel` subclasses overlaid on the
  `QtInteractor`. Each label tracks a world-coordinate anchor; on every
  camera change the anchor is projected to screen and the QLabel is
  repositioned. Drag updates a world-space offset, stored exactly like
  today's `canvas._label_offsets`. Gives Qt-native drag UX without wrestling
  `vtkActor2D`.
- **HUD buttons (DIM/SLS/ULS/Normalize/-M+).** Same overlay pattern — a
  `QWidget` floated in the top-right corner of the QtInteractor's parent
  layout. Native `QToolButton`s. No VTK acrobatics.
- **Tooltips.** Qt's built-in `QToolTip.showText()` triggered from picker
  events.

**v1→v2 (3D) transition path.** Flip `parallel_projection=False`, unlock the
camera, the same actor graph renders in 3D. Labels and HUD don't change.

**Explicit non-features in v1 canvas:** lighting, shadows, PBR, textures,
picking gizmos, point clouds. Flat 2D only.

### Tab and dialog mapping

Mechanical mapping for most widgets:

| Tkinter | PySide6 |
|---|---|
| `tk.Tk` | `QMainWindow` |
| `ttk.Notebook` | `QTabWidget` |
| `ttk.Frame` | `QWidget` + `QVBoxLayout`/`QHBoxLayout`/`QGridLayout` |
| custom `LabeledEntry` | custom `LabeledLineEdit` (QLabel + QLineEdit + QDoubleValidator) |
| custom `LabeledCombo` | custom `LabeledCombo` (QLabel + QComboBox) |
| `tk.BooleanVar`+`Checkbutton` | `QCheckBox` |
| `tk.StringVar` traces | direct `textChanged` / `currentTextChanged` signal connect |
| `ttk.Treeview` | `QTableView` + `QStandardItemModel` (or `QTableWidget` for trivial cases) |
| `tk.Toplevel` | `QDialog` (modal) or `QWidget` w/ `Qt.Window` (non-modal) |
| `messagebox.*` | `QMessageBox.*` |
| `filedialog.*` | `QFileDialog.*` |
| `tk.Canvas` | `pyvistaqt.QtInteractor` (above) |

**Non-trivial dialogs:**

- **WindSurfacePanel** (`gui/dialogs/wind_surface_panel.py`). Sub-tabbed
  dialog (Walls / Roof / Canopy). Already factored into `wall_builders.py` /
  `roof_builders.py` helpers. Port = `QDialog` + `QTabWidget` for sub-tabs;
  helpers port function-by-function (they just need a parent widget + state
  dict).
- **OptimiserDialog.** Per-member checkboxes, segment spinners, CPU-cores
  combo, **live elapsed timer** (`QTimer` replaces `tk.after`), Run→Accept
  button flow, layout preview. Same shape, Qt-native widgets.
- **MemberPopout.** `QDialog` hosting `matplotlib.backends.backend_qtagg
  .FigureCanvasQTAgg` for the M/V/N/δ chart + `QTableView` for POI table +
  hover tracker. Matplotlib has a Qt backend — straightforward.

**State management.** Tk app uses `tk.StringVar/DoubleVar/BooleanVar` as the
single source of truth. In Qt the widget itself is source of truth
(`lineEdit.text()`, `combo.currentText()`). A simple `WidgetRegistry` dict
(`name → widget`) gives the same lookup capability `_collect_config` needs.

### Backend reuse and orchestration lift

`models/`, `standards/`, `solvers/`, `io/`, `analysis/` stay untouched.

`gui/`'s **orchestration files** are partially GUI-coupled today and should
be lifted to a new `portal_frame/orchestration/` package so both GUIs share
them:

| File today | After lift |
|---|---|
| `gui/analysis_runner.py` | `orchestration/analysis_runner.py` |
| `gui/diagram_controller.py` | `orchestration/diagram_controller.py` |
| `gui/wind_generator.py` | `orchestration/wind_generator.py` |
| `gui/persistence.py` | stays in `gui/`; `gui_qt/persistence.py` reimplements against Qt widgets (same JSON schema). |

The lift is one atomic PR at M0. Existing `gui/<file>.py` becomes a thin
re-export shim during transition, so the Tk app keeps working with no
behaviour change. Shims deleted in M8 with the rest of `gui/`.

### Data flow (matches Tk exactly)

```
1. User edits widget
2. Qt signal fires → gui_qt/<tab>.py handler reads new value
3. Handler calls orchestration.* to recompute
4. Handler updates dependent widgets + tells canvas to redraw
   via orchestration.diagram_controller
5. Canvas (frame_canvas.py) rebuilds PyVista actors via update_frame()
```

**Pull-based, explicit.** No observers, no event bus. Matches cad3d's
architectural principle so the eventual integration is mechanical.

## Milestones

Each milestone gets its own implementation plan and review checkpoint. Sizes
are rough — adjust on hitting them.

| M | Deliverable | Approx |
|---|---|---|
| **M0** | Orchestration lift; branch + backup ✅; project skeleton (`gui_qt/`, deps, launcher, smoke test) | 2–3 days |
| **M1** | App shell — `QMainWindow`, tab bar, status bar, menu, splash; empty tabs; launches without crash; label-tracking spike (3 labels, pan/zoom) | 2–3 days |
| **M2** | **Vertical slice** — Frame tab inputs + pyvistaqt canvas rendering FrameTopology (no overlays) + analysis run + console-printed reactions. End-to-end. | 1–2 weeks |
| **M3** | Frame tab full parity — dimensions, loads overlay, deflection diagram, M/V/N diagrams, ULS/SLS overlays, draggable labels, HUD | 1–2 weeks |
| **M4** | Other tabs — Gravity, Wind (incl. Wind Surface dialog), Earthquake, Crane, Combos | 2 weeks |
| **M5** | Dialogs — Member Popout, Optimiser (incl. live timer, accept/cancel), config dialogs | 1 week |
| **M6** | Persistence — JSON round-trip, recent files, auto-restore | 2–3 days |
| **M7** | SpaceGass export, reactions CSV, PyInstaller spec for Qt build, parity sign-off | 3–5 days |
| **M8** | Delete `portal_frame/gui/`; delete `gui/`-side orchestration shims; rename `gui_qt/` → `gui/`; update wrappers | 1 day |

**Total: ~6–8 weeks focused effort.**

Each milestone ends with: (a) Qt smoke test passes (no Traceback in stderr),
(b) Tk smoke test still passes, (c) all 244 backend tests still green,
(d) manual parity sweep of the affected feature against the Tk app.

## Testing & verification

**Backend tests.** All 244 existing tests stay green throughout. None import
Tk; the rewrite cannot affect them.

**Orchestration tests (M0).** When `analysis_runner` / `diagram_controller` /
`wind_generator` lift to `orchestration/`, add a small suite of end-to-end
tests at that package level (build a request → run analysis → assert output
shape). Pure Python; works for both GUIs.

**Qt widget tests (pytest-qt).** Targeted only, not exhaustive:

- `LabeledLineEdit` emits expected signal on edit.
- `LabeledCombo` populates and selects correctly.
- Each tab loads without crash; basic interactions don't raise.
- Persistence round-trip — apply config → collect config → equal dict.

Explicitly NOT writing exhaustive UI automation. Visual issues need a human
eye; the cost-benefit favours light coverage + manual parity sweeps.

**Smoke test gate (per milestone).**

```
python -m portal_frame.run_gui_qt 2> qt_launch.log &
# wait a few seconds, check process alive (tasklist)
# then grep -i "traceback\|qfatal\|segfault" qt_launch.log → must be empty
# then kill
```

Applies the existing rule from project memory
(`feedback_gui_smoke_test.md`): launching is not enough; stderr must be
clean.

**Manual parity verification (per milestone).** Launch BOTH apps side by
side, drive the same inputs, screenshot/compare canvas, compare JSON config
exports. Differences are fixed before the milestone is marked complete.

**Output verification.** SpaceGass exports from Qt must be byte-identical to
Tk's. `diff` is the gate at M7.

## Risks & mitigations

1. **pyvistaqt label tracking lag.** World→screen projection on every camera
   change to reposition QLabel overlays. If laggy, drag feels bad.
   *Mitigation:* M1 spike — throwaway demo with 3 labels under pan/zoom. If
   it stutters, fall back to native VTK 2D actors (uglier, no lag).

2. **Picker accuracy on thin lines.** `vtkCellPicker` can miss.
   *Mitigation:* `vtkPropPicker` + small tolerance. Fallback: invisible
   thick halo actor per member for hit-testing.

3. **PyInstaller bundle bloat.** PySide6 (~50 MB) + pyvistaqt + VTK
   (~120 MB) on top of existing ~200 MB exe. *Mitigation:* aggressive
   `excludes` in build.spec (Qt WebEngine, multimedia, qmlworker; matplotlib
   already excluded). Realistic target ~250 MB. Document, don't
   premature-optimise.

4. **Two GUIs concurrently slow feature work.** If a bug hits the Tk app
   mid-rewrite, fixes need both sides (or just Tk and re-port).
   *Mitigation:* freeze non-critical Tk changes during the rewrite. Only
   ship Tk hot-fixes on customer-blocker bugs.

5. **Orchestration lift breaks the Tk app.** Import-path changes.
   *Mitigation:* lift is one atomic PR; smoke test the Tk app before
   merging; keep re-export shims until M8.

6. **VTK/Qt PyInstaller edge cases on Windows.** VTK Qt plugins sometimes
   fail to bundle. *Mitigation:* test PyInstaller build at M2 (not M7), on
   a small slice, before too much surface depends on it.

## Migration triggers (course-correct points)

- M1 label-tracking spike fails after 2 days → switch to native VTK 2D
  actors (accept uglier UX).
- M2 vertical slice takes >3 weeks → re-evaluate scope. Possibly drop
  draggable labels from v1 (auto-position only, no drag).
- M5 Optimiser dialog shows threading/parallelism issues with
  `ProcessPoolExecutor` under Qt → revert to single-process Optimiser in v1.
- Bundle size at M7 exceeds 400 MB → cut something (rare matplotlib uses,
  scipy submodules).

## Rollback

Branch is `feature/qt-ui-foundation` off `main`. Worst case:

```
git switch main
git branch -D feature/qt-ui-foundation
```

Backup zip:
`C:\Users\CadWork4\Desktop\AI\PortalFrame-Backup-20260518-091626.zip`
(~187 MB) — disaster-recovery snapshot of the whole working tree, including
uncommitted `feature/canopy-ui-reorganise` work.

## Side effects on cad3d

Only `cad3d/CLAUDE.md` is touched — to record that the long-term UI
direction aligns to Qt. No other cad3d files are modified by this work.
cad3d's own M1–M6 milestones remain on Tk per its existing spec until the
user explicitly redirects them.

## Open questions

None — all major decisions locked during brainstorm. Detailed per-milestone
decisions (file-by-file ordering, exact widget composition for each tab,
exact QSS palette) are deferred to each milestone's writing-plans pass.
