# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

A SpaceGass 2D portal frame generator for Formsteel (NZ structural engineering). It reads custom cold-formed steel (CFS) sections from SpaceGass XML library files and outputs SpaceGass v14 text files with NZ load combinations per AS/NZS 1170.0:2002 (including Amendments 1-5).

## Source of Truth

`docs/PRD.md` (Product Requirements Document) and `docs/ARCHITECTURE.md` are the
canonical specification for this project. All work must reflect them. When a
change diverges from or extends them, update the docs in the same effort —
new functional requirements get `FR-*` IDs in PRD.md; architectural or layer
changes update ARCHITECTURE.md. Flag any request that conflicts with these
documents rather than silently diverging.

The UI has migrated from Tkinter (`gui/`, FROZEN reference) to Qt
(`gui_qt/`, PySide6 + PyVista/VTK, active target). M7 (canopy port) is
complete and tagged `qt-m7-complete`. M8 (Member Optimiser dialog port) is
complete — Qt UI now has full feature parity with Tk. Qt tab order:
Frame · Gravity · Wind · Earthquake · Crane · Deflection · Combos.
See ARCHITECTURE.md §13 for full migration status.

> **⚠️ TK DELETION REMINDER (2026-08-25):** The Tkinter UI (`portal_frame/gui/`,
> `portal_frame/run_gui.py`, `portal_frame_gui.py`) was frozen on 2026-05-25 as
> a 3-month read-only reference. **On or after 2026-08-25, remind the user that
> Tk is scheduled for deletion** — extract the pure-logic modules still imported
> by tests (`gui.diagram_controller.synthesise_envelope_reactions`,
> `gui.stiffener_editor_logic`, `gui.widgets._filter_substring`) into proper
> homes under `analysis/` / helpers, delete `portal_frame/gui/`, delete the
> Tk entry points, drop `tests/test_preview.py`, and resolve
> ARCHITECTURE.md §14 dual-UI debt item. Do NOT edit code in `gui/` during the
> freeze — if you catch yourself about to, redirect to `gui_qt/` instead.

## Commands

```bash
# Run the GUI
python -m portal_frame.run_gui
python portal_frame_gui.py              # backward-compatible wrapper

# CLI usage
python -m portal_frame.cli --list-sections          # Show available CFS sections
python -m portal_frame.cli --config my_frame.json   # Generate from config
python -m portal_frame.cli --example-config          # Write example JSON config
python -m portal_frame.cli                           # Run with built-in defaults
python portal_frame_generator.py ...                 # backward-compatible wrapper

# Run tests
python -m pytest tests/ -v
```

## Architecture

Domain-driven Python package with separated concerns:

```
portal_frame/
  models/          Pure dataclasses — no I/O, no standards logic
    geometry.py      Node, Member, FrameTopology, PortalFrameGeometry
    sections.py      CFS_Section
    loads.py         RafterZoneLoad, WindCase, EarthquakeInputs, CraneInputs, LoadInput
    crane.py         CraneTransverseCombo, CraneInputs
    supports.py      SupportCondition
  standards/       NZ code calculations — pure functions, no I/O
    utils.py         lerp() shared interpolation
    wind_nzs1170_2.py           Wind pressure tables & 8-case generation
    combinations_nzs1170_0.py   ULS/SLS load combinations + LoadCombination dataclass
    earthquake_nzs1170_5.py     NZS 1170.5:2004 equivalent static method
    cfs_span_table.py           Formsteel span table loader (CFS_Span_Table.xlsx)
    cfs_check.py                AS/NZS 4600 ULS member capacity checks
    serviceability.py           SLS apex deflection + eave drift checks
    stiffener_optimiser.py      Hybrid decoupled + pruned-coupled lightest-layout search
  io/              File I/O — reading and writing
    section_library.py   XML library parsing (find, parse, load, get)
    spacegass_writer.py  SpaceGass v14 text output (SpaceGassWriter class)
    config.py            JSON config parsing (FrameConfig dataclass) + example generation
  solvers/         Engine-agnostic analysis interface
    base.py          AnalysisSolver ABC, AnalysisRequest, AnalysisResults
    spacegass.py     SpaceGassSolver (export-only, analysis done externally)
    pynite_solver.py PyNiteSolver — in-app FEM, per-station M/V/N/dy_local/dx_local
  analysis/        Post-processing and combinations (solver-agnostic)
    results.py        MemberStationResult, MemberResult, CaseResult, AnalysisOutput, MemberDesignCheck, SLSCheck
    combinations.py   combine_case_results() (linear superposition), compute_envelopes, compute_envelope_curves (ULS, SLS, SLS Wind Only)
    station_interp.py interpolate_station(stations, x_query) — linear interp of MemberStationResult at arbitrary position
  io/              File I/O — reading and writing
    section_library.py   XML library parsing (find, parse, load, get)
    spacegass_writer.py  SpaceGass v14 text output (SpaceGassWriter class)
    config.py            JSON config parsing (FrameConfig dataclass) + example generation
    reactions_csv.py     write_reactions_csv(path, analysis_output) — one row per (case, node) CSV export
  gui/             Tkinter desktop GUI
    theme.py         COLORS, FONT constants
    widgets.py       LabeledEntry, LabeledCombo
    member_popout.py MemberPopout(tk.Toplevel) — per-member M/V/N/δ chart + POI table + hover tracker; opened on double-click
    dialogs/
      __init__.py      Re-exports WindSurfacePanel — no caller changes needed
      helpers.py       styled_entry() shared widget factory (avoids circular imports)
      wall_builders.py build_walls_page, add_wall_row (free functions, panel as first arg)
      roof_builders.py build_roof_page, rebuild_roof_table, build_roof_header_row, build_roof_crosswind_per_rafter, build_roof_transverse
      wind_surface_panel.py WindSurfacePanel class — state, event handlers, recalc, public API (populate, get_surface_data)
      optimiser_dialog.py    OptimiserDialog — modal Member Optimization dialog (per-member Optimise checkboxes, section family, per-member max-segments, snap, CPU cores, solver mode, live elapsed timer, layout preview, Accept/Cancel)
    preview.py       (~240 lines) FramePreview shell — composes canvas/* modules; double-click dispatches to member_dblclick_handler
    app.py           (~440 lines) PortalFrameApp main window, tab orchestration; EXPORT REACTIONS button; _open_member_popout
    wind_generator.py  _auto_generate_wind_cases, _synthesize_wind_cases
    persistence.py     _collect_config, _apply_config, recent files, auto-restore
    analysis_runner.py _generate, _analyse, _run_design_checks, _bucket_*; export_reactions(app)
    diagram_controller.py _update_preview, _draw_preview, _build_diagram_data; synthesise_envelope_reactions(); synthesise_envelope_reactions_minmax(); "Reactions" → scale key "R"
    tabs/
      frame_tab.py     build_frame_tab + geometry/section handlers
      wind_tab.py      build_wind_tab + wind-case select
      earthquake_tab.py build_earthquake_tab + eq handlers
      crane_tab.py     build_crane_tab + add/remove Hc rows
      combos_tab.py    build_combos_tab
    canvas/
      interaction.py   pan, wheel zoom, zoom-extents, key press/release, tooltip; SCALE_KEYMAP includes "r"→"R"
      labels.py        make_draggable, drag_*, create_label, resolve_overlaps
      hud.py           draw_hud, draw_axis_indicator
      frame_render.py  update_frame, fit_to_window; defines DIAGRAM_COLORS, DIAGRAM_UNITS; tags member lines with "member_{mid}"; ULS/SLS overlay via _line() closure; draggable ULS util labels + SLS badges
      diagrams.py      draw_force_diagram, _draw_deflection_diagram; imports DIAGRAM_COLORS from frame_render
      loads.py         draw_loads, _draw_udl_segment (UDL arrows + point load arrows)
      reactions.py     draw_reactions(canvas, payload) — single case or envelope (reactions_max/reactions_min); REACTION_COLOR "#98c379" (max), REACTION_COLOR_MIN "#e5c07b" (min)
  cli.py           CLI entry point
  run_gui.py       GUI entry point
tests/             244 unit tests (standards, models, output, crane, PyNite solver, CFS checks incl. shear, serviceability, station_interp, reactions_csv, envelope_reactions)
docs/
  CFS_Span_Table.xlsx  Formsteel span table (P kN, Mx kNm, Vy kN sheets; 1m–25m for P/Mx, no L for Vy)
```

**Backward-compatible wrappers** (root level):
- `portal_frame_generator.py` — re-exports all backend classes/functions, wraps `PortalFrameGenerator` around `SpaceGassWriter`
- `portal_frame_gui.py` — imports and launches `PortalFrameApp`

### Key Design Patterns

- **FrameTopology** is the universal intermediate representation. Everything downstream (writers, solvers, preview) consumes `FrameTopology`, never `PortalFrameGeometry` directly. A future 3D builder just produces a `FrameTopology`.
- **AnalysisSolver ABC** with `AnalysisRequest`/`AnalysisResults`. SpaceGass is one solver (export-only). Future integrated solvers (PyNite, OpenSees) implement the same interface.
- **Library name normalization** (`LIBRARY_SG14_SECTION_FS.slsc` -> `"FS"`) happens at parse time in `io/section_library.py`, stored in `CFS_Section.library_name`.
- **LoadCombination** dataclass lives in `standards/combinations_nzs1170_0.py` (output of standards logic, not raw input data).
- **Canvas extraction pattern** — `gui/canvas/` helpers are free functions `fn(canvas, ...)`. Public methods on `FramePreview` are thin delegates; private helpers have no stub (callers moved with them). Tab builders follow the same pattern with `fn(app, parent)`.

### Adding New Features

| Feature | Where to add |
|---------|-------------|
| New load type (earthquake) | `standards/earthquake_nzs1170_5.py` + `models/loads.py` (if new inputs) |
| New GUI tab | Add `build_X_tab(app, parent)` in `gui/tabs/X_tab.py`; call from `app.py:_build_ui()` |
| New solver | `solvers/new_solver.py` implementing `AnalysisSolver` |
| New output format | `io/new_writer.py` (e.g., DXF, IFC) |
| New section type | `models/sections.py` |
| New capacity check | Add lookup in `standards/cfs_span_table.py`, add check in `standards/cfs_check.py` |
| New SLS metric | Add check function in `standards/serviceability.py`, wire in `gui/analysis_runner.py::_run_design_checks()` |
| New span table section | Add entry to `LIBRARY_TO_SPANTABLE` dict in `cfs_span_table.py` |
| New optimiser scoring criterion | Extend `score_layout()` checks in `standards/stiffener_optimiser.py` (currently ULS + SLS apex + SLS drift) |

## Qt Design System (FS primitives)

The Qt UI is built from a tokenised primitive library at
`portal_frame/gui_qt/widgets/fs/`. Every feature widget composes from
these — do NOT style fields/buttons inline. If a variant is missing,
extend the primitive, don't fork inline.

Primitives:
- `FsField` — labelled numeric input (label · QLineEdit · unit)
- `FsSelect` — custom dropdown (not QComboBox)
- `FsSegmented` — contiguous button group; active = white bg
- `FsCheck`, `FsRadio` — custom 14px boxes; energy only if critical
- `FsPill`, `FsNum` — display
- `FsBtnPrimary` (energy bg, RATIONED) / `FsBtnGhost`
- `FsEyebrow`, `FsSection` — uppercase label + hairline-separated body

Tokens are in `gui_qt/widgets/fs/tokens.py` (re-exports from theme.py).

App shell at `portal_frame/gui_qt/shell/`:
- `TopBar` — logo + horizontal tabs + status pill (no QTabWidget)
- `RailSplitter` — resizable left rail (280–560px), persisted in QSettings
- `CanvasChrome` — load case + layers + util seg + results toggle (no HUD)
- `ResultsRail` — post-analysis envelope pills + design check rows + SLS rows
- `MemberBanner`, `EmptyState`, `StatusBadge` — overlays

The floating HUD (`canvas/hud.py`) is GONE. All chrome is now in
`shell/canvas_chrome.py`. The VTK `render_window.EndEvent` repaint
defence is no longer needed.

Energy `#00F093` is RATIONED — primary CTA, PASS state, focus halo only.
Never use it as a generic active colour.

## Critical Domain Knowledge

### SpaceGass Text File Format
- Version line must be `SPACE GASS Text File - Version 1420`
- SECTIONS must reference the library by name (e.g., `1,"63020S2","FS"`) — NOT inline property definitions. This is required for 3D section rendering in SpaceGass.
- MEMBFORCES column order: `Case,Mem,Sl,Ax,Un,St,Fi,Xs,Xf,Ys,Yf,Zs,Zf` — values grouped by axis direction (start,finish pairs), NOT by position.
- UNITS line requires ALL 11 categories. ACC unit must be `g's` (with apostrophe), NOT `g` or `m/sec^2`. See spacegass.com/manual for valid values.
- LOAD CASE GROUPS section groups ULS (101+) and SLS (201+) with sub-groups (ULS-GQ, ULS-Wind, ULS-EQ, SLS-Wind, SLS-EQ, SLS-Wind Only)

### Section Libraries
- Primary library: `C:\ProgramData\SPACE GASS\Custom Libraries\LIBRARY_SG14_SECTION_FS.slsc` (Formsteel "FS" library)
- XML format with Groups > Group > Sections > Section > SectionProperties
- Library name for SECTIONS block is extracted from filename at parse time in `io/section_library.py`
- Section properties in XML are in mm units; converted to m for SpaceGass output.

### NZ Loading Standard
- AS/NZS 1170.0:2002 Clause 4.2.2 (ULS) and Clause 4.3 (SLS)
- Table 4.1 roof factors: psi_s=0.7, psi_l=0.0, psi_c=0.0
- ULS combos: 1.35G, 1.2G+1.5Q, 1.2G+Wu, 0.9G+Wu (per wind case)
- SLS combos: G+0.7Q, G, G+Ws (per wind case)
- Companion Q drops out of wind combinations because psi_c=0.0 for roofs
- **Combo naming**: ULS-1, ULS-2, ... (sequential); SLS-1, SLS-2, ... (sequential)
- **Combo numbering in output**: ULS combos start at case 101; SLS combos start at case 201

### Canvas Load Arrow Sign Convention (CRITICAL — do not confuse with solver signs)
The `draw_loads()` function in `gui/canvas/loads.py` uses a DIFFERENT sign convention from PyNite/SpaceGass:
- **`direction="global_y"` with `w_kn > 0` → arrow points DOWN (gravity direction)** ← use this for dead/live loads
- **`direction="global_y"` with `w_kn < 0` → arrow points UP** ← use this for uplift
- PyNite and SpaceGass use **negative FY** for downward loads. Never copy that sign to canvas w_kn.
- Correct pattern for gravity loads: `{"w_kn": dead_load_roof * bay, "direction": "global_y"}` (positive, no negation)
- Wind canopy pressures (Cp,n): positive = downward, negative = uplift — sign maps correctly to canvas.

### Wind Loads Convention
- Input pressures are net (kPa), sign convention: +ve = pressure into surface
- Wall loads applied as global-X forces; rafter loads applied as local-Y (normal to surface)

### Wind Pressure Implementation (NZS 1170.2:2021)
- Cfig = Cp,e * Kc,e - Cp,i * Kc,i (Eq 5.2(1) & 5.2(2)); Wu = Cfig * qu
- 8 wind cases: W1-W4 crosswind (theta=0/180 x uplift/downward), W5-W8 transverse (theta=90/270 x uplift/downward)
- Crosswind (W1-W4): roof zones from Table 5.3(A) vary ACROSS the span — must split at ridge into L/R rafter zones with remapped 0-100% percentages
- Transverse (W5-W8): roof zones vary along BUILDING LENGTH (ridge direction), NOT across the span — 2D frame sees UNIFORM roof pressure. Uses Table 5.3(A) with h/d where **d = building length** (`app.building_depth`), NOT the span; only the zones that fit within the building length apply, and the worst of those is used (a frame can sit anywhere along the length; a short building never reaches the far low-suction zones). NOT Table 5.3(B)/(C) — those are upwind/downwind slopes, crosswind-only. `WindSurfacePanel`'s transverse roof table displays these depth-clipped 5.3(A) zones; a per-case h/d hint sits under the case title (crosswind hint uses d = span).
- Leeward Cp,e is NOT hardcoded — looked up from Table 5.2(B) by d/b ratio and roof pitch
- Cp,i differs by envelope: +0.2 (max uplift), -0.3 (max downward) per Table 5.1(A)
- Key functions in `standards/wind_nzs1170_2.py`: `leeward_cpe_lookup()`, `roof_cpe_zones()`, `_split_zones_to_rafters()`, `generate_standard_wind_cases()`

## Platform Notes
- Windows environment; use `python` not `python3`
- Console output must avoid Unicode superscript characters (mm2 not mm², mm4 not mm⁴) due to cp1252 encoding
- tkinter does not support alpha hex colors (e.g., `#ffffffaa` is invalid; use 6-digit hex only)
- tkinter `pack()` does not accept `sticky` — that's a `grid()` option. Don't mix layout manager kwargs.
- tkinter `winfo_width()` / `winfo_height()` return `1` (not `0`) before a window is laid out — `1 or 780` evaluates to `1` (truthy). Use `> 10` as the guard. Defer the first draw with `self.after_idle(callback)`.
- `tk.Toplevel` windows need `self.transient(parent)` to stay above the main window on Windows — `FramePreview`'s `<Enter>` binding calls `focus_set()` which raises the main window above any unrelated Toplevel.
- `canvas.find_closest()` returns only the topmost item — force diagram overlays sit above member lines. Use `canvas.find_overlapping(x-r, y-r, x+r, y+r)` and iterate all items to find `member_{mid}` tags.
- SpaceGass can be automated via CLI with the `-s` flag for scripting.

## Roof Types & Geometry
- **Gable roof**: Dual pitch inputs (alpha1, alpha2). Apex X derived from pitches: `span * tan(a2) / (tan(a1) + tan(a2))`. 5 nodes, 4 members.
- **Mono-roof**: Single pitch, no ridge node. 4 nodes, 3 members.
- Pitch warnings: <3 deg (ponding risk), >30 deg (unusually steep)
- `roof_pitch_2` field on `PortalFrameGeometry`; legacy `apex_position_pct` still supported for backward compat

## Canopy Configuration & Wind Coefficients

**`CanopyConfig`** fields: `enabled`, `attach_height`, `projection`, `pitch_deg`, `section_name`, `le_factor`. The `wind_mode`/`manual_cpn_*` fields on `CanopyConfig` are legacy — wind coefficients are now driven entirely by the Canopy sub-tab table in the GUI.

**Canopy wind tab** (`gui/tabs/wind_tab.py`): The "Canopy" sub-tab lives inside `WindSurfacePanel` (added via `add_sub_tab("Canopy")`). It shows per-side:
- `hc` / `wc` / `h (avg)` display labels and `hc/h`, `hc/wc` ratios
- A `Surface | Ka | Cp,n | pnet` table with 3 rows: W1,W3 uplift / W2,W4 down / W5-W8 parallel
- Cp,n values are auto-generated from `attached_canopy_cpn()` (NZS §B.4 Table B.9) via `auto_generate_canopy_coeffs(app)` and can be overridden by the user

**Parameter linkage chain** (CRITICAL — must be maintained):
- `wc` entry lives in Frame tab geometry under each canopy side (`app._canopy_wc_vars[side]` = `wc_w.var`)
- `h` = mean roof height = `(eave_height + ridge_height) / 2` (NOT just eave height)
- When wc or any canopy geometry changes → `_on_frame_change` → `refresh_wind_geometry` → `auto_generate_canopy_coeffs(force=False)` → refreshes Cp,n table AND calls all `app._canopy_ratio_refreshers` to update the hc/wc/h display labels
- `app._canopy_ratio_refreshers = {side: fn}` — registered in `wind_tab._build_canopy_table`, called from `auto_generate_canopy_coeffs` and `_on_canopy_toggle_with_tab`
- The Canopy tab button is hidden when no canopy is enabled; `_on_canopy_toggle_with_tab` in `wind_tab.py` wraps `app._on_canopy_toggle` (set by `frame_tab.py`) to add tab visibility + ratio refresh

**Canvas dimensions**: Canopy dims drawn in `frame_render.py` DIM block using `_canopy_leader_dim(spine_ax, spine_ay, spine_bx, spine_by, anchor_a, anchor_b, ...)` helper. Each dimension has three pieces:
- Arrow line (between the two spine endpoints) — drag partner of the label
- Two extension lines (one per side) — connect the fixed geometry anchors to the dim line endpoints, stretching dynamically during drag so the user can always see what's being measured
- Draggable label

Both the arrow line and label move together via `canvas._label_partners[text_id].append(line_id)`. Extension lines are NOT partners — their geometry end stays fixed and their dim-side end is updated by an additional `<B1-Motion>` handler that reads `canvas.coords(line_id)` and re-stretches the extension lines. The stored offset in `canvas._label_offsets[key]` is applied to both the arrow line and label on each redraw, so the dimension keeps its dragged position across pan/zoom/case changes. Extension lines are recomputed from anchors → (offset spine endpoints) on each redraw. Clicking the arrow line itself also starts a drag. Geometry (pitch_deg, projection) is passed through `geom["canopies"][side]` dict in `diagram_controller.draw_preview()`.

**Validation**: `_make_tip_updater` in `frame_tab.py` accepts `eave_w` parameter and shows a red error when `attach_height > eave_height`. Eave height changes also trigger this check via `app.eave.var.trace_add("write", _update_tip)`.

## Base Supports

Three options per base: **Pinned**, **Fixed**, **Partial**. Partial models a rotational spring about the in-plane axis using the linear fixity-factor convention `kθ = α · 4EI/L` (α = user %, E = 200 GPa, Iz from column section, L = eave/knee height). SpaceGass export stays pinned regardless; a header comment notes the fixity (and whether it applies to SLS only or ULS+SLS) when partial is active. Single shared `fixity_percent` on `SupportCondition` applies wherever either side is `"partial"`. Solver logic in `PyNiteSolver._apply_support()` + `_compute_partial_ktheta()`.

**`sls_partial_only` flag (default True)**: when set, the PyNite solver runs each unfactored case twice — once with bases forced to pinned (used for ULS combos + `AnalysisOutput.case_results`) and once with the partial springs active (used for SLS combos). Rotational springs change the stiffness matrix, so pinned-ULS and partial-SLS results cannot be superposed from a single model run — hence the dual-stiffness pass. When unticked, partial fixity applies to both ULS and SLS (single-pass, original behaviour). The toggle only takes effect when at least one base is `"partial"`.

## Earthquake Loading (NZS 1170.5:2004)

**Status: IMPLEMENTED** — equivalent static method, forces lumped at knee nodes.

### Implementation
- `standards/earthquake_nzs1170_5.py`: `NZ_HAZARD_FACTORS` (full 129-location Table 3.3, Amdt 1 Sep 2016), `NZ_FAULT_DISTANCES` (display-only D(km) dict for near-fault info, strings like `"<=2"` / `"2-6"`), `_CH_TABLE` (5 soil classes), `spectral_shape_factor()`, `calculate_earthquake_forces()`. GUI shows the D value under the location dropdown as a hint for setting N(T,D) manually; the seismic calc pipeline does not auto-compute N(T,D) — the engineer enters it.
- `_CH_TABLE` uses NON-BRACKETED values from Table 3.1 (equivalent static method). Bracketed values are for modal response spectrum only. Classes B-E plateau at the non-bracketed value for T=0 to ~0.3-0.6s.
- `standards/combinations_nzs1170_0.py`: `eq_case_names` param on `build_combinations()` adds `1.0G + E+/E-` (ULS) and `G + E(s)` (SLS)
- `io/spacegass_writer.py`: NODELOADS section with `Case,Node,FX,FY,FZ,MX,MY,MZ,LoadCategory` (9 columns, verified in SpaceGass v14.25)
- GUI Earthquake tab: enable/disable, location dropdown (auto-fills Z), soil class, ductility presets, live calculated values
- Seismic weight (Wt): top-half tributary only (full roof SDL + half wall SDL + half column SW + full rafter SW + extra mass)

### Key NZS 1170.5:2004 formulas
```
V = Cd(T1) * Wt
Cd(T1) = Ch(T1) * Z * R * N(T,D) * Sp / k_mu
k_mu: if T1 >= 0.7s -> k_mu = mu; if T1 < 0.7s -> k_mu = (mu-1)*T1/0.7 + 1
T1 = 1.25 * 0.085 * h_n^0.75  (steel MRF, Clause 4.1.2.1)
Floor: Cd(T1) >= max(0.03, Z*R*0.02)
EQ ULS combo factor on G = 1.0 (not 1.2); Q drops out (psi_c=0 for roofs)
SLS: Cd_sls = Ch(T1) * Z * R_sls * N * Sp_sls / k_mu_sls  (Sp_sls=0.7 per Cl 4.4.4, k_mu_sls=1.0)
Forces split equally to eave nodes: F_node = V/2
```

### SpaceGass Node Loads Format
- Keyword: `NODELOADS` (NOT `JOINTLOADS`)
- 9 columns: `Case,Node,FX,FY,FZ,MX,MY,MZ,LoadCategory`
- LoadCategory is an integer (e.g. `1`), NOT empty

## CFS Member Design Check (AS/NZS 4600)

**Status: IMPLEMENTED** — ULS bending, axial, shear, combined via Formsteel span table lookup.

### Implementation
- `standards/cfs_span_table.py`: loads `docs/CFS_Span_Table.xlsx` (3 sheets: P kN, Mx kNm, Vy kN), provides `phi_Nc(library_name, L_m)`, `phi_Mbx(library_name, L_m)` (linear interpolation between integer-meter columns, clamped 1m–25m), and `phi_Vy(library_name)` (single value per section, no L dependence)
- `standards/cfs_check.py`: `check_member()` (single member), `check_all_members()` (full topology), `phi_Nt()` (tension)
- `analysis/results.py`: `MemberDesignCheck` dataclass on `AnalysisOutput.design_checks`
- GUI: Frame tab inputs for `col_Le` and `raf_Le` (effective lengths), results panel shows per-member utilisation with FAIL/PASS/NO_DATA colouring, HUD `[ULS]` toggle button with colour-coded member overlay and draggable boxed midpoint labels showing `util\ncombo_name`

### Section Name Mapping
SpaceGass library names differ from span table names. Static mapping in `LIBRARY_TO_SPANTABLE`:
```
63020N -> G550 63020N        63020S1 -> G550 63020NS1
63020S2 -> G550 63020NS2     50020 -> G550 50020
270115 -> G550 270115        650180295S2 -> Superspan 650x180x2.95 2S
```
The 63020 family uses convention: N = nested base, S1/S2 = stiffener variant. Sections without entries (100x1, 27075, etc.) return `None` -> `NO_DATA` status.

### Key Formulas
Three interaction checks per member, each evaluated across every ULS combo (paired N*/M*/V* from the same combo):
```
Tension:         phi_Nt = 0.85 * kt * An * fu  (kt=1, An=Ag, fu=550 MPa for G550)
Axial util:      max(|N*c|/phi_Nc, N*t/phi_Nt)
Cl 3.5.1 (N+M):  util_combined = N*/phi_N + M*/phi_Mbx  <= 1.0
Cl 3.3.5 (M+V):  util_mv = (M*/phi_Ms)^2 + (V*/phi_Vy)^2  <= 1.0
                 phi_Ms approximated as phi_Mbx at PHI_MS_LENGTH=1.0 m (section capacity)
Shear alone:     util_shear = V*/phi_Vy  <= 1.0
```
PASS if (Cl 3.5.1 <= 1.0) AND (Cl 3.3.5 <= 1.0) AND (shear <= 1.0). All three checks are independent.
`MemberDesignCheck` fields: `util_combined` (Cl 3.5.1), `util_mv` (Cl 3.3.5), `util_shear`, `phi_Ms`, `controlling_combo_n`, `controlling_combo_v`, `controlling_combo_mv`.
Moment amplification factor αn (Cl 3.5.1) intentionally omitted — conservative approach adequate for typical NZ portal frames.

### Canvas Overlay
HUD `[ULS]` button toggles per-member colour overlay (green <= 0.85, amber <= 1.0, red > 1.0, grey = NO_DATA). Member stroke colour reflects `max(util_combined, util_shear)` so shear-dominated failures show red. Each member gets a draggable boxed label showing `util\nULS-X` where the displayed util is whichever dominates (`Σ=...` when combined leads, `V/φV=...` when shear leads), and ULS-X is the corresponding controlling combo. Mutually exclusive with SLS overlay.

## Serviceability Checks (SLS)

**Status: IMPLEMENTED** — apex vertical deflection + eave horizontal drift, each split into wind and earthquake categories.

### Implementation
- `standards/serviceability.py`: `check_apex_deflection()` and `check_eave_drift()` — pure functions, span derived from topology via `_topology_span_m()` to avoid input-staleness
- `analysis/results.py`: `SLSCheck` dataclass on `AnalysisOutput.sls_checks`
- `AnalysisOutput.combo_descriptions: dict[str, str]` — maps combo name (e.g. `"ULS-1"`) → human-readable description (e.g. `"1.35G"`); use for display strings in dropdowns
- `analysis/combinations.py`: `compute_envelope_curves()` now also builds `sls_wind_only_envelope_curves` filtered by description substring `"wind only"`
- GUI: Frame tab inputs for apex limits (span/X for wind and EQ) and drift limits (h/X for wind and EQ), results panel shows grouped rows, HUD `[SLS]` toggle button with rafter colour overlay and draggable apex + drift badges

### SLS Metrics
- **Apex vertical deflection** (`apex_dy`): worst |dy| at the highest-y topology node, reference = span, symbol = L
- **Eave horizontal drift** (`drift`): worst |dx| across all eave nodes (nodes connected to both a column and a rafter), reference = eave height, symbol = h
- Default limits: apex L/180 (wind), L/360 (EQ); drift h/150 (wind), h/300 (EQ)

### Combo Classification
SLS combos classified by description substring: `"E+"` or `"E-"` in description -> earthquake, everything else -> wind (includes G, G+0.7Q, G+W*(s), W*(s) wind only)

### Canvas Badges
Each badge shows ALL categories for its metric (both wind and eq rows visible). Badge text shows the **actual deformation ratio** the frame reached (e.g. `L/293`), NOT the design limit. Colour reflects worst-util pass/fail. Both apex and drift badges are draggable (text + background rect move as a unit via `_label_partners` mechanism).

### SLS Wind Only Envelope
Separate envelope group (`sls_wind_only_envelope_curves`) containing only the `W*(s) wind only` SLS combos (no dead/live). Available in the diagram dropdown as "SLS Wind Only Envelope".

### Dataclass field names (SLSCheck)
- `metric`: `"apex_dy"` | `"drift"`
- `deflection_mm`: signed value at the measured node (mm)
- `limit_mm`: absolute limit = reference_length * 1000 / ratio
- `ratio`: user's design limit (the X in L/X or h/X)
- `actual_ratio`: what the frame actually deformed to (reference_length / |deflection|, capped at 9999)
- `reference_symbol`: `"L"` for span, `"h"` for column height

## Member Sections & Stiffener Layout Optimiser

### MEMBER SECTIONS panel (`gui/tabs/frame_tab.py`)
The Frame tab's section UI is unified under one **MEMBER SECTIONS** header:
- Top toggle **"Member varies along beam"** (state var still named `app.stiffeners_enabled` for backward compat). OFF → each member shows a single `LabeledCombo` base-section picker. ON → the combos hide and the per-member `StiffenerEditor` widgets (segment bar canvas + From/To/Section table + "Show all sections" checkbox + base-section combo + drag handles) take over.
- Order is **Rafter then Column** (matching the redesign mockup). `_on_stiffeners_enabled_change` re-packs combos/editors `before=app.sec_info` so insertion order stays correct.
- A single **"Member Optimization"** button (`app._suggest_wrap`) is always visible regardless of toggle state.
- `app._stiffener_body` is now a vestigial empty Frame kept only because some code checks `hasattr(app, "_stiffener_body")`.

**Status: IMPLEMENTED** — the **Member Optimization** button opens a modal dialog that searches for the lightest passing layout. Per-member checkboxes (`Optimise: [ ] Column [ ] Rafter`) pick which sides to optimise; an unchecked side is held at its current layout. Max-segments is configurable per member. When **"Member varies along beam"** is OFF, the dialog receives `allow_splits=False` → segment selectors are forced to 1 and disabled, so the optimiser only considers uniform single-section layouts and a winning result is applied straight to the base combo via `_apply_single_section` (multi-segment results are ignored in that mode).

### Algorithm (`standards/stiffener_optimiser.py`)
Hybrid two-phase search returning the provable global mass minimum:
1. **Phase 1 — iterative coordinate descent (≤ 5 × (N+M) FEM solves, typically 2 iters)**: start by pinning the rafter to the strongest uniform section, walk column candidates in mass-ascending order until one passes. With that column held, walk rafter candidates. With that rafter held, walk column candidates again. Alternate until total mass stops dropping (within 0.1 kg) or hit `max_phase1_iters` (default 5). Each iteration's final rafter walk verifies the coupled `(col, raf)` pair, so cross-coupling is honoured at every step.
2. **Phase 2 — pruned coupled verifier (typically 0 extra solves)**: walk all (col × raf) pairs in mass-ascending order, but break as soon as predicted mass ≥ the Phase 1 upper bound. First PASS in this walk replaces the bound (sorted ascending → optimal).

Predicted mass equals actual mass for passing layouts (both call `compute_section_usage`), so sorting by predicted mass and stopping at the first PASS is exact, not heuristic. Iterative coordinate descent in Phase 1 makes the upper bound tight enough that Phase 2 usually prunes its entire search space without any FEM solve.

### Solver modes (`mode` parameter, `SOLVER_MODES` tuple)
User-selectable accuracy/speed trade-off via the Frame tab dialog:

| Mode | Phase 1 iters | Phase 2 verifier | Accuracy | Relative speed |
|------|---------------|------------------|----------|----------------|
| `"optimal"` (default) | up to 5 (converged) | yes | Provably optimal | 1× |
| `"fast"` | up to 5 (converged) | **skipped** | ≥99% (rare loose-coupling cases miss by <2%) | ~2× |
| `"quickest"` | **1 only** (single-pass decoupled) | **skipped** | ~90–95% (typically 5–10% heavier than optimum) | ~5–10× |

Why metaheuristics (GA, simulated annealing, surrogate models) are intentionally NOT exposed: the search space is small enough (~10k discrete candidates) that direct enumeration with smart bounds dominates population-based methods. GA/SA shine on 10⁶+ continuous spaces, not ours.

### Parallelism
`find_lightest_layout(..., workers=N)` uses `ProcessPoolExecutor` to evaluate chunks of `N` candidates concurrently when `N > 1`. Within each chunk, all pairs are scored — the lightest passing one in the first chunk that produces any PASS is the global optimum (chunks are sorted ascending). Pool is shut down via `try/finally`. Cancellation is best-effort: in-flight chunk completes, no further chunks submitted.

**Note**: on Windows, process-pool spawn costs ~1 s. For small/easy searches where the unstiffened layout passes immediately, `workers=1` is fastest. Parallel pays off on heavy frames where many candidates fail before one passes.

### MAX_CANDIDATES soft cap
`MAX_CANDIDATES = 50000` — bounds the size of the predicted-mass sort key precomputation, not the number of FEM solves. The hybrid algorithm short-circuits well before evaluating the whole space.

### Asymmetric-side layout (CRITICAL — mono-pitch and asymmetric gable)
`score_layout` and `_predict_mass` both call `_apply_layouts_to_geometry()` which builds a **scaled right-side layout** whenever the two sides have different lengths:
- **Mono-pitch**: right column length = `geom.ridge_height` (left column = `eave_height`). `mirror_columns=False` and `column_stiffeners_right` is auto-derived from `column_stiffeners` via `_scale_layout_to_length()` (segment lengths scaled proportionally, sections preserved).
- **Asymmetric gable** (`roof_pitch_2 ≠ roof_pitch`): left and right rafter lengths differ → `mirror_rafters=False` and `rafter_stiffeners_right` is built the same way.

Without this, the un-laid-out side keeps the user's **base section name** (e.g. `"50x1"`). If that base has no span-table data, the right column's ULS check returns `NO_DATA` and EVERY candidate fails — producing the misleading "No passing layout" result even when manual layouts pass. Symptom: optimiser succeeds with one base section selected but fails with another, even though the ticked candidate family is identical.

### GUI (`gui/dialogs/optimiser_dialog.py`)
- **Default-tick related sections**: `_related_to_base(base_name, all_names)` extracts the leading numeric stem (regex `^\d+`) and matches any section starting with that stem followed by a non-digit (or end). So base `63020N` ticks `63020N, 63020S1, 63020S2`; `50020` does not match `500200`.
- **CPU cores combobox**: populated `1..os.cpu_count()` with `(machine has N)` hint. Default = `cpu_count` (max).
- **Live elapsed timer**: right-aligned label updated every 100 ms via `self.after(100, _tick_elapsed)`. Stopped on finish/cancel/error via `_stop_timer`. Final elapsed locks in next to the result message.
- **Accept/Cancel flow**: after a successful run, the Run button relabels to **Accept** and the dialog stays open. Result is only applied via `_on_accept` calling `on_result(result)`. Cancel discards without applying. If no layout passed, Run stays as Run so the user can retune and re-run.

### Wiring (`gui/tabs/frame_tab.py`)
`_open_optimiser(app)` takes no target — the dialog handles member selection internally. It passes `allow_splits=bool(app.stiffeners_enabled.get())`. The dialog callback signature is `on_result(result, *, apply_column, apply_rafter)`; when `allow_splits` is True the layout is written to the `StiffenerEditor`, otherwise `_apply_single_section` sets the `LabeledCombo` base section. `_build_optimiser_inputs` reuses `analysis_runner.build_analysis_request` so optimiser inputs stay in sync with the main analysis path. `find_lightest_layout` also accepts `optimise_column` / `optimise_rafter` (False → that side's candidate list collapses to `[held_layout]`) and `held_column_layout` / `held_rafter_layout`.

## HUD Controls

Canvas-drawn heads-up display in top-right corner. Layout (left to right):
```
[DIM] [SLS] [ULS] [Normalize] [-] M [+]
```
- **DIM**: toggle dimension annotations (span, eave, ridge, pitches) — bright when ON, dim when OFF
- **SLS**: toggle serviceability overlay on rafters — green when active, mutually exclusive with ULS
- **ULS**: toggle member capacity overlay — green when active, mutually exclusive with SLS
- **Normalize**: reset all diagram amplitude scales to 1.0
- **[-] M [+]**: decrease/increase the active diagram type's amplitude scale

Overlay state is single-slot (`_overlay_mode: "off" | "uls" | "sls"`), giving mutual exclusion for free.

HUD buttons support optional tooltips (hover text drawn as canvas items, chained via `add="+"` on Enter/Leave handlers). All annotation labels (dimensions, ULS capacity, SLS badges) are draggable — offsets persist across redraws and overlay toggles.

## Qt Canvas Gotchas (PySide6 + PyVista/VTK)

### Envelope force diagrams — actor name collision
`draw_force_diagram` / `draw_deflection` build actor names from `member_id` + diagram type. When the canvas draws an envelope (ULS Envelope / SLS Envelope), the renderer calls these functions TWICE per member — once for the max curve, once for the min. Pyvista's `add_mesh(name=...)` is **replace-in-place**, so the second call overwrites the first and only one envelope curve is visible. Both `draw_force_diagram` and `draw_deflection` accept a `series_tag` param (`"max"` / `"min"`) which is suffixed onto the actor name to keep both curves alive. The caller in `frame_canvas._redraw_force_diagram` passes distinct tags when `len(draw_cases) > 1`.

### Section colour palette — model-scoped, collision-free, section-driven
Colour is keyed **entirely on section name** — same section ⇒ same colour, different section ⇒ different colour — applied uniformly to columns, rafters, canopy, varying-section sub-members, and any future element type (purlins, bracing). There is no role-based colour and no special canopy tint; `frame_render._member_color(section_name)` resolves every member through `gui_qt/section_colors.py`.

Two layers in `section_colors.py`:
- **Model-scoped active map (intelligent layer).** `render_frame` calls `set_active_sections(topology.section_assignments.values())` once per render, which runs `build_section_color_map`: curated `SEG_PALETTE` colours win for known sections, then each remaining distinct section gets a *distinct* fallback-palette colour (no two different sections collide until the 10-colour palette is exhausted, then it cycles deterministically). Sorted-name order → deterministic + stable within a model. `color_for_section` consults this map first, so the canvas, editor `SegmentBar`, and table chips all agree.
- **Stateless fallback.** For names not in the active map (unit tests, or a section painted before the next render rebuilds the map): curated `SEG_PALETTE` first, else a deterministic MD5-hash pick (the old behaviour — collisions possible only here).

The earlier suffix-based mapping (`name.endswith("S1")` → green, `"S2"` → amber) mistakenly shared a colour between e.g. `63020S1` and `650180295S1`; keying on the full name fixed that.

### HUD overlay artifacts after pan/rotate
`QtInteractor` paints to a **native OpenGL surface** that bypasses Qt's normal Z-compositor. Qt overlay widgets (the HUD) can be visually clobbered as the camera moves. Two fixes are layered:
1. `WA_AlwaysStackOnTop` on the HUD (defensive — strictly only valid for `QOpenGLWidget`, but documents intent).
2. **VTK render-end observer** on `plotter.render_window` (NOT `plotter.iren` — on the interactor `EndEvent` only fires at destruction). The observer calls `hud.raise_()` + `hud.repaint()` after every VTK render. Use `repaint()` (synchronous), not `update()` (queues a paint event that may never run during a tight VTK interaction burst).

### Debounced render timer can clobber explicit analysis
`frame_tab` has a 350 ms debounced `_render_timer` started by `value_changed`/`_schedule_render`. Any caller that sets editor state synchronously and then runs `_on_analyse()` immediately MUST also call `frame_tab._render_timer.stop()` first — otherwise the timer fires after the function returns, re-runs `_on_render` → `_clear_stale_results()`, and wipes the freshly-computed `_last_output`. See `_apply_optimiser_result` for the pattern.

## Testing
- Unit tests: `python -m pytest tests/ -v` (223 tests covering standards, models, output, crane, PyNite solver, CFS checks incl. shear, serviceability)
- GUI launch test: `python -m portal_frame.run_gui &`, wait a few seconds, then `tasklist | grep python`
- SpaceGass output files must be opened in SpaceGass v14.25 to verify format correctness.
- Output verification: generate with both old wrapper and new package, `diff` must show identical output.

## Design Spec
- Full architecture design: `docs/superpowers/specs/2026-04-01-architecture-restructure-design.md`

## Crane Loading

**Status: IMPLEMENTED** — gantry crane with bracket nodes on columns.

### Implementation
- `models/crane.py`: `CraneTransverseCombo`, `CraneInputs` (dead/live/transverse per bracket)
- Topology: `_insert_crane_brackets()` splits columns at rail height, adding 2 nodes + 2 members
- Writer: Gc, Qc, Hc cases as NODELOADS at bracket nodes. Wind wall loads applied to ALL column segments (not just one)
- Combinations: with/without crane sets (crane not always at this frame)
- Crane seismic: F_crane = Cd × (Gc + 0.6×Qc) / 2 per bracket node (NOT at eave nodes)
- GUI: Crane tab with enable/disable, rail height, Gc/Qc per bracket, dynamic transverse ULS/SLS rows

## PyNite Solver (In-App FEM)

**Status: IMPLEMENTED** — in-app analysis for M/V/N/δ diagrams + ULS/SLS envelopes. Separate from SpaceGass export (unchanged).

### Package
- Pip package: `PyNiteFEA` (v2.4.1). Import as `from Pynite import FEModel3D`. Pulls scipy (~117 MB), numpy (~33 MB), matplotlib (~29 MB, unused — exclude in build.spec to save ~25 MB).
- 2D portal frame uses 3D solver with out-of-plane DOFs restrained: `model.def_support(nid, False, False, True, True, True, False)` on all nodes.

### Sign conventions (stored in MemberStationResult)
- `axial`: +ve = tension (negated from PyNite raw)
- `moment`: +ve = sagging (negated from PyNite raw)
- `dy_local`: +ve = sagging/into-frame-interior (negated from PyNite raw)
- `dx_local`: **NOT negated** (raw PyNite, used only by δ renderer for rotation back to global)

### PyNite local coordinate system (empirically verified)
- Horizontal/tilted beam: local-x along member i→j; local-y is 90° CCW from local-x in world XY plane.
- Vertical column (base→top): local-x = +Y global, local-y = **−X global**, local-z = +Z global (out-of-plane).
- Vertical member Iy/Iz ordering matters: `add_section(name, A, Iy, Iz, J)` — for 2D frame bending, Iz is the in-plane strong axis.

### Deflection diagram rotation formula (LOAD-BEARING — do not refactor casually)
In `gui/canvas/diagrams.py::_draw_deflection_diagram()`, global displacement is reconstructed from member-local `(dx_local, dy_local)` via:
- `Δscreen_x = α × (dx_local × mdx − dy_local × mdy) / L`
- `Δscreen_y = α × (dx_local × mdy + dy_local × mdx) / L`

This guarantees curves meet at shared nodes (apex, knee, crane brackets). Any sign/argument change here breaks continuity.

### Crane bracket gotcha
- `_insert_crane_brackets()` adds bracket nodes with IDs outside the hardcoded 1-5 range (e.g. 6, 7 for gable) and replaces column members with sub-members referencing those IDs.
- `update_frame()` builds its local `ns` dict from hardcoded keys — to render diagrams on column sub-members, `_build_diagram_data()` must pass `topology_nodes` dict and `update_frame()` merges them via `tx()`.

### combinations.py field-tuple pattern
Add new per-station fields to `_STATION_FIELDS`, per-node to `_NODE_FIELDS`, per-reaction to `_REACTION_FIELDS` at the top of `combinations.py`. Both `combine_case_results()` (linear superposition) and `_build_envelope_pair()` (max/min walk) iterate these tuples via getattr/setattr — adding a field in one place propagates to both.

### Dataclass field-name gotchas (hit when writing ad-hoc diagnostic scripts)
- `PortalFrameGeometry`: `roof_pitch`, `roof_pitch_2` (NOT `_deg` suffix — degrees implied)
- `RafterZoneLoad`: `start_pct, end_pct, pressure` (single segment, no `segments=` list)
- `LoadInput`: `dead_load_roof, dead_load_wall, live_load_roof` (NOT `dead_load=`/`live_load=`)
- `CraneInputs`: `rail_height, dead_left, dead_right, live_left, live_right` (NOT `enabled=`/`left_Gc=`)
- `AnalysisRequest`: `span`, `eave_height`, `roof_pitch`, `bay_spacing` as separate fields (NOT nested `geometry=`)
- `io.section_library`: use `load_all_sections() -> dict` (NOT `load_library()`)

## Packaging
- `pyinstaller build.spec --clean -y` builds single .exe to `dist/PortalFrameGenerator.exe`
- Section library: tries SpaceGass install path first, falls back to bundled copy via `sys._MEIPASS`
- CFS span table: `docs/CFS_Span_Table.xlsx` bundled into `docs/` inside the exe (same `sys._MEIPASS` fallback pattern)

## External References
- NZ loading standards: `C:\Users\CadWork4\Formsteel\Formsteel Engineers - Documents\Simon\_3.0 NZS & REFERENCE DOCUMENTS\STANDARDS - Loading ASNZS1170\`
- Most current: AS/NZS 1170.0-2002 (Amdt 1-5), 1170.1, 1170.2-2021, 1170.3-2003 (Amdt 1-2), 1170.5-2004 (Amdt 1)
