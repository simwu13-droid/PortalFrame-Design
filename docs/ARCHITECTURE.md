# Architecture — Portal Frame Generator

**Status:** Engineering reference
**Last updated:** 2026-05-22
**Companion:** [PRD.md](PRD.md) — what the product does. This document — how it is built.

---

## 1. Overview

The Portal Frame Generator is a **domain-driven Python package** (`portal_frame/`) with a strict separation between a UI-agnostic structural-engineering core and one or more interchangeable desktop UIs. The core takes frame parameters, builds a structural topology, runs analysis and code checks, and exports a SpaceGass model. UIs are thin: they collect input, call the core, and render results.

Two UIs exist against the same core:
- **`gui/`** — the mature Tkinter implementation (reference behaviour).
- **`gui_qt/`** — the in-progress PySide6 + PyVista/VTK port.

A UI swap MUST NOT change any computed result or exported file (PRD NFR-UI-1).

---

## 2. Architectural Principles

1. **Layered, one-directional dependencies.** UI → orchestration → {analysis, standards, io, solvers} → models. `models/` depends on nothing internal.
2. **`FrameTopology` is the universal intermediate representation.** Every downstream consumer (writers, solvers, renderers) takes a `FrameTopology`, never `PortalFrameGeometry` directly. A future 3D builder need only produce a `FrameTopology`.
3. **Pure functions for standards.** Every NZ-code calculation is a pure, side-effect-free, unit-tested function. No I/O, no UI.
4. **Engine-agnostic analysis.** Solvers implement a common ABC. SpaceGass is one solver (export-only); PyNite is another (in-app FEM).
5. **Dataclasses as contracts.** Layer boundaries are crossed with plain dataclasses (`AnalysisRequest`, `AnalysisOutput`, …), not ad-hoc dicts or UI objects.
6. **Thin UI, free-function helpers.** UI modules decompose into free functions `fn(canvas|app, …)`; public methods are thin delegates. This keeps UI files small and testable.
7. **Backward-compatible seams.** Root-level wrapper modules and legacy fields preserve compatibility as the package evolves.

---

## 3. Layered Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│  PRESENTATION                                                      │
│   gui/  (Tkinter)          gui_qt/  (PySide6 + PyVista/VTK)         │
│   cli.py  (headless)                                               │
└───────────────┬───────────────────────────┬──────────────────────┘
                │ collects input,           │
                │ renders results           │
┌───────────────▼───────────────────────────▼──────────────────────┐
│  ORCHESTRATION  (per UI: analysis_runner, diagram_controller,      │
│                  persistence, wind_generator)                      │
│   Builds AnalysisRequest, drives solver, post-processes,           │
│   marshals results back to the canvas.                             │
└───────────────┬───────────────────────────┬──────────────────────┘
                │                           │
   ┌────────────▼─────────┐   ┌─────────────▼──────────┐
   │  STANDARDS           │   │  SOLVERS               │
   │  NZ-code pure funcs  │   │  AnalysisSolver ABC    │
   │  wind / eq / combos  │   │  PyNite · SpaceGass    │
   │  cfs checks / opt    │   └─────────────┬──────────┘
   └────────────┬─────────┘                 │
   ┌────────────▼─────────┐   ┌─────────────▼──────────┐
   │  ANALYSIS            │   │  IO                    │
   │  combinations,       │   │  section library,      │
   │  envelopes, results  │   │  SpaceGass writer,     │
   │  station interp      │   │  config, reactions CSV │
   └────────────┬─────────┘   └─────────────┬──────────┘
                │                           │
┌───────────────▼───────────────────────────▼──────────────────────┐
│  MODELS  — pure dataclasses, no I/O, no standards logic            │
│   geometry · sections · loads · crane · supports · stiffeners      │
└────────────────────────────────────────────────────────────────────┘
```

Dependencies point **downward only**. `models/` is a leaf.

---

## 4. Layer Reference

### 4.1 `models/` — Domain data
Pure dataclasses. No I/O, no standards logic, no UI.

| Module | Responsibility |
|---|---|
| `geometry.py` | `Node`, `Member`, `FrameTopology`, `PortalFrameGeometry`, `CanopyConfig`. Topology builders (gable/mono) and the insertion passes for stiffener segments, crane brackets, and canopies. |
| `sections.py` | `CFS_Section` — a cold-formed section's geometric/material properties. |
| `loads.py` | `RafterZoneLoad`, `WindCase`, `CanopyWindLoad`, `EarthquakeInputs`, `LoadInput`. |
| `crane.py` | `CraneTransverseCombo`, `CraneInputs`. |
| `supports.py` | `SupportCondition` (per-base type + shared fixity %). |
| `stiffeners.py` | `StiffenerLayout` / segments; layout-length validation. |
| `validation.py` | Cross-field geometry/input validation. |

`PortalFrameGeometry.to_topology()` (and `to_topology_with_sections()`) is the single entry point that turns user parameters into a `FrameTopology`, applying — in order — stiffener splitting, crane-bracket insertion, and canopy attachment.

### 4.2 `standards/` — NZ code calculations
Pure functions. Each maps to cited AS/NZS clauses; each is independently unit-tested.

| Module | Responsibility |
|---|---|
| `wind_nzs1170_2.py` | Wind pressure tables, `leeward_cpe_lookup()`, `roof_cpe_zones()`, zone→rafter remapping. |
| `wind_synthesis.py` | Generation of the 8 standard wind cases. |
| `wind_canopy.py` | Canopy Cp,n from §B.4 Table B.9. |
| `combinations_nzs1170_0.py` | ULS/SLS combination generation; `LoadCombination` dataclass. |
| `earthquake_nzs1170_5.py` | Equivalent-static seismic: hazard/soil tables, `spectral_shape_factor()`, `calculate_earthquake_forces()`. |
| `cfs_span_table.py` | Loads the Formsteel span-table workbook; `phi_Nc/phi_Mbx/phi_Vy` lookups with linear interpolation. |
| `cfs_check.py` | AS/NZS 4600 member capacity checks (`check_member`, `check_all_members`). |
| `serviceability.py` | SLS apex-deflection and eave-drift checks. |
| `stiffener_optimiser.py` | Lightest-layout search (hybrid coordinate-descent + pruned verifier). |
| `utils.py` | Shared interpolation (`lerp`). |

### 4.3 `io/` — File I/O
The only layer that touches the filesystem (besides config persistence).

| Module | Responsibility |
|---|---|
| `section_library.py` | Parse SpaceGass `.slsc` XML libraries; normalise library name from filename. |
| `spacegass_writer.py` | `SpaceGassWriter` — emits the SpaceGass v14 text model. |
| `config.py` | `FrameConfig` JSON parsing + example-config generation. |
| `reactions_csv.py` | `write_reactions_csv()` — one row per (case, node). |

### 4.4 `solvers/` — Engine-agnostic analysis
| Module | Responsibility |
|---|---|
| `base.py` | `AnalysisSolver` ABC; `AnalysisRequest` / `AnalysisResults` contracts. |
| `pynite_solver.py` | In-app 2D FEM via PyNite; produces per-station M/V/N/δ. |
| `spacegass.py` | Export-only solver — analysis happens externally in SpaceGass. |

A solver implements `build_model(request)` → `solve()` → `export(path)`. New engines (e.g. OpenSees) drop in by implementing the ABC.

### 4.5 `analysis/` — Post-processing
Solver-agnostic. Turns raw per-case solver output into combos, envelopes, and checks.

| Module | Responsibility |
|---|---|
| `results.py` | `MemberStationResult`, `MemberResult`, `CaseResult`, `NodeResult`, `ReactionResult`, `EnvelopeEntry`, `MemberDesignCheck`, `SLSCheck`, `AnalysisOutput`. |
| `combinations.py` | `combine_case_results()` (linear superposition); `compute_envelopes`, `compute_envelope_curves` (ULS / SLS / SLS-Wind-Only). |
| `station_interp.py` | Linear interpolation of a `MemberStationResult` at an arbitrary position. |
| `section_usage.py` | Per-section mass/usage accounting (used by the optimiser). |

**Field-tuple pattern:** `combinations.py` declares `_STATION_FIELDS`, `_NODE_FIELDS`, `_REACTION_FIELDS`. Both superposition and envelope walks iterate these tuples via `getattr`/`setattr` — adding a field in one place propagates everywhere.

### 4.6 Presentation — `gui/` and `gui_qt/`
Both UIs follow the same shape; only the toolkit differs.

| Concern | `gui/` (Tk) | `gui_qt/` (Qt) |
|---|---|---|
| Main window / tab orchestration | `app.py` | `app.py` |
| Per-tab input widgets | `tabs/*.py` | `tabs/*.py` |
| Canvas / viewport | `preview.py` + `canvas/*` (tk.Canvas) | `canvas/frame_canvas.py` + `canvas/*` (PyVista/VTK) |
| Analysis orchestration | `analysis_runner.py` | `analysis_runner.py` |
| Diagram building | `diagram_controller.py` | (in `canvas/*`) |
| Save/load, recent files | `persistence.py` | `persistence.py` |
| Wind-case synthesis glue | `wind_generator.py` | (in `tabs/wind_tab.py`) |

**UI decomposition pattern:** canvas/tab logic lives in free functions — `fn(canvas, …)` or `fn(app, parent)`. Public methods are thin delegates. This keeps every UI file small (PRD NFR-QUAL-1) and the logic unit-testable without a running window.

The Qt canvas additionally uses **world-anchored overlay labels** (`world_label.py`): Qt widgets glued to 3D world coordinates, repositioned via a VTK render observer, and draggable. Force-diagram value labels, load-arrow `kN/m` labels, and dimension annotations all use this mechanism. Load-arrow code is split by responsibility across three modules: `load_arrows_geometry.py` (dataclasses, scale, vector maths), `load_arrows.py` (the `build_*` data builders), and `load_arrows_render.py` (PyVista renderers for arrows/baselines; `WorldAnchoredLabel` for text labels).

**Qt tab list (Frame → Gravity → Wind → Earthquake → Crane → Deflection → Combos).**
`gravity_tab.py` — dead/live load inputs. `deflection_limits_tab.py` — SLS limit ratios (apex, drift, canopy tip); canopy tip section hidden until a canopy is enabled.

### 4.7 Entry points
| File | Role |
|---|---|
| `cli.py` | Headless generation (`--config`, `--list-sections`, `--example-config`). |
| `run_gui.py` / `run_gui_qt.py` | Launch the Tk / Qt UI. |
| `portal_frame_generator.py`, `portal_frame_gui.py` (repo root) | Backward-compatible wrappers re-exporting package APIs. |

---

## 5. Key Data Structures

| Type | Layer | Role |
|---|---|---|
| `PortalFrameGeometry` | models | User geometry parameters; builds a topology. |
| `FrameTopology` | models | **Universal IR** — `{node_id: Node}`, `{member_id: Member}`, section assignments, canopy maps. All downstream code consumes this. |
| `LoadInput` | models | Unfactored loads: gravity, `WindCase[]`, `EarthquakeInputs`, `CraneInputs`. |
| `AnalysisRequest` | solvers | One bundle: topology + sections + supports + loads + geometry context. |
| `CaseResult` | analysis | All member/deflection/reaction results for one case or combo. |
| `AnalysisOutput` | analysis | Everything: per-case + per-combo results, envelopes, envelope curves, `MemberDesignCheck[]`, `SLSCheck[]`, combo descriptions. |

`FrameTopology` invariants worth knowing:
- Base nodes have `y == 0`; eave nodes are detected **geometrically** (a node joined by both a vertical and a non-vertical member) so detection survives stiffener splitting.
- Member `role` ∈ {`column`, `rafter`, `canopy`}; section assignment is via `section_id` → name map.
- Crane-bracket and stiffener insertion add nodes/members with IDs **outside** the original 1–5 range; consumers must not assume the hardcoded node numbering.

---

## 6. Core Data Flow

```
User parameters
   │
   ▼  PortalFrameGeometry.to_topology_with_sections()
FrameTopology  ──────────────────────────────────────────────┐
   │                                                          │
   │  standards/: wind_synthesis, earthquake, combinations     │
   ▼                                                          │
LoadInput (G, Q, W1–W8, E±, crane)                            │
   │                                                          │
   ▼  AnalysisRequest = topology + sections + supports + loads │
   │                                                          │
   ├── PyNiteSolver.build_model().solve()  → per-case results  │
   │        │                                                  │
   │        ▼  analysis/combinations.py                        │
   │   combine_case_results()  → factored combos               │
   │   compute_envelope_curves() → ULS/SLS/SLS-Wind envelopes  │
   │        │                                                  │
   │        ▼  standards/cfs_check, serviceability             │
   │   MemberDesignCheck[] , SLSCheck[]                         │
   │        │                                                  │
   │        ▼                                                  │
   │   AnalysisOutput ──────────────► UI canvas (diagrams,     │
   │                                  overlays, badges)        │
   │                                                          │
   └── SpaceGassSolver / SpaceGassWriter ◄────────────────────┘
            │
            ▼
       SpaceGass v14 .txt   +   reactions .csv
```

Two key properties:
- **Superposition:** factored combos are linear combinations of unfactored case results — the solver runs once per case, not once per combo. (Exception: partial base fixity changes stiffness, forcing a dual pinned/partial solver pass — see PRD FR-SUP-4.)
- **Envelopes** record both the extreme value and the **controlling combo** at every station.

---

## 7. Design Patterns

| Pattern | Where | Why |
|---|---|---|
| Universal IR | `FrameTopology` | One representation; any builder in, any consumer out. |
| Strategy / ABC | `AnalysisSolver` | Swap FEM engines without touching callers. |
| Pure-function core | `standards/` | Deterministic, testable, traceable to code clauses. |
| DTO at boundaries | `AnalysisRequest`, `AnalysisOutput` | Decouple layers; no UI types leak into the core. |
| Free-function decomposition | `gui*/canvas/`, `gui*/tabs/` | Small files, testable UI logic, thin public methods. |
| Field-tuple iteration | `combinations.py` | Add a result field once; superposition + envelope both pick it up. |
| Insertion passes | `geometry.py` | Stiffeners, crane brackets, canopies each transform the base topology in a documented order. |
| Backward-compatible wrappers | repo-root modules, legacy fields | Evolve the package without breaking existing callers. |

---

## 8. SpaceGass Export — Format Invariants (load-bearing)

These are non-negotiable for the export to open in SpaceGass v14.25:

- Version header MUST read `SPACE GASS Text File - Version 1420`.
- SECTIONS reference the library by name (`1,"63020S2","FS"`) — **never** inline properties (required for 3D section rendering).
- MEMBFORCES column order: `Case,Mem,Sl,Ax,Un,St,Fi,Xs,Xf,Ys,Yf,Zs,Zf` — grouped by axis (start/finish pairs), not by position.
- UNITS line lists all 11 categories; the acceleration unit MUST be `g's` (with apostrophe).
- NODELOADS keyword is `NODELOADS` (not `JOINTLOADS`), 9 columns ending in an integer `LoadCategory`.
- LOAD CASE GROUPS groups ULS (101+) and SLS (201+) with sub-groups.

Section-name mapping between SpaceGass library names and span-table names is a static dictionary (`LIBRARY_TO_SPANTABLE`); unmapped sections resolve to NO_DATA.

---

## 9. Cross-Cutting Concerns

### 9.1 Units & sign conventions
- Section XML is in **mm**; SpaceGass output is in **m**; UI shows mm.
- Analysis sign convention: **axial +ve = tension**, **moment +ve = sagging**.
- The **canvas** load-arrow convention is distinct from the solver convention: a positive `w_kn` draws an arrow tip **down** (gravity). PyNite/SpaceGass use negative FY for downward load — that sign MUST NOT be copied to the canvas.
- The deflection diagram reconstructs global displacement from member-local `(dx_local, dy_local)` via a rotation that guarantees curves meet at shared nodes — a load-bearing formula that must not be refactored casually.

### 9.2 Platform
- Windows; `python`, not `python3`.
- Console output stays within cp1252 (`mm2`, not `mm²`).
- Toolkit-specific quirks (tk colour formats, Qt focus/event handling) are isolated inside the respective `gui*/` package and never leak into the core.

### 9.3 Performance
- UI redraws are debounced; diagram scaling does a live curve-only redraw with a debounced full redraw.
- Heavy/optional imports (FEM engine, spreadsheet reader) are deferred off the startup path.
- VTK render cost scales with actor count — load arrows are merged into one actor per category.

---

## 10. Extension Points

| To add… | Do this |
|---|---|
| A new load type | Add a calc module in `standards/`, extend `models/loads.py` if new inputs. |
| A new solver | Implement `AnalysisSolver` in `solvers/`. |
| A new output format | Add a writer in `io/` (e.g. DXF, IFC). |
| A new section type | Extend `models/sections.py`. |
| A new capacity / SLS check | Add to `standards/cfs_check.py` or `serviceability.py`; wire into the orchestration layer. |
| A new UI tab | Add `build_X_tab(app, parent)` in `gui*/tabs/`; call from the main window. |
| A 3D frame | Add a builder that produces a `FrameTopology`; everything downstream is unchanged. |

---

## 11. Testing Strategy

- **Unit tests** (`tests/`) cover standards, models, I/O, the PyNite solver, CFS checks, serviceability, station interpolation, reactions CSV, and envelope reactions. The suite MUST pass before release.
- **Output verification:** SpaceGass exports must open cleanly in SpaceGass v14.25; package vs. wrapper output must be byte-identical.
- **GUI smoke test:** launch the UI, confirm the process is alive **and** stderr contains no traceback.
- Standards functions are tested directly against worked AS/NZS examples — the pure-function design makes this possible without any UI or solver.

---

## 12. Build & Packaging

- Packaged with PyInstaller (`build.spec`) into a single Windows executable.
- The SpaceGass section library and the CFS span-table workbook are bundled; at runtime the app prefers the local SpaceGass install path and falls back to the bundled copy (`sys._MEIPASS`).
- Unused heavy transitive dependencies are excluded from the build to keep the executable small.
- All dependencies are free for commercial use (MIT/BSD/Apache/LGPL-dynamic) — see PRD NFR-LIC-1.

---

## 13. UI Migration: Tkinter → Qt

The product is mid-migration from the Tkinter UI (`gui/`) to a PySide6 + PyVista/VTK UI (`gui_qt/`).

**Rationale.** PyVista/VTK provides a true 3D-capable viewport — the prerequisite for the planned integration with the `cad3d` 3D-modelling effort. Tkinter's `Canvas` is 2D-only and cannot support that direction.

**Status (2026-05-25).**
- Milestones **M0–M5 are tagged complete** (`qt-m0-complete` … `qt-m5-complete`): application skeleton, world-anchored-label spike, the Frame / Wind / Earthquake / Crane input tabs, and the canvas with force and deflection diagrams.
- **M6 — the feature-parity block** (base supports, load arrows, save/load, SpaceGass export, Combos tab, reactions CSV, stiffener segments) — is implemented and committed on `feature/qt-ui-foundation` (not yet tagged), followed by ongoing UI-polish, performance, and refactor work.
- **M7 — Canopy port** — implemented and committed on `feature/qt-ui-foundation` (`qt-m7-complete`).
- **M8 — Member Optimiser dialog port** — complete. New files:
  - `gui_qt/dialogs/optimiser_helpers.py` — pure `_related_to_base` / `_format_layout` helpers (no Qt)
  - `gui_qt/dialogs/optimiser_worker.py` — `OptimiserWorker(QObject)` running `find_lightest_layout` on a `QThread`
  - `gui_qt/dialogs/optimiser_dialog.py` — modal `QDialog` UI + Run/Accept/Cancel flow
  - `gui_qt/analysis_runner.py` — gained `build_optimiser_inputs` + extracted `_compose_geometry` shared with `build_request`
  - Wiring: `frame_tab.optimise_requested` signal → `app._open_optimiser` / `_apply_optimiser_result`
  - Effective-length fallback: `L_col = eave_height`, `L_raf = 1.5` (mirrors the Qt design-check path; no separate Le inputs in the Qt UI).
- **M8 closes the last feature-parity gap.** The Qt UI is now the full replacement for the Tk reference implementation.
- **M9 — UI redesign (Formsteel design system).** Re-skin and re-shell.
  New tokens (Steel-01..04 + White + Energy), brand fonts (Neue Haas
  Display Pro + PP Supply Sans bundled). New FS primitives library at
  `gui_qt/widgets/fs/`. New app shell at `gui_qt/shell/`: TopBar + Rail
  splitter + QStackedWidget (replaces QTabWidget) + post-analysis right
  rail + Analyse pinned to rail bottom. Floating HUD deleted; all chrome
  in `CanvasChrome` above the viewport. Member Mn badges with click +
  hover banner. Gable↔mono morph animation. Optimiser dialog re-skinned.
  No backend changes.
- **M8 polish pass (2026-05-25).** Post-M8 fixes hardening the Qt canvas and optimiser:
  - **Optimiser asymmetric-side fix.** `score_layout` / `_predict_mass` now share `_apply_layouts_to_geometry()` which builds a scaled `column_stiffeners_right` for mono-pitch and a scaled `rafter_stiffeners_right` for asymmetric gable. Without this, the un-laid-out side kept the user's base section, causing `NO_DATA` capacity checks when the base had no span-table entry (e.g. "50x1") and producing misleading "No passing layout" results.
  - **Envelope dual curves.** `draw_force_diagram` / `draw_deflection` accept a `series_tag` so envelope max + min curves get distinct actor names and don't overwrite each other in pyvista's named-actor cache. Both curves labelled.
  - **Section colours.** New `gui_qt/section_colors.py` — hash-based palette. Same name → same colour, different names rarely collide (fixes `63020S1` and `650180295S1` sharing green under the old suffix-based rule). Editor `SegmentBar` and canvas `frame_render` import the single helper.
  - **Auto-rerun analysis after optimiser accept.** `_apply_optimiser_result` stops the 350 ms frame-tab debounce timer and calls `_on_analyse` so force diagrams update without a manual Analyse click.
  - **HUD overlay polish.** Render-end observer on `plotter.render_window` (not interactor) + `hud.repaint()` keeps the overlay crisp during pan/zoom that crosses the HUD region.
  - CPU-cores default in the optimiser dialog raised to the machine maximum.
- **CanvasChrome toolbar reorg (2026-05-29).** Toolbar is now grouped toggle strips: load-case dropdown (far left) ─── `[Dims Node Mem]` │ `[L M V N R D SLS ULS]` │ `[Fit]` │ `[− Norm +]` │ `[Hide results ›]`. Generic `_ToggleGroup` replaces the old `_LayerGroup`/util `FsSegmented` (active = lighter-grey fill + whiter text). Adds **shear (V)** and **axial (N)** diagram toggles — previously only Moment/Deflection were exposed though `force_diagrams.draw_force_diagram` always supported V/N. `set_layers` now maps `shear→"V"`, `axial→"N"` into `active_diagram_types` (multi-select); SLS/ULS are mutually exclusive and route to `util_changed`. Public `CanvasChrome` API (`layers_changed`, `util_changed`, `layer_state()`, `util_mode()`) unchanged.

**Invariants held during the migration.**
- Both UIs share the entire core unchanged — only `gui/` and `gui_qt/` differ. The UI toolkit never changes a computed result or an exported file (PRD NFR-UI-1).
- The Qt canvas introduces two mechanisms with no Tk equivalent: world-anchored overlay labels (`world_label.py`) and merged-actor load-arrow rendering. Sign-convention and deflection-rotation formulae are **re-derived** for VTK's Y-up world space (vs Tk's Y-down screen space) — see §9.1.

**Recent structural changes in this migration phase.**
- `load_arrows` split by responsibility into three modules — see §4.6.
- Canvas performance: heavy/optional imports deferred; actor removal batched; diagram/load scaling does a live curve-only redraw with debounced full redraw; load arrows merged into one VTK actor per category.
- Canopy feature fully ported (M7): `CanopyInputs` widget, canopy geometry inputs in Frame tab, Wind-tab Canopy sub-tab wired from Frame tab, canvas tint/leader-dimensions/load-arrows/SLS-badge, persistence round-trip.
- **Gravity tab** (`gravity_tab.py`) extracted from Frame tab for dead/live loads.
- **Deflection Limits tab** (`deflection_limits_tab.py`) added: user-editable SLS ratios for apex deflection, eave drift, and canopy tip; canopy section conditional on canopy state.
- Load-arrow `kN/m` labels switched from VTK `add_point_labels` to `WorldAnchoredLabel` — now draggable like force-diagram labels.
- Frame tab and Wind tab Canopy sub-tab wrapped in `QScrollArea` for scroll on small screens.

## 14. Known Architectural Debt

- Two UI implementations coexist during the migration; they share the core but duplicate orchestration glue (`analysis_runner`, `persistence`, …). This duplication is resolved when `gui/` is retired.
- Legacy fields retained for backward compatibility: `PortalFrameGeometry.apex_position_pct`, `CanopyConfig.wind_mode` / `manual_cpn_*`.
- The data model is 3D-labelled (`Node.z`, `WindCase.direction` / `envelope`) but only the 2D path is exercised today.