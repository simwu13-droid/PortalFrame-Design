# Qt M7 — Canopy Port — Design Spec

**Date:** 2026-05-22
**Branch:** `feature/qt-ui-foundation` (continuing after the M6 feature-parity block)
**Status:** APPROVED — open questions resolved (§3); ready for plan.
**Traceability:** PRD §2.1, §4.1 (FR-GEO-6/7/8), FR-LOAD-18, FR-SLS-1; ARCHITECTURE §13.

---

## Summary

M7 brings the **canopy feature to parity in the Qt UI** (`portal_frame/gui_qt/`).
The canopy is a single cantilever rafter member projecting outward from an
attach point on a column to a free tip; left and right are independently
enabled, on **gable and monopitch** frames.

The canopy is **already fully implemented in the shared domain core** and in
the **Tk UI** — see the 2026-05-15 canopy design spec. M7 is therefore a
**UI port**: it surfaces existing backend capability in the Qt UI. The one
exception is the mono-roof canopy path (§3 D4), which the domain supports
structurally but has only been exercised for gable — M7 verifies it.

M7 ships under a single `qt-m7-complete` tag.

---

## Current state audit

What already exists for canopy in the Qt port:

| Area | State |
|---|---|
| Domain: `CanopyConfig`, `PortalFrameGeometry.canopy_left/right`, `_attach_canopies()` | **Done** (shared core). |
| Domain: `standards/wind_canopy.attached_canopy_cpn()`, `WindCase.canopy_loads` | **Done** (shared core). |
| Domain: `serviceability` canopy-tip check, `SLSCheck.side` | **Done** (shared core). |
| Qt **Wind tab — Canopy sub-tab** (`tabs/wind_tab.py`, `dialogs/wind_surface_panel.py`) | **Done** — `enable_canopy()`/`disable_canopy()`, per-side Ka/Cp,n/pnet table, hc/h & hc/wc ratio labels, `_auto_generate_canopy_coeffs()`, `_recalc_canopy()`. Sub-tab hidden until a side is enabled. |
| Qt **Frame tab canopy inputs** | **Missing** — `tabs/frame_tab.py` has zero canopy code. |
| Qt **analysis wiring** (`analysis_runner.py`) | **Missing** — canopy configs never reach `PortalFrameGeometry`; the Wind tab currently passes `canopy_left=None, canopy_right=None`. |
| Qt **canvas rendering** (member tint, tip dimension, canopy load arrows, tip SLS badge) | **Missing / partial** — `canvas/sls_overlay.py` references canopy; the rest do not. |
| Qt **persistence** (`persistence.py`) | **Missing** — `CanopyConfig` not round-tripped in `collect_config_qt` / `apply_config_qt`. |

**Consequence:** M7's real work is the Frame tab inputs, the analysis wiring
that feeds the canopy into the topology, the canvas rendering, and the
persistence round-trip. The wind-coefficient UI is already built and only
needs to be **driven** by a real Frame-tab canopy toggle.

---

## Goals

1. Reach **100% canopy parity** between the Qt UI and the Tk UI, on gable and mono frames.
2. **No backend changes expected** — reuse `CanopyConfig`, `_attach_canopies()`,
   `wind_canopy`, `serviceability` as the Tk app uses them. The single permitted
   exception: if the mono-roof canopy path (D4) surfaces a genuine domain
   defect, M7 fixes it with a minimal, tested change.
3. Drive the existing Qt Wind-tab Canopy sub-tab from a real Frame-tab toggle
   via the established `enable_canopy()` / `disable_canopy()` API.
4. Round-trip `CanopyConfig` through the JSON config so saves move freely
   between the Tk and Qt apps (one schema).
5. Keep the M5/M6 signal-wiring contract: canopy changes are
   **topology-changing** → clear stale results + re-render.
6. Keep the test suite green; add focused Qt tests per sub-area, including a
   mono-roof canopy test.
7. Respect the file-size budget (≤600-line warn); split if a file would breach it.

## Non-goals (M7)

- Member optimiser (M8).
- Propped canopy, canopy stiffener segments (domain v2+, not built).
- New wind/SLS/CFS *behaviour* — M7 surfaces existing capability only.
- Tk app changes — Tk is read-only during M7.

---

## §1 — Parameter & data reference

`CanopyConfig` (shared, unchanged):

| Field | Meaning |
|---|---|
| `enabled` | side on/off |
| `attach_height` | m above base; `0 < x ≤ eave_height` |
| `projection` | m horizontal — **this is the canopy width `wc`** used by `attached_canopy_cpn(wc=…)` |
| `pitch_deg` | +ve = tip falls away from the building |
| `section_name` | CFS section |
| `le_factor` | `Le = le_factor · 2 · projection` for the CFS check |

Derived: `tip_height = attach_height − projection · tan(pitch_deg)`.

Parameter linkage (must be preserved, per CLAUDE.md "Canopy Configuration"):
`h` = mean roof height = `(eave_height + ridge_height)/2` (not eave alone);
`wc` = `projection`. Changing any canopy geometry must refresh both the
Wind-tab Cp,n table and the hc/h, hc/wc ratio labels.

---

## §2 — Locked decisions (parity-obvious)

| # | Decision | Rationale |
|---|---|---|
| L1 | Canopy inputs live inline in the Frame tab **GEOMETRY** group, one collapsible block per side. | Matches Tk; keeps geometry grouped. |
| L2 | Per side: `Enable` checkbox + attach height, projection, pitch, section combo, Le factor. Fields hidden until enabled. | Matches Tk + `CanopyConfig`. |
| L3 | A live derived label shows `tip_height` and a head-clearance state (warn < 2.1 m). | Matches Tk `_make_tip_updater`. |
| L4 | Hard-error validation: `attach_height > eave_height` or `≤ 0` → red field, block analyse. | Matches Tk + 2026-05-15 spec §2. |
| L5 | Enabling a side calls the existing `wind_tab.enable_canopy(side, cfg)`; disabling calls `disable_canopy(side)`. The Canopy sub-tab shows/hides itself. | The wind-side API already exists. |
| L6 | Canopy SLS tip-deflection limit fields (`wind P/120`, `EQ P/240`) appear in the Frame tab, visible only when ≥1 canopy is enabled. | Matches Tk; feeds the existing `serviceability` check. |
| L7 | A canopy change is **topology-changing** → `_clear_stale_results()` + `render_requested`. | Same contract as supports/crane (M6 D4). |
| L8 | `CanopyConfig` round-trips through the existing JSON schema via `collect_config_qt` / `apply_config_qt`; same keys as the Tk config so files interchange. | One config, both UIs (M6 D7). |
| L9 | Canopy members render from the topology like any member; M7 adds only canopy-specific styling/annotation. | `render_frame` already iterates all members. |
| L10 | Ships under one `qt-m7-complete` tag. | Milestone cadence. |

---

## §3 — Resolved scope decisions (user-approved 2026-05-22)

| # | Question | Decision |
|---|---|---|
| **D1** | Canvas dimension fidelity | **Full leader-dimension parity** — port the Tk canopy leader dimension in full: projection and tip-height dimensions, arrow line + two extension lines that stretch dynamically during drag, draggable label. |
| **D2** | Canopy load arrows | **Full canopy load arrows** — render canopy gravity arrows (gravity builders currently skip non-rafter members) and canopy wind UDLs from `case.canopy_loads`. |
| **D3** | Tip-deflection SLS badge | **Badge on canvas** — draggable badge near the tip showing the actual deflection ratio (e.g. `P/187`), green/red by pass/fail, via `sls_overlay.py`. |
| **D4** | Roof scope | **Gable and monopitch** — canopy inputs are available for both roof types. The domain `_attach_canopies()` attaches to a column and both roof types have two columns, so it is expected to work; M7 verifies the mono path end-to-end and fixes the domain only if a real defect surfaces (Goal 2 exception). |

---

## §4 — Frame tab — canopy inputs

New in `gui_qt/tabs/frame_tab.py`, inside the GEOMETRY group:

```
GEOMETRY
  … span, eave, pitches, bay, building depth, roof type …
  [✓] Left canopy
        Attach height [____] m     Projection (wc) [____] m
        Pitch         [____] °     Section         [______ ▾]
        Le factor     [____]
        ↳ Tip height: 5.79 m   ✓ clearance ok
  [ ] Right canopy   (fields hidden until ticked)
```

- Each side is a checkbox-gated sub-widget; toggling visibility mirrors the
  existing stiffener-editor show/hide pattern.
- The derived tip-height label updates live on edits to attach height,
  projection, pitch (the label updates immediately; canvas redraw is debounced
  through the existing render timer).
- `get_inputs()` returns `canopy_left` / `canopy_right` as `CanopyConfig`
  instances (disabled sides return a disabled config or `None`).
- On enable/disable, `frame_tab` emits a signal the app routes to
  `wind_tab.enable_canopy(side, cfg)` / `disable_canopy(side)` and to
  `_clear_stale_results` + `render_requested` (L7).
- Canopy inputs are available for **both gable and mono** roof types (D4).

SLS limit block (Frame tab, after apex/drift limits, shown only with ≥1 canopy):
`Canopy tip deflection   wind P/[120]   EQ P/[240]`.

**File-size note:** `gui_qt/tabs/frame_tab.py` is already near budget. If the
canopy block pushes it past ~600 lines, extract the canopy sub-widget into
`gui_qt/widgets/canopy_inputs.py` (one `CanopyInputs(QWidget)` per side).

---

## §5 — Analysis wiring

`gui_qt/analysis_runner.py`:
- `build_request(...)` gains `canopy_left=` / `canopy_right=` kwargs (default
  `None`), passed through to `PortalFrameGeometry(canopy_left=…, canopy_right=…)`
  so `to_topology_with_sections()` runs `_attach_canopies()`.
- `gui_qt/app.py` `_on_render` / `_on_analyse` read the Frame tab's canopy
  configs and pass them into `build_request`.
- The Wind tab's internal geometry builder MUST stop hard-coding
  `canopy_left=None, canopy_right=None` — it should read the live canopy
  configs (it already receives them via `enable_canopy`).

No solver, combination, writer, or check code changes — those iterate the
topology generically and pick up canopy members automatically.

---

## §6 — Canvas rendering

`gui_qt/canvas/`:
- **Member tint by role** — `frame_render.py`: canopy members (`role=="canopy"`)
  drawn in a distinct tint so they read as canopies, not rafters.
- **Leader dimensions** — `dimensions.py`: full Tk-parity canopy leader
  dimensions (D1) — projection and tip-height, each with an arrow line, two
  extension lines that stretch during drag, and a draggable label. Tip-height
  label turns red when `tip_height < 2.1 m`.
- **Canopy load arrows** — `load_arrows*.py` (D2): extend the gravity-arrow
  builders to cover canopy members (currently filtered out by `role=="rafter"`)
  and render `case.canopy_loads` wind UDLs. The `ArrowSpec`/`LabelSpec`
  `category` literal gains/handles a canopy classification as needed.
- **Tip SLS badge** — `sls_overlay.py` (D3): draggable canopy tip-deflection
  badge near the tip node; complete the partial hook already present.
- **ULS overlay** — canopy members are coloured by `MemberDesignCheck`
  automatically (generic per-member overlay); verify only.

---

## §7 — Persistence

`gui_qt/persistence.py`:
- `collect_config_qt(app)` writes `canopy_left` / `canopy_right` (all
  `CanopyConfig` fields) and the canopy SLS limit ratios.
- `apply_config_qt(app, dict)` restores them, re-enabling the Frame-tab
  toggles and the Wind-tab sub-tab.
- Keys MUST match the Tk schema (`io/config.py`) so a config saved in Tk
  opens in Qt and vice-versa (L8). Verify against `io/config.py`.

---

## §8 — Signal wiring (M7 additions)

| Source | Effect |
|---|---|
| Frame-tab canopy enable/disable | `wind_tab.enable_canopy/disable_canopy` + `_clear_stale_results` + `render_requested`. |
| Frame-tab canopy geometry edit | `render_requested` (debounced) → re-render topology; refresh Wind-tab Cp,n table + ratio labels. |
| Frame-tab canopy SLS limit edit | `_clear_stale_results` only (limits affect pass/fail display, not the model). |

---

## §9 — Testing

Add focused Qt tests (pytest-qt / `qtbot`):

| File | Coverage |
|---|---|
| `test_gui_qt_canopy_frame_tab.py` | enable/disable toggles field visibility; `get_inputs()` returns correct `CanopyConfig`; tip-height label; hard-error validation. |
| `test_gui_qt_canopy_wiring.py` | enabling a canopy makes `build_request` produce a topology with a `role=="canopy"` member; Wind-tab sub-tab becomes visible; **mono-roof canopy** produces a valid topology and solves. |
| `test_gui_qt_canopy_persistence.py` | `CanopyConfig` round-trips through `collect_config_qt`/`apply_config_qt`; a Tk-saved config with a canopy opens in Qt. |
| `test_gui_qt_canopy_canvas.py` | canopy member rendered + tinted; leader dimensions present; canopy load arrows present; tip SLS badge present. |

If D4 verification finds a domain defect on the mono path, add the matching
backend regression test alongside the fix.

Existing suite stays green.

---

## §10 — File budget

| File | Risk | Action |
|---|---|---|
| `gui_qt/tabs/frame_tab.py` | near 600 | Extract `widgets/canopy_inputs.py` if the canopy block breaches the budget (§4). |
| `gui_qt/analysis_runner.py` | low | small kwarg additions. |
| `gui_qt/canvas/dimensions.py` | med | the full leader dimension (D1) is non-trivial; monitor, split if needed. |
| `gui_qt/canvas/frame_render.py`, `load_arrows*.py`, `sls_overlay.py` | low–med | canopy-specific additions; monitor. |
| `gui_qt/persistence.py` | low | key additions. |

---

## §11 — Manual verification checklist

1. Enable left canopy on a gable frame → fields appear, tip-height label updates live.
2. Frame redraws with the canopy member, distinctly tinted; projection + tip-height leader dimensions show under `[DIM]` and drag correctly.
3. Wind tab → Canopy sub-tab appears; Cp,n table populates; ratios reflect hc/h, hc/wc.
4. Load arrows show canopy gravity + wind UDLs for the relevant cases.
5. Analyse → canopy member appears in diagrams; ULS overlay colours it; SLS tip badge shows a ratio and is draggable.
6. Save config → reopen → canopy restored (Frame tab + Wind sub-tab).
7. Open the same config in the Tk app — canopy identical (schema parity).
8. **Mono-roof:** switch roof type to mono, enable a canopy → topology builds, frame renders, analysis solves, checks report.
9. Stress: both canopies + crane + stiffeners + partial supports together.
10. `attach_height > eave_height` → red field, analyse blocked.