# Qt M6 — Feature Parity Block — Design Spec

**Date:** 2026-05-19
**Branch:** `feature/qt-ui-foundation` (continuing from `qt-m5-complete`)
**Status:** approved — locked answers to open questions added below; ready for plan.

---

## Summary

M6 closes the remaining feature-parity gaps between the Qt port
(`portal_frame/gui_qt/`) and the legacy Tk app (`portal_frame/gui/`),
excluding **canopy** (deferred to M7) and **member optimiser** (deferred to M8).

Seven sub-features ship together under a single `qt-m6-complete` tag,
implemented in priority order so the most foundational pieces land first
and the most invasive piece (stiffener segments) lands last:

1. **Base support inputs** — Pinned / Fixed / Partial + fixity % + `sls_partial_only`.
2. **Load arrows on canvas** — UDL + point-load arrows for the active case.
3. **Save / Load config** — JSON persistence, recent files, auto-restore on launch.
4. **SpaceGass export** — write `*.txt` for SpaceGass v14.25.
5. **Combos tab** — readable list of generated ULS / SLS combos.
6. **Reactions CSV export** — one row per (case, node).
7. **Stiffener segments** — "Member varies along beam" toggle + per-member editor.

After M6, the Qt app is the user's daily driver for non-canopy / non-optimiser
work. Tk remains shipped until M8 closes the last gap, at which point it is
deleted in one atomic PR (per the qt-ui-foundation spec).

## Goals

1. Reach 100 % parity between Qt and Tk for every feature **except** canopy + optimiser.
2. Re-use existing backend modules (`models.SupportCondition`, `io.spacegass_writer`,
   `io.reactions_csv`, `io.config`, `models.stiffeners`) with **zero backend changes**.
3. Maintain the M5 signal-wiring contract: topology-changing inputs clear stale
   results; forces-only inputs auto-re-analyse.
4. Keep the existing 469-test suite green and add at least one focused test per
   sub-feature.
5. Keep `portal_frame/gui_qt/app.py` under 600 lines; split into a new
   `gui_qt/menu.py` and `gui_qt/persistence.py` if the menu wiring + save/load
   logic would push it over.

## Non-goals (M6)

- **Canopy support** in any layer (Qt FrameTab, canopy wind table, canopy badge).
  All canopy code is M7.
- **Member optimiser dialog**. M8.
- **UI redesign.** Layout, colours, fonts stay as M0–M5 set them.
- **3D rendering.** Camera stays orthographic top-down.
- **Backend behaviour changes.** No new combos, no new checks, no new validation
  rules. M6 surfaces existing backend capabilities in the Qt UI; it does not
  add capabilities.
- **Measuring tape, snap to grid, multi-select, undo / redo.** Future work.
- **Tk app changes.** Tk is read-only during M6; nothing in `portal_frame/gui/`
  changes.

## Locked decisions (carried from M5)

| Decision | Choice | Why |
|---|---|---|
| Backend `SupportCondition` reused as-is | yes | M5 has `build_request(supports=...)` plumbed; only the Qt UI is missing. |
| Backend `SpaceGassWriter` reused as-is | yes | Already shared with Tk; outputs verified v14.25-compatible. |
| Backend `write_reactions_csv` reused as-is | yes | Pure function; Qt calls it with the same `AnalysisOutput`. |
| Backend `FrameConfig` + `io.config` reused as-is | yes | Same JSON schema across both GUIs so saves round-trip between Tk and Qt. |
| Backend `models.stiffeners.StiffenerLayout` reused as-is | yes | Topology builder already accepts segmented members. |
| Test framework | `pytest-qt` (`qtbot`) | All existing Qt tests use it. |
| Stiffener UX | port the **MEMBER SECTIONS panel** toggle from Tk, drop the optimiser button entirely until M8 | The optimiser button is the M8 deliverable; without it, the panel is just the editor and a base-section combo. |

## New M6 decisions

| # | Question | Decision | Rationale |
|---|---|---|---|
| D1 | Where do support inputs live in FrameTab? | A new `SUPPORTS` section below `LOADS`, before `addStretch(1)`. | Matches Tk layout; keeps geometry inputs visually grouped at the top. |
| D2 | Radio buttons or combo box for the three-way Pinned/Fixed/Partial choice? | `QButtonGroup` with three `QRadioButton`s per side. | Matches Tk; visually clearer than a combo for a fixed 3-option choice. |
| D3 | When does the fixity % entry validate? | On `editingFinished` (focus-out or Return). | Matches Tk's trace handler behaviour — doesn't fight the user mid-typing. |
| D4 | Wind/Crane vs EQ in support-change signal wiring? | Treat support changes as **topology-changing** → connect to `_clear_stale_results` AND re-emit `render_requested`. | A change from Pinned to Fixed alters the stiffness matrix; existing results are invalid. |
| D5 | Load arrows source | New `gui_qt/canvas/load_arrows.py`. Port `draw_loads` from Tk; **invert the sign convention** because Tk uses screen-Y-down (positive = downward arrow) but Qt uses world-Y-up. | See CLAUDE.md "Canvas Load Arrow Sign Convention" — Tk positive = down → Qt arrow tip needs negative Y direction. PyNite sign convention is forbidden — use the canvas convention. |
| D6 | Which cases show load arrows? | Whatever the case selector currently has active. G, Q, W1..W8, E+, E-. Combos do not show arrows. | Combos are sums of cases; the per-case arrows would overlap and lose meaning. The Tk app behaves the same way. |
| D7 | Save / Load: same JSON schema as Tk? | Yes — Qt reads `FrameConfig` via the existing `io.config._layout_from_dict` family. New: Qt-side `collect_config_qt(app) -> dict` + `apply_config_qt(app, dict) -> None` mirror the Tk helpers but read/write Qt widget state. | One config file, both GUIs read it. Lets the user move freely between Tk and Qt during the transition. |
| D8 | Recent files store | `~/.portal_frame/recent_qt.json` (separate from Tk's `recent.json`). | Don't pollute Tk's list with Qt-only paths until parity is reached; cleanup to a single file happens when Tk is deleted in M8. |
| D9 | Auto-restore on launch | Yes — same as Tk. Last-session JSON at `~/.portal_frame/last_session_qt.json` on close, loaded on next open. Silently skipped if missing or schema mismatch. | Matches Tk UX so the user doesn't lose state when toggling GUIs. |
| D10 | Where do `File → Save / Open / Export …` actions live? | New `gui_qt/menu.py` module. Builds the menu bar and exposes signals; `app.py` connects them. | Keeps `app.py` under the 600-line budget. |
| D11 | Combos tab content | Auto-populated table after analyse runs; before analyse it shows the same static rule reminder Tk has. | Replicates Tk's `combos_tab.py` exactly, with a bonus live table once results exist. |
| D12 | Combos tab read-only or interactive? | Read-only. Selecting a row sets the canvas case selector to that combo. | Cheap UX win; no new state. |
| D13 | Reactions CSV button location | `File → Export → Reactions CSV…` (alongside SpaceGass export). | Centralises export actions; no canvas-level button to keep the canvas uncluttered. |
| D14 | Stiffener editor placement | Inside the existing `MEMBER SECTIONS` section of FrameTab. Default: single-section combo; toggle on → editor table appears in its place. | Mirrors Tk; no new section header needed. |
| D15 | Optimiser button | **Not in M6.** M8 ships it. | Per the priority list user already approved. |
| D16 | Stiffener segment editor widget | New `gui_qt/widgets/stiffener_editor.py`. Bar canvas + From/To/Section table + base-section combo. Drag handles defer to M6.7b if scope blows out — initial M6.7 ships **table-edit only** with no drag bar, plus the base-section combo. | Drag bar is polish; the editor is functional without it and the engineer can type segment lengths. |

---

## §1 — Base support inputs (M6.1)

### Scope

Add a SUPPORTS section to `gui_qt/tabs/frame_tab.py` that produces a
`SupportCondition` for `build_request`. Today `build_request` defaults to
`SupportCondition()` (pinned both sides), so M6.1 unlocks the existing
Pinned / Fixed / Partial code path in PyNiteSolver.

### UI

Below the LOADS group, before `layout.addStretch(1)`:

```
SUPPORTS
Left base   ( ) Pinned  ( ) Fixed  ( ) Partial
Right base  ( ) Pinned  ( ) Fixed  ( ) Partial
Fixity      [   0 ] %     [x] Apply to SLS only (ULS uses pinned)
```

- 3 × `QRadioButton` per side in a `QButtonGroup` (exclusive).
- Fixity entry: re-use `LabeledLineEdit("Fixity", default="0", unit="%")`.
  Disabled unless either side is Partial.
- `sls_partial_only`: a plain `QCheckBox("Apply to SLS only (ULS uses pinned)")`,
  default checked.

### Data flow

- `FrameTab.get_inputs()` gains four keys: `left_base`, `right_base`,
  `fixity_percent`, `sls_partial_only`.
- `app._on_render` and `app._on_analyse` construct a `SupportCondition`
  from those keys and pass `supports=` to `build_request`.

### Validation

| Condition | Behaviour |
|---|---|
| Fixity text entry parses to NaN or float > 100 | clamp to 100 on `editingFinished`. |
| Fixity < 0 | clamp to 0. |
| Neither side is Partial | Fixity entry disabled; its value is still passed through but unused by the solver. |

### Signal wiring

- Any support change → `_clear_stale_results()` (Decision D4) AND
  `render_requested` (so the canvas eventually shows different base icons —
  M6.1 keeps the pin triangle for all three; icon variants are M6.x polish).
- `sls_partial_only` toggle → same handling.

### Tests (sketch — full code in plan doc)

1. Default state — all four keys have expected defaults.
2. Select Left/Fixed — `left_base == "fixed"`, right unchanged.
3. Partial toggles fixity entry enabled state.
4. Fixity clamped to [0, 100] on `editingFinished`.
5. `sls_partial_only` default True, toggleable.
6. Support change emits `render_requested` (debounce-tolerant).
7. Integration: monkeypatch `build_request`, assert the captured `supports`
   kwarg is a `SupportCondition` with the dialog values.

---

## §2 — Load arrows on canvas (M6.2)

### Scope

Port `gui/canvas/loads.py::draw_loads` to a new
`gui_qt/canvas/load_arrows.py`, called from `FrameCanvas._redraw_force_diagram`
(and after `render_topology`). Arrows for the currently active case render as
PyVista actors with stable names so they replace cleanly.

### Architecture

New module: `gui_qt/canvas/load_arrows.py`.

Public API:

```python
def render_load_arrows(
    plotter: QtInteractor,
    case_name: str,
    case_result: CaseResult | None,
    load_input: LoadInput,
    topology: FrameTopology,
) -> list[str]:
    """Render UDL + point-load arrows for `case_name`. Returns list of actor names."""

def clear_load_arrows(plotter: QtInteractor, actor_names: list[str]) -> None:
    ...
```

Arrows are drawn from per-case load data already present in `LoadInput`
(`dead_load_roof`, `dead_load_wall`, `live_load_roof`, `wind_cases`,
`earthquake`, `crane`). For wind, the function picks the matching `WindCase`
from `load_input.wind_cases` by name (W1..W8). For EQ, point loads at eave
nodes from `earthquake.calculate_forces()`. For combos, no arrows are drawn
(Decision D6).

### Sign convention (CRITICAL — see CLAUDE.md)

- Tk's `draw_loads` uses **screen-Y-down**: positive `w_kn` → arrow tip
  draws downward. PyNite uses world-Y-up: positive FY → upward.
- Qt's PyVista canvas uses **world coordinates** (Y-up). To match the Tk
  visual ("gravity loads point down"), the new module must:
  - Treat positive `w_kn` (e.g. dead load roof) as **arrow tip pointing down**
    in world Y → arrow vector = `(0, -magnitude, 0)`.
  - Treat negative `w_kn` (uplift wind) as arrow tip pointing up → arrow
    vector = `(0, +magnitude, 0)`.
- Never copy PyNite's sign directly into arrow vectors — the convention
  flips. The Tk `loads.py` module is the source of truth for the visual
  convention.

### Visual

- UDL: a series of evenly-spaced parallel arrows along the loaded member,
  one per ~0.5 m of member length (capped at 20 arrows per segment to keep
  the canvas readable). Length scaled by `max_w` across all arrows in the
  current case so the longest arrow is a fixed screen size (~0.8 m world).
- Point load (EQ, crane Hc): single thick arrow at the node, same scaling.
- Colour: one shade per category — dead = grey, live = pale blue, wind =
  red, earthquake = orange, crane = purple. Constants defined in
  `gui_qt/theme.py::LOAD_ARROW_COLORS`.

### Signal wiring

- Case selector change → `FrameCanvas.set_active_case(name)` already clears
  + redraws force/deflection diagrams. Extend it to also call
  `render_load_arrows` with the active case.
- Render (geometry change) → clear arrows along with the rest of analysis
  state via `clear_analysis()`.

### Tests

1. `render_load_arrows` returns a non-empty actor-name list for case G on a
   reference geometry with dead/live loads.
2. Same for W1 (wind crosswind case 1).
3. Same for E+ (earthquake forces).
4. Returns `[]` for a combo (case name not in `output.case_results`).
5. Sign test: a positive `dead_load_roof` produces arrows whose tip is
   **below** their tail in world Y (use the glyph's input vector, not the
   visual — assert the vector is `(0, -k, 0)` for some k > 0).
6. Switching cases via `set_active_case` clears the previous case's arrows
   and renders the new case's arrows (count `support_*` + `load_arrow_*`
   actors before and after).

---

## §3 — Save / Load config + recent files (M6.3)

### Scope

`File` menu gains `Open…`, `Save`, `Save As…`, `Recent Files →`, plus an
auto-restore-on-launch path. Uses the same JSON schema as Tk so files
round-trip between the two GUIs.

### Architecture

New modules:

- `gui_qt/menu.py` — `build_menu(app) -> QMenuBar` plus the action callbacks.
  All file/export actions live here. Returns the menu bar so `app.py` can
  install it.
- `gui_qt/persistence.py` — `collect_config_qt(app) -> dict`,
  `apply_config_qt(app, dict) -> None`, plus the recent-files registry helpers
  (`load_recent_qt()`, `save_recent_qt(path)`, `clear_recent_qt()`).

### Schema

Same top-level keys as Tk's `gui/persistence.py::collect_config` (Decision D7),
**except**:

- `canopy_*` keys are written but ignored on load in M6 (canopy lands in M7).
- `wind.surface_editor` may not yet exist on Qt; emit a comment-only key with
  the current `WindTab` state shape (whatever `WindTab.get_state()` returns —
  we'll lock the exact shape during planning).

### Recent files registry

- File path: `~/.portal_frame/recent_qt.json` (Decision D8).
- Schema: `{"recent": ["C:/path1.json", "C:/path2.json", ...]}` — cap at 10.
- `File → Recent Files →` rebuilds its submenu lazily on `aboutToShow`.
- A path that no longer exists is greyed out and removed on click attempt.

### Auto-restore on launch

- On close, write the current config to `~/.portal_frame/last_session_qt.json`.
- On open, if that file exists and parses, apply it. Silently skip on any
  error (no popup — failed restore shouldn't block startup).

### Save behaviour

- `Save` with no current path → behaves like `Save As…`.
- `Save As…` opens `QFileDialog.getSaveFileName(filter="JSON (*.json)")`.
  Writes via `json.dump(cfg, f, indent=2)`.
- `Open…` reads the file, calls `apply_config_qt`, sets the current path,
  pushes to recent. On schema error, shows a status-bar message; does not
  pop a dialog.

### Tests

1. Round-trip: build a Tk-style config dict, call `apply_config_qt(app, cfg)`,
   call `collect_config_qt(app)`, assert equal (modulo canopy keys).
2. Recent files: register 12 paths in sequence; assert only the last 10 are
   kept and ordered most-recent-first.
3. Recent files: a registered path that doesn't exist on disk is filtered
   out of the rebuilt submenu.
4. Auto-restore: write a `last_session_qt.json`, instantiate the app, assert
   widget state matches.
5. Auto-restore: corrupt JSON, instantiate the app → no exception, state is
   the default.

---

## §4 — SpaceGass export (M6.4)

### Scope

`File → Export → SpaceGass .txt…` writes a SpaceGass v14.25 text file from
the current model state, using the existing `SpaceGassWriter` backend
unchanged.

### Architecture

- Menu action wired in `gui_qt/menu.py` (Decision D10).
- Builds the writer inputs from the same data `_on_analyse` already
  assembles: topology, sections, supports, load input, combos, wind cases,
  EQ inputs, crane inputs.
- Calls `SpaceGassWriter.write(path)` directly. No Qt-side rewriting of the
  file body.

### Trigger semantics

- Disabled (greyed out) until an analysis has run successfully (so combos
  exist). Enabled by `_on_analyse` on success.
- Filter: `SpaceGass v14 (*.txt)`. Default filename:
  `portal_<span>m_<eave>m.txt`.
- Status bar shows `Wrote: <path>` or `Export failed: <msg>` on result.

### Tests

1. Action is disabled at startup; enabled after `_on_analyse` succeeds.
2. Clicking the action with a monkeypatched `SpaceGassWriter` invokes
   `write(path)` exactly once with the user-chosen path.
3. Diff test: export a reference config from Qt, export the same config
   from Tk, assert the two text files are byte-identical (modulo
   timestamp/comment lines).

---

## §5 — Combos tab content (M6.5)

### Scope

Replace the placeholder `QWidget` in tab slot 4 with a real
`CombosTab(QWidget)` that:

- Shows the static rule reminder (same text as Tk's `combos_tab.py`) at the
  top of the tab, always visible.
- Below that, shows a live `QTableWidget` of generated combos populated
  after `_on_analyse` succeeds. Columns: `Name | Description | Category`.
  Category is derived from the description: `"ULS-GQ"`, `"ULS-Wind"`,
  `"ULS-EQ"`, `"SLS"`, etc.
- Single-row selection. On selection change, the app's case selector
  jumps to that combo (Decision D12).

### Architecture

- New file: `gui_qt/tabs/combos_tab.py`.
- `CombosTab` exposes:
  - `combo_selected = Signal(str)` — emits the combo name when a row is selected.
  - `set_combos(combo_descriptions: dict[str, str]) -> None` — populates the table.
  - `clear_combos() -> None` — wipes the table.
- `app.py` connects `combos_tab.combo_selected` to a slot that calls
  `case_selector.setCurrentText(name)`.
- `_clear_stale_results` calls `combos_tab.clear_combos()`.
- `_populate_case_selector` calls `combos_tab.set_combos(output.combo_descriptions)`.

### Tests

1. CombosTab default state — static text visible, table empty.
2. `set_combos({"ULS-1": "1.35G", "ULS-2": "1.2G + 1.5Q"})` populates two
   rows with correct categories.
3. Selecting a row emits `combo_selected` with the correct name.
4. `clear_combos` empties the table.

---

## §6 — Reactions CSV export (M6.6)

### Scope

`File → Export → Reactions CSV…` writes the existing
`io.reactions_csv.write_reactions_csv` output to a user-chosen path.

### Architecture

- Menu action in `gui_qt/menu.py`.
- Same enable/disable semantics as SpaceGass export — greyed out until
  `_on_analyse` succeeds.
- Filter: `CSV (*.csv)`. Default filename: `reactions_<span>m_<eave>m.csv`.

### Tests

1. Action disabled at startup, enabled after analyse.
2. Clicking with a monkeypatched `write_reactions_csv` invokes it with the
   user path and the current `AnalysisOutput`.

---

## §7 — Stiffener segments (M6.7)

### Scope

Mirror Tk's MEMBER SECTIONS panel toggle. When off, the column and rafter
section pickers are single `LabeledCombo`s (today's behaviour). When on,
each picker is replaced with a `StiffenerEditor` that lets the user define
multi-segment members (different sections along the length).

The optimiser button is **deferred to M8** (Decision D15). M6.7 is editor +
toggle only.

### Architecture

- New file: `gui_qt/widgets/stiffener_editor.py` (and an `__init__.py` if
  `gui_qt/widgets/` doesn't exist yet — it's currently a module, not a
  package; we promote it to a package).
- `StiffenerEditor(QWidget)`:
  - Inputs: list of section names, default base section, total member length.
  - State: a `StiffenerLayout` (`base_section` + list of `StiffenerSegment(length_m, section_name)`).
  - UI: a `QTableWidget` with columns `From (m) | To (m) | Section`, plus
    `+ Add segment` / `− Remove selected` buttons, plus a base-section
    combo at the top.
  - M6.7a scope: **table editing only** (Decision D16). No drag handles, no
    segment bar canvas. Engineer types lengths.
  - `value_changed = Signal()` fires on any edit.
  - `get_layout() -> StiffenerLayout` and `set_layout(StiffenerLayout)`.

- `FrameTab` gains:
  - `self.stiffeners_enabled: QCheckBox`. Label: `"Member varies along beam"`.
  - When unchecked: existing `column_section` / `rafter_section` combos visible.
  - When checked: combos hidden; two `StiffenerEditor` instances
    (`self.column_editor`, `self.rafter_editor`) visible in their place,
    rafter then column (matching Tk's order).
  - `get_inputs()` returns either `{"column_section": str, "rafter_section": str}`
    (current behaviour) or `{"column_layout": StiffenerLayout, "rafter_layout": StiffenerLayout}`
    depending on the toggle. Caller picks the appropriate keys.

- `build_request` already accepts `column_layout` / `rafter_layout` via
  `to_topology_with_sections` — no backend change needed. Wire `app.py` to
  pass whichever the FrameTab produced.

### Total length input for the editor

- Column editor's total length = current `eave_height` value.
- Rafter editor's total length = computed from span + pitches (gable) or
  span / cos(pitch) (mono).
- Editors are re-initialised with the new total length on every
  `render_requested` from geometry changes (so segment validation against
  total length stays consistent).

### Validation

| Condition | Behaviour |
|---|---|
| Sum of segment lengths > total length | red highlight on the offending row, status bar message, but render proceeds (clamped). |
| Sum of segment lengths < total length | warning highlight; last segment auto-extends to fill on render. |
| Two adjacent segments share a section name | allowed (no auto-merge — Tk allows it too). |

### Tests

1. Editor default — single segment matching the base section + total length.
2. Editor get/set round-trip — set a 3-segment layout, get returns equal.
3. `value_changed` fires on add, remove, length edit, section edit.
4. FrameTab toggle on/off swaps combos and editors visibly.
5. With toggle on, `get_inputs()` returns `column_layout` and `rafter_layout`
   keys; with toggle off, returns `column_section` and `rafter_section`.
6. Integration: build_request receives the correct kwargs in both modes.

---

## Risks

| # | Risk | Mitigation |
|---|---|---|
| R1 | `gui_qt/app.py` grows past the 600-line soft limit when wiring 5 new file actions + 7 new signals. | Decision D10 splits the menu into `gui_qt/menu.py`. Move `_populate_case_selector` into a `gui_qt/case_selector.py` helper if `app.py` still trends over budget. |
| R2 | Load arrows have many edge cases (wind by case, EQ point loads, crane Hc, base reactions). | Ship M6.2 incrementally — UDL gravity first (G/Q), then wind (W1..W8), then EQ point loads, then crane Hc. Each is one task in the plan, separately testable. |
| R3 | Stiffener editor without drag handles may feel like a regression vs Tk. | Document explicitly as M6.7a. M6.7b (drag bar) is added if the engineer asks for it after using the text editor. Tk's drag bar is convenience, not capability. |
| R4 | Save/Load round-trip with Tk could surface schema drift if Qt writes a key Tk doesn't recognise. | Match Tk's schema field names exactly. The round-trip test (§3 test 1) catches drift early. Skip-canopy is the only intentional asymmetry; that key is written as a comment-only `None` so Tk's reader doesn't choke. |
| R5 | `pytest-qt` flakiness on rapid signal firing (debounce timer). | Existing tests already use `qtbot.waitSignal(timeout=1000)`. Stay consistent. |
| R6 | SpaceGass export diff test (§4 test 3) may fail on whitespace or comment timestamps. | Strip the `! Generated:` header line and any trailing-whitespace differences before comparing. |

## Open questions — LOCKED 2026-05-19

| # | Question | **Locked answer** |
|---|---|---|
| Q1 | Should `Apply to SLS only` checkbox default to True (Tk) or False? | **True** — match Tk. |
| Q2 | Should the Qt case selector show the combo description in the dropdown text (`ULS-1: 1.35G`) or shorten to `ULS-1` when the combos tab also shows the description? | **Keep the M5 behaviour** — description in the dropdown. |
| Q3 | Should load arrows be toggleable via a HUD button (like ULS/SLS overlays)? | **Yes — add a `[L]` button to the HUD; default ON.** (user-confirmed 2026-05-19) |
| Q4 | Should the auto-restore last-session file be opt-out (e.g. `--no-restore` CLI flag)? | **No** — out of scope for M6; ship always-on. |
| Q5 | Should `Save` write to `last_session_qt.json` too, so a fresh launch always lands in the user's last saved state? | **No — match Tk exactly.** (user-confirmed 2026-05-19) Tk's `save_config` writes only to the user-chosen file; `last_session.json` is updated only by `on_close`. Qt does the same. |
| Q6 | Should the Combos tab static text be wrapped in a `QGroupBox`? | **No** — match Tk's plain label. |
| Q7 | Stiffener editor: should it seed from the current section combo or start blank? | **Seed from the current combo** — least surprise. (user-confirmed 2026-05-19) |

## Out of scope (explicit)

- Canopy — M7.
- Member optimiser dialog — M8.
- Tk deletion — happens after M8.
- 3D rendering, measuring tape, multi-select, undo/redo.
- Any change to `portal_frame/standards/`, `portal_frame/solvers/`,
  `portal_frame/analysis/`, or `portal_frame/io/spacegass_writer.py`.
- Any change to `portal_frame/gui/` (Tk).

## Estimation (informal)

| Sub-feature | Complexity | Subagent tasks (estimated) |
|---|---|---|
| M6.1 supports | low | 1 |
| M6.2 load arrows | medium-high (sign convention + per-category arrows) | 3–4 |
| M6.3 save/load | medium (schema mirror + recent files + auto-restore) | 3 |
| M6.4 SpaceGass export | low (wraps existing writer) | 1 |
| M6.5 combos tab | low | 1 |
| M6.6 reactions CSV | trivial | 1 |
| M6.7 stiffener segments | medium | 2 |
| Total |  | ~12–13 subagent tasks |

Plan will define each as a self-contained TDD task per the
`subagent-driven-development` flow.
