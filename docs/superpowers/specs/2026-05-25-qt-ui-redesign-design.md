# Qt UI Redesign — Design Spec

**Date:** 2026-05-25
**Status:** Brainstorming complete, awaiting user spec review before plan writing.
**Reference prototype:** `Examples/portal-frame-design Claude design UI/project/Portal Frame Prototype.html`

---

## 1. Goal

Re-skin and re-shell the existing Qt UI (`portal_frame/gui_qt/`) to match the design language of the Claude Design prototype that the user produced. The prototype defines the visual identity (palette, typography, spacing, component patterns), a three-column layout shell, and three new interactive surfaces (design-check rail, member badges on canvas, gable↔mono morph).

**Fidelity:** inspired-by, not pixel-perfect. Steal the design language and the layout/interaction concepts; keep existing Qt widget structure where it already works. We are not transliterating React + CSS into QSS.

## 2. Scope

In scope:
- Bundled fonts (Inter + JetBrains Mono, OFL).
- New design token set in `theme.py` (palette, typography scale, surface levels).
- Stylesheet rewrite (`QSS_MAIN`) implementing the prototype's component patterns.
- New app shell: top header rail, three-column body (inputs · canvas · results rail), bottom-of-canvas info strip.
- Collapsible right results rail.
- Removal of the floating HUD; all of its controls migrate into a new persistent canvas toolbar above the viewport.
- Persistent design-check rail content: envelope pills, design-check cards (4 logical role-aggregated, expand to sub-members), serviceability rows.
- Member `Mn` badges overlaid on the canvas, click-to-highlight + hover-banner.
- Section-card click-through (clicking a design-check card focuses the matching section combobox in the Frame tab).
- Gable↔mono morph animation (canvas-only; backend unaffected).

Out of scope:
- Any change to backend analysis logic (`models/`, `standards/`, `solvers/`, `analysis/`, `io/`).
- Any change to Tk UI (`portal_frame/gui/`) — Tk is frozen until 2026-08-25.
- Tweaks-panel (live theme switcher) from the prototype — that was a design-author tool, not a product feature.
- "Results" top-level tab — dropped; the right rail is the results surface.
- 3D/cad3d integration — separate roadmap.

## 3. Design

### 3.1 Theme & Tokens (foundation)

**Fonts.** Ship bundled OFL `.ttf` files under `gui_qt/fonts/` (Inter Regular/Medium/SemiBold/Bold, JetBrains Mono Regular/Medium/SemiBold). Register via `QFontDatabase.addApplicationFont()` at app start, before `QApplication` instantiates widgets. PyInstaller picks them up via the `datas` entry in `build.spec`.

Justification: ~2 MB extra in a multi-hundred-MB bundle; both fonts are SIL Open Font License (redistribution explicit); offline-safe; eliminates surprise font fallback differences between machines.

**Palette** (replaces current `COLORS` dict in `gui_qt/theme.py`):

| Token | Hex | Role |
|---|---|---|
| `bg` | `#191919` | App background |
| `bg_inputs` | `#1a1a1a` | Left (inputs) column background |
| `bg_rail` | `#1c1c1c` | Right (results) rail + header background |
| `paper` | `#1d1d1d` | Canvas viewport surface |
| `sg1` | `#262626` | Surface elevation 1 (input fields, segmented bg, pill bg) |
| `sg2` | `#2f2f2f` | Surface elevation 2 (cards, dropdown panels) |
| `sg3` | `#3a3a3a` | Surface elevation 3 (hover states) |
| `ink` | `#e8e8e8` | Primary text |
| `dim` | `#9a9a9a` | Secondary text |
| `mute` | `#6a6a6a` | Tertiary text / unit labels |
| `accent` | `#00f093` | Primary accent / focus / PASS |
| `accent_deep` | `#0a1f15` | Primary button text on accent bg |
| `amber` | `#ffb547` | WARN |
| `red` | `#ff4d6d` | FAIL |
| `red_deep` | `#2a0d14` | FAIL tinted background |
| `rafter` | `#7accc4` | Canvas rafter highlight |
| `load` | `#ffd56b` | Canvas load arrow |
| `moment` | `#ff6b8a` | Canvas moment diagram |
| Hairlines | `rgba(255,255,255,.05/.06/.08/.14)` | Progressive border emphasis |

**Typography scale.** Inter for prose and UI text; JetBrains Mono for numeric values, identifiers, code clauses. Sizes: 9, 9.5, 10, 10.5, 11, 11.5, 12, 12.5, 13, 14, 15, 16. Weights used: Inter 400/500/600/700, Mono 400/500/600. Uppercase labels track 0.1em; body text 0.02em.

**QSS patterns** (rewrite in `gui_qt/theme.py::QSS_MAIN`):
- `QPushButton[variant="primary"]`: accent bg, accent_deep text, no border, 7×16 padding, radius 5, 12px 700.
- `QPushButton` default (ghost): transparent bg, `#bdbdbd` text, 1px white .14 border, 6×12 padding, radius 5.
- `QLineEdit`, `QSpinBox`, `QDoubleSpinBox`: `sg1` bg, 1px white .08 border, JetBrains Mono 12.5px, radius 5, 7×10 padding.
- `QComboBox`: closed state matches `QLineEdit`; dropdown panel `sg2` bg, 1px white .1 border, radius 6, drop-shadow.
- `QScrollBar:vertical/horizontal`: 10px, transparent track, `#333` thumb with 2px transparent border, radius 6, hover `#444`.
- `QGroupBox` becomes the Card pattern: `sg2` bg, 8px radius, 1px white .06 border, title row in uppercase 11px Bold tracking 0.1em.
- `*:focus`: 2px solid accent outline, 1px offset.

**Diagram colour consolidation.** Canvas overlay modules currently hardcode some colours; switch them to read from `COLORS` so the rafter/load/moment tokens drive both palette and diagrams.

### 3.2 Layout (app shell)

```
┌──────────────────────────────────────────────────────────────────┐
│ ▓  Portal Frame   Frame Gravity Wind EQ Crane Defl Combos        │  Header (52 px)
│                              ● Analysis complete  [Export][▶ Run]│
├────────────┬──────────────────────────────────────┬──────────────┤
│            │ Preview · ULS-2                  ◀▶  │ ENVELOPE     │
│ GEOMETRY   │ 1.2G+Wu,x⁺  · Wind from left         │ ┌─┐ ┌─┐ ┌─┐  │
│ Span   25  │ ────────────────────────────────     │ │ │ │ │ │ │  │
│ Eave    6  │ [Fit][Nodes][Dim][Defl][Loads][Mmt]  │ └─┘ └─┘ └─┘  │
│ Pitch   9  │ [R] [Util Off|SLS|ULS] [M|V|N|δ]     │              │
│ ...        │ [ULS-2▾]              [−][Norm][+]   │ DESIGN CHECK │
│            │ ┌────────────────────────────────┐   │ ┌──────────┐ │
│ MEMBER     │ │           Frame canvas         │   │ │ M1 Col L │ │
│ Raf 63020N │ │    + badges + axis indicator   │   │ │ Σ 0.91   │ │
│ Col 63020N │ │                                │   │ └──────────┘ │
│            │ └────────────────────────────────┘   │              │
│ SUPPORTS   │ Gable · Span 25.0 · Eave 6.0 · …    │ SERVICEABLY  │
│            │                                      │ Apex δy  …   │
│   270-320  │                  flex                │   320-400    │
└────────────┴──────────────────────────────────────┴──────────────┘
```

**Header (NEW, 52 px tall, full width, `bg_rail` background):**
- Logo square (22px, accent, radius 4) + "Portal Frame" wordmark Inter 13px Bold.
- Tab buttons (NOT `QTabWidget`): horizontal `QPushButton` row with property-driven styling. Active tab gets white text, weight 600, and a 2px accent underline. Tabs: Frame, Gravity, Wind, EQ, Crane, Defl, Combos.
- Flexible spacer.
- Status pill (right-aligned): JetBrains Mono 11px with a 7×7 glowing dot, colour-coded `accent`/`amber`/`red`. Text states: "Analysis complete" / "Members fail — review" / "Re-analyse".
- Ghost button "Export SpaceGass".
- Primary button "Run ▶" / "Re-analyse ▶" (label switches when output is stale).

**Left column (270–320 px, scrollable):**
- Content of the currently selected tab. Selected via a `QStackedWidget` swap driven by header tab clicks.
- Existing tab widget classes (`frame_tab.py`, etc.) become the stack pages. Their internal field arrangements stay; visual restyling lands automatically via the QSS Card pattern.
- Background `bg_inputs`; right border 1px white .06 hairline.

**Middle column (flex, scrollable below the toolbar):**
- **Canvas toolbar (NEW, persistent strip above the viewport).** Replaces the floating HUD entirely. Contains, left → right:
  - Title block: `Preview · ULS-2` (small dim caps) and below it `1.2G+Wu,x⁺ · description` (mono dim).
  - Separator.
  - `Fit`, `Nodes` toggles (LayerToggle pill style).
  - Layer toggles: `Dimensions`, `Deflection`, `Loads`, `Moment` (LayerToggle pill style with icon).
  - Separator.
  - `R` reactions toggle.
  - `Util` segmented: `Off` / `SLS` / `ULS`.
  - Diagram type segmented: `M` / `V` / `N` / `δ` (multi-select pills; the active subset maps directly onto the existing `hud.active_diagram_types: set[str]` that `_redraw_force_diagram` already consumes, so the toolbar replaces only the UI surface, not the redraw logic).
  - Load case selector dropdown (the prototype's `LoadCaseSelect` — green-tinted button showing `ULS-2 · 1.2G+Wu,x⁺ ▾`; dropdown panel lists each case with id, name, and description).
  - Right-pinned amplitude triplet: `[−] [Norm] [+]`. Operates on whichever diagram type is currently active.
  - Right edge: rail collapse toggle button `◀` / `▶`.
- **Viewport** below the toolbar — the existing `FrameCanvas` minus its case-selector strip and minus the floating HUD. Background `paper`, 8px radius, 1px white .06 hairline.
- **Bottom-left info strip overlaid on viewport** (per prototype): `Gable · Span 25.0 m · Eave 6.0 m · Ridge 8.97 m · α₁ 9.0° · α₂ 9.0°` in JetBrains Mono 10.5px mute. Live-updates from geometry inputs.
- **Bottom-left axis indicator** (per prototype) — small X/Y arrows. Already present in current canvas; keep.

**Right column (320–400 px, scrollable, COLLAPSIBLE):**
- Background `bg_rail`; left border 1px white .06 hairline.
- Content: Section 3.3 components.
- Collapse:
  - Toggle button on the canvas toolbar's right edge.
  - Animated to width 0 over 180 ms.
  - State persisted in `QSettings` (key: `ui/results_rail_collapsed`).
  - Collapse is presentation-only; nothing recomputes.

**HUD removal.** The floating HUD widget (`gui_qt/canvas/hud.py`) is deleted. Every control it owned moves to the canvas toolbar. Side effect: the VTK + Qt overlay corruption defence (the `render_window.EndEvent → hud.repaint()` observer) is no longer needed — removed in the same change.

### 3.3 Interactions

#### 3.3.1 Design-check rail content

**Envelope pills.** Top of rail. Read from `AnalysisOutput.uls_envelope: dict[str, EnvelopeEntry]`. Four pills displayed in a 2×2 grid: Max M+, Max M−, Max V, Max N(c). Each shows uppercase label, large value with unit, and a mono subline `combo · member · position`.

**Design-check cards (hybrid 4 + expand).**

Rationale: the topology has many sub-members after stiffener splits and crane brackets, but the prototype's 4-card layout is what makes the rail readable. We aggregate into 4 logical roles and let the user expand to see sub-member detail when they need it.

Aggregation: a new `analysis_runner.compute_member_aggregations()` helper takes `AnalysisOutput.design_checks` (list[MemberDesignCheck]) and produces 4 `LogicalMemberSummary` records:
- Col L: worst-utilisation column sub-member with x < apex_x
- Raf L: worst-utilisation rafter sub-member with x < apex_x
- Raf R: worst-utilisation rafter sub-member with x ≥ apex_x (hidden on mono-pitch)
- Col R: worst-utilisation column sub-member with x ≥ apex_x

Each `LogicalMemberSummary` carries:
- `role_label` (e.g. "Col L")
- `worst_check: MemberDesignCheck` (the sub-member driving the summary)
- `sub_checks: list[MemberDesignCheck]` (all sub-members of this role, for expand state)

Card layout per the prototype (`DesignCheckCard` in `pf-app.jsx`):
- Header row: `Mn` pill (status-coloured border, sg1 bg, mono 10.5px Bold) + role label (Inter 13px SemiBold ink) + worst sub-member's `section_name` (mono 10px mute) + status pill (Inter 11px Bold + 6px dot in status colour).
- Breakdown row (4 columns): `N/φN value`, `M/φMb value`, `V/φV value`, Σ-bar + numeric. Values from `util_axial`, `util_bending`, `util_shear`, `max(util_combined, util_mv)`.
- Footer row: `governing X · combo ULS-N` (mono 10px mute → dim) on the left; `AS/NZS 4600 · Cl 3.5.1` (or `Cl 3.3.5` if V+M dominates) on the right in status colour.
- FAIL strip: when status FAIL, a tinted red strip with an info icon and a remediation hint. Hint heuristic:
  - Bending-dominated: "Bending capacity exceeded — increase section, brace flange, or reduce span."
  - Shear-dominated: "Shear capacity exceeded — increase web thickness or stiffen."
  - Axial-dominated: "Axial capacity exceeded — check effective length or increase area."
- Expand state (click card): a sub-row list below the breakdown showing one mini-row per sub-member with its id, section_name, Σ, and combo. Sub-row click jumps the section selector (see 3.3.4).

Card states:
- Default: `sg2` bg, 1px white .05 border.
- Highlight (selected by clicking the matching badge OR hovered): status-tinted bg + status-coloured border. Border colour matches status (accent/amber/red).
- Failing: status colour overrides border tint when not highlighted, so a FAIL card always reads red.

**Serviceability rows.** Below the design-check cards. Read from `AnalysisOutput.sls_checks: list[SLSCheck]`. Each row: label + case pill (WIND / EQ / EQ_ULS) + actual value (mm) coloured by status + limit text (`L/250`, `h/150`) + ratio progress bar + numeric ratio coloured by status. Status calc: ratio > 1.0 = FAIL, > 0.95 = WARN, else PASS.

#### 3.3.2 Member badges on canvas

`Mn` pills rendered at each logical member's midpoint (after aggregation). 4 badges normally (3 on mono — M3 hidden).

- **Anchor:** world coordinates. Reuse `WorldAnchoredLabel`; add a `clickable=True` mode that emits a `clicked` signal and stops the event from propagating to the VTK interactor.
- **Visual:** mono 10.5px Bold, padding 2×6, `sg1` bg, 1px status-coloured border, radius 3. Matches the rail card's badge.
- **Click:** `member_badge_clicked(role_id)` signal from canvas. App slot scrolls the right rail to the matching card and applies the highlight state. Click an already-highlighted badge clears the highlight.
- **Hover:** show `MemberBanner` floating overlay anchored top-left of canvas. Banner shows: `Mn` pill, role label, Σ value, governing component, combo, status colour, and `AS/NZS 4600 Cl X.X.X`. Banner has a 200 ms grace period after hover-out so the user can cross to it. Banner has a × close button.
- **Stale results:** when inputs change and `_last_output` is invalidated, badges fade to grey (status-unknown).

#### 3.3.3 Gable ↔ mono morph

Wraps the existing `_on_roof_type_changed` → `render_requested.emit()` flow in a 600 ms eased animation.

- **Mechanism:** `QPropertyAnimation` on a `morphT: 0.0 → 1.0` float property of `FrameCanvas`. Each tick interpolates the apex node position (and, on mono, the right-rafter node position) between the gable and mono endpoints. Render the frame at each interpolated position.
- **Easing:** cubic ease-in-out (matches the prototype's `k < 0.5 ? 2k² : 1 - (-2k+2)²/2`).
- **What is animated:** the frame geometry (member lines + nodes). Force diagrams, deflection, loads overlay, ULS/SLS overlay, member badges, info strip all clear at morph start and re-appear at morph end. Analysis is not re-run during the morph — it's deferred until the morph completes.
- **Rapid toggling:** if `_on_roof_type_changed` fires while a morph is running, cancel the in-flight animation and restart from the current `morphT` toward the new target (no snap).
- **No skip option in v1** — the 600 ms duration is fast enough.

#### 3.3.4 Section-card click-through

Clicking a design-check card (header area, not the expand region) emits `section_clicked(role)`. The app routes this to the Frame tab:
- Frame tab focuses the corresponding section combobox: `Col L` / `Col R` cards both target the Column combobox; `Raf L` / `Raf R` cards both target the Rafter combobox. (Section selection in the current Frame tab is per-side-type, not per-side — column has one combobox for both legs, rafter has one for both slopes.)
- Selects all text in the combobox line edit so the user can type-to-replace.
- If the Frame tab isn't the current tab, switch to it first.

Pure UX polish, no backend touched.

## 4. Backward Compatibility

- `gui/` (Tk) — completely untouched. Tk freeze remains in effect until 2026-08-25.
- `analysis_runner.compute_member_aggregations()` is additive — existing callers of `build_request`, `run_pynite_analysis`, etc. unchanged.
- `QSettings` keys are new (`ui/results_rail_collapsed`); no existing key migration needed.
- All other Qt UI behaviour (analysis, export, save/load) unchanged.

## 5. Testing

- **Unit:** `compute_member_aggregations()` gets pytest coverage — given a synthetic `AnalysisOutput` with N sub-members, verify it produces 4 (or 3 for mono) `LogicalMemberSummary` records with the worst sub-member correctly identified per role.
- **GUI smoke:** existing smoke pattern (`run_gui_qt`, wait, check process alive, grep stderr for Traceback) extended to verify the new shell launches without exceptions on initial render.
- **Visual:** manual — launch the GUI, switch between tabs, toggle the rail, click badges, hover for banner, toggle Gable↔Mono, verify the animation is smooth and analysis re-runs at the end.
- **No new fixtures or test data needed.**

## 6. Files Inventory

**New files:**

| Path | Purpose |
|---|---|
| `gui_qt/fonts/Inter-{Regular,Medium,SemiBold,Bold}.ttf` | Bundled font files |
| `gui_qt/fonts/JetBrainsMono-{Regular,Medium,SemiBold}.ttf` | Bundled font files |
| `gui_qt/widgets/header_bar.py` | Top header: logo, tab buttons, status pill, action buttons |
| `gui_qt/widgets/canvas_toolbar.py` | Persistent toolbar above viewport |
| `gui_qt/widgets/results_rail.py` | Right rail container + scrolling + collapse |
| `gui_qt/widgets/design_check_card.py` | Single member card (pill, breakdown, footer, FAIL strip, expand) |
| `gui_qt/widgets/envelope_pill.py` | Single envelope pill |
| `gui_qt/widgets/serviceability_row.py` | Single SLS row |
| `gui_qt/widgets/member_banner.py` | Floating banner on badge hover |
| `gui_qt/widgets/info_strip.py` | Bottom-left canvas overlay (Gable · Span · Eave …) |
| `gui_qt/canvas/member_badges.py` | Manages Mn badge widgets keyed off aggregation |

**Modified files:**

| Path | Change |
|---|---|
| `gui_qt/theme.py` | Rewrite COLORS, FONT, FONT_MONO, QSS_MAIN per Section 3.1 |
| `gui_qt/canvas/world_label.py` | Add `clickable` mode + `clicked` signal |
| `gui_qt/canvas/frame_canvas.py` | Remove HUD construction; remove case-selector strip; wire badge clicks; add `morphT` property + animator; refactor redraw path to render interpolated geometry |
| `gui_qt/canvas/frame_render.py`, `gui_qt/canvas/force_diagrams.py`, etc. | Switch hardcoded colours to `COLORS` tokens where applicable |
| `gui_qt/app.py` | Replace `QTabWidget` with header + `QStackedWidget`; wire signals between header/canvas-toolbar/badge/rail/inputs |
| `gui_qt/analysis_runner.py` | Add `compute_member_aggregations()` helper |
| `gui_qt/tabs/frame_tab.py` | Accept `focus_section(role)` slot for click-through |
| `run_gui_qt.py` | Register bundled fonts via `QFontDatabase.addApplicationFont()` before `QApplication` is created |
| `build.spec` | Add `gui_qt/fonts/` to PyInstaller `datas` |
| `CLAUDE.md` | Document the new shell (header / canvas toolbar / right rail) and the aggregation helper |
| `docs/ARCHITECTURE.md` §13 | Note the UI redesign as a milestone (M9?), update presentation-layer description |

**Deleted files:**

| Path | Reason |
|---|---|
| `gui_qt/canvas/hud.py` | Replaced by the canvas toolbar; HUD no longer exists |

## 7. Execution Plan Outline

The implementation plan (written next by writing-plans) should follow these natural seams, each a separately committable chunk:

1. **Tokens & fonts.** Bundle fonts, rewrite `theme.py`, register fonts at startup, bundle them in `build.spec`. App launches with new look but old layout. Visual sanity check.
2. **Layout shell.** New header, new canvas toolbar, three-column body, HUD removal, collapsible rail (empty placeholders), info strip. App launches with new look + new shell; right rail empty.
3. **Rail content & aggregation.** `compute_member_aggregations()` + envelope pills + design-check cards (4 headline, no expand yet) + serviceability rows. Right rail now alive.
4. **Card expand + section click-through.** Sub-member detail rows; click-through to Frame tab section combobox.
5. **Member badges + hover banner.** `clickable` mode in `WorldAnchoredLabel`, `member_badges.py`, banner widget, signal wiring.
6. **Gable ↔ mono morph.** `morphT` property + animator + interpolated render; clear/restore overlays around morph.
7. **Docs.** CLAUDE.md + ARCHITECTURE.md §13 updates; tag `qt-m9-complete` (if we want this to be M9).

## 8. Open Decisions Deferred to Implementation

- Exact dimensions of the header logo and the canvas toolbar height (start with 52 px / 44 px per the prototype and tune).
- Whether the canvas toolbar wraps on narrow windows or scrolls horizontally (probably wraps; verify when implementing).
- Exact threshold for "WARN" status on serviceability rows (prototype uses ratio > 0.95; matches design-check; OK to keep).

## 9. Risks

- **Refactor risk in `app.py`:** swapping `QTabWidget` for header + `QStackedWidget` re-routes most signal connections through new wiring. Mitigated by doing it as its own chunk (step 2) with the existing rail empty.
- **Performance of morph animation:** rendering the frame at 60 Hz for 600 ms requires the redraw path to be cheap. The existing `render_topology` path is already fast (no FEM during morph); should be fine. If not, fall back to a snap (no animation).
- **Aggregation logic with crane brackets and stiffener splits:** worst-sub-member selection is straightforward but needs care when a role has zero sub-members in `design_checks` (e.g. NO_DATA cases). Plan: a role with zero passing checks shows as NO_DATA in grey, never crashes.
