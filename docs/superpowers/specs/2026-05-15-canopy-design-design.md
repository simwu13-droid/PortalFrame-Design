# Canopy Design Feature — Design Spec
**Date:** 2026-05-15
**Status:** Approved for implementation

## Overview

Add cantilever canopy support to the portal frame generator. A canopy is a single rafter member that extends horizontally outward from either or both eave columns, stepping down from an attach point on the column to a free tip. The feature integrates fully with the existing PyNite solver, SpaceGass export, NZS 1170.2 wind generation, AS/NZS 4600 CFS checks, and SLS serviceability checks.

**In scope (v1):**
- Left and/or right cantilever canopy, independently enabled
- Gable frames only (mono-roof: v2)
- Attach height anywhere on column (user enters absolute height, validated ≤ eave height)
- Tip defined by projection (m) + pitch angle (°, positive = falls away from building)
- Auto wind loads from NZS 1170.2 §B.4 (attached canopies), with manual override fallback for out-of-range geometry
- Full PyNite FEM analysis, ULS/SLS envelopes, CFS checks, SpaceGass export
- New SLS canopy tip deflection check (P/120 wind, P/240 EQ by default)
- Preview canvas rendering with distinct member tint, tip clearance dimension, draggable badge

**Out of scope (v2+):**
- Propped canopy (post at tip)
- Canopy stiffener segments
- Crane interaction with canopy
- Mono-roof canopy

---

## Decisions

| # | Question | Decision |
|---|---|---|
| 1 | Scope | Standard — cantilever, both sides, auto wind from §B.4 |
| 2 | Attachment | Absolute `attach_height` (m above base); error if > eave or ≤ 0; warning if tip < 2.1 m |
| 3 | Tip geometry | `projection` (m) + `pitch_deg` (°); `tip_height` derived |
| 4 | GUI placement | Inline checkbutton-toggle inside GEOMETRY section on Frame tab |
| 5 | Wind | Auto from NZS 1170.2 §B.4, manual fallback for out-of-range |
| 6 | SLS check | New `canopy_tip_dy` metric, `P/120` wind, `P/240` EQ, `side` field added to `SLSCheck` |

---

## §1 — Architecture

Canopy is a **geometry-level feature** — `PortalFrameGeometry` gains two `CanopyConfig` fields; the topology builder adds canopy nodes/members to `FrameTopology`. Downstream layers (PyNite, combinations, CFS checks, SpaceGass writer) handle canopies automatically because they iterate topology generically.

New code is required only in:
1. `models/geometry.py` — `CanopyConfig` dataclass, two fields on `PortalFrameGeometry`, `_attach_canopies()` topology builder pass
2. `standards/wind_nzs1170_2.py` — `attached_canopy_cpn()` §B.4 lookup, `WindCase.canopy_loads` field
3. `analysis/results.py` + `standards/serviceability.py` — `canopy_tip_dy` SLS metric, `side` field on `SLSCheck`
4. `gui/tabs/frame_tab.py` — canopy input blocks, SLS limit fields
5. `gui/canvas/frame_render.py` + `gui/canvas/loads.py` — member tint by role, UDL arrows, tip badge
6. `gui/persistence.py` — round-trip `CanopyConfig` in JSON config

Zero changes to: `io/spacegass_writer.py`, `solvers/pynite_solver.py`, `analysis/combinations.py`.

---

## §2 — Data Model

### `CanopyConfig` (new dataclass in `models/geometry.py`)

```python
@dataclass
class CanopyConfig:
    enabled: bool = False
    attach_height: float = 0.0      # m above base; must be 0 < x <= eave_height
    projection: float = 2.4         # m, horizontal
    pitch_deg: float = 5.0          # positive = tip falls away from building
    section_name: str = ""          # e.g. "63020N"
    le_factor: float = 1.0          # multiplier on (2 × projection); Le = le_factor × 2 × projection
    wind_mode: str = "auto"         # "auto" | "manual"
    manual_cpn_upper: float = 0.0   # used when wind_mode="manual" or out-of-range
    manual_cpn_lower: float = 0.0

    @property
    def tip_height(self) -> float:
        import math
        return self.attach_height - self.projection * math.tan(math.radians(self.pitch_deg))
```

### `PortalFrameGeometry` additions

```python
canopy_left: CanopyConfig = field(default_factory=CanopyConfig)
canopy_right: CanopyConfig = field(default_factory=CanopyConfig)
```

### Validation (in `__post_init__` or `validate()`)

| Condition | Behaviour |
|---|---|
| `attach_height > eave_height` | Hard error |
| `attach_height <= 0` | Hard error |
| `projection <= 0` | Hard error |
| `tip_height <= 0` | Hard error (would go below ground) |
| `tip_height < 2.1 m` | Soft warning only |
| `section_name == ""` AND `enabled == True` | Hard error at generate-time only (not `__post_init__` — default disabled state has empty section) |
| `pitch_deg` outside `[-45, 45]` | Hard error |

### `Member` role field (in `models/geometry.py`)

```python
@dataclass
class Member:
    id: int
    node_start: int
    node_end: int
    section_id: int
    role: str = "rafter"   # "column" | "rafter" | "canopy" | "crane_post"
```

Role drives: effective length selection in CFS checks, member tint colour in canvas renderer.

### `FrameTopology` additions

```python
canopy_member_ids: dict[str, int]   # {"left": mid, "right": mid}
canopy_tip_node_ids: dict[str, int] # {"left": nid, "right": nid}

def has_canopy(self, side: str) -> bool:
    return side in self.canopy_member_ids
```

---

## §3 — Topology Builder

### Pipeline order

```
to_topology()
  → _build_gable_topology()        # 5 nodes, 4 members
  → _apply_stiffener_segments()    # split rafters/columns by stiffener layout
  → _insert_crane_brackets()       # split columns at crane rail height
  → _attach_canopies()             # NEW: split columns at attach_height, add tip node + canopy member
```

### `_attach_canopies()` logic

For each enabled side:

1. **Resolve attach node** — if `attach_height == eave_height`, reuse the existing eave node (no column split). Otherwise call `_split_member_at_y()` (factored out from `_insert_crane_brackets()`) on the column member that spans the attach height. This produces an upper-column and lower-column sub-member and a new attach node.

2. **Create tip node** — at `(eave_x ± projection, tip_height)`. Assign next available node ID (after crane bracket IDs, if any).

3. **Create canopy member** — from attach node → tip node, `role="canopy"`, `section_id` mapped to `canopy_cfg.section_name`.

4. **Populate `topology.canopy_member_ids[side]`** and `topology.canopy_tip_node_ids[side]`.

### Node ID allocation (gable, no crane)

| Node | ID |
|---|---|
| Left base | 1 |
| Right base | 2 |
| Left eave | 3 |
| Right eave | 4 |
| Ridge | 5 |
| Left attach (if attach_height < eave_height) | 6 |
| Left tip | 7 (or 6 if attach = eave) |
| Right attach (if needed) | next |
| Right tip | next |

Crane bracket IDs (6, 7 for gable) push canopy IDs higher when both features are active.

---

## §4 — Wind Module

### §B.4 lookup table

**⚠ IMPORTANT:** The coefficient values below are illustrative. The first implementation task is to transcribe the actual §B.4 table from the reference doc at `C:\Users\CadWork4\Formsteel\Formsteel Engineers - Documents\Simon\_3.0 NZS & REFERENCE DOCUMENTS\STANDARDS - Loading ASNZS1170\` before writing any code. The actual §B.4 (or equivalent clause in the 2021 amendment) values must be used.

New function `attached_canopy_cpn()` in `standards/wind_nzs1170_2.py`:

```python
def attached_canopy_cpn(
    hc: float,               # attach height (m above base — underside of canopy)
    h: float,                # building eave height
    canopy_pitch_deg: float,
    wind_direction: str,     # "windward" | "leeward" | "parallel"
) -> tuple[float, float, bool]:
    """
    Returns (Cp,n_upper, Cp,n_lower, in_range).
    Bilinear interpolation over hc/h and pitch.
    in_range=False when geometry is outside table coverage.
    """
```

Coverage: `hc/h` ∈ [0.5, 1.0], `pitch_deg` ∈ [0°, 30°]. Outside this range → `in_range=False`.

### Wind direction mapping to 8 cases

| Case | Wind from | Left canopy | Right canopy |
|---|---|---|---|
| W1, W2 (θ=0°) | left | windward | leeward |
| W3, W4 (θ=180°) | right | leeward | windward |
| W5–W8 (θ=90°/270°) | end | parallel | parallel |

**Parallel wind treatment**: when wind is parallel to the canopy axis, §B.4 provides reduced Cp,n values (typically 20–40% of the windward case). If §B.4 does not tabulate a parallel-wind row, use a conservative fallback of 50% of the windward Cp,n for that geometry. Mark `in_range=False` so the GUI shows the derived value is a fallback. This is to be resolved definitively against the actual §B.4 text during implementation.

### New fields on `WindCase` and `CanopyWindLoad`

```python
@dataclass
class CanopyWindLoad:
    side: str            # "left" | "right"
    pressure_kpa: float  # signed, +ve = uplift normal to canopy; = (Cp,n_upper - Cp,n_lower) * qu
    in_range: bool       # False → manual override was used

@dataclass
class WindCase:
    ...existing...
    canopy_loads: list[CanopyWindLoad] = field(default_factory=list)
```

### Manual override fallback

When `in_range=False` **or** `canopy_cfg.wind_mode == "manual"`, `Cp,n_upper` and `Cp,n_lower` are read from `canopy_cfg.manual_cpn_upper/lower`. The GUI highlights the out-of-range case in red and reveals manual input fields.

### Wind tab GUI

Per-case, when canopies enabled:
```
Left canopy:   Cp,n_upper = +0.50  Cp,n_lower = -0.60  net = −1.10 kPa  (auto)
Right canopy:  Cp,n_upper = +0.20  Cp,n_lower = -0.30  net = −0.50 kPa  (auto)
```
Out-of-range rows: red background, manual input fields unlocked.

### PyNite load application

In `_apply_loads()`, iterate `case.canopy_loads`:
```python
udl_kN_per_m = cload.pressure_kpa * bay_spacing
model.add_member_dist_load(f"M{canopy_member_id}", "Fy",
    udl_kN_per_m, udl_kN_per_m, direction="Local")
```

---

## §5 — Analysis Pipeline

### PyNite solver

No structural changes. Canopy nodes/members appear in the FEM model automatically.

`topology.canopy_member_ids` used by load applicator to find the correct member ID without string matching.

### Combinations

No changes. `combine_case_results()` and `compute_envelope_curves()` operate station-by-station across all members.

### CFS design checks

In `check_member()`, read `member.role` to select effective length:
- `"column"` → `col_Le`
- `"rafter"` → `raf_Le`
- `"canopy"` → `Le = canopy_cfg.le_factor * 2.0 * canopy_cfg.projection`
  - `le_factor` defaults to `1.0`. The `2×` is the theoretical fixed-free cantilever effective length factor; `le_factor` lets the engineer reduce it when purlins/cladding provide lateral restraint.
  - Example: 2.4 m projection, `le_factor=1.0` → `Le = 4.8 m`; with restraint `le_factor=0.7` → `Le = 3.36 m`
  - GUI label: **Le factor** (default 1.0). Tooltip: `Le = factor × 2 × projection`.

### Serviceability — new `canopy_tip_dy` metric

New function in `standards/serviceability.py`:

```python
def check_canopy_tip_deflection(
    case_result: CaseResult,
    topology: FrameTopology,
    side: str,
    ratio: float,
    is_eq: bool,
) -> SLSCheck:
    tip_node_id = topology.canopy_tip_node_ids[side]
    canopy_mid = topology.canopy_member_ids[side]
    # dy at the last station of the canopy member (tip)
    projection_m = _canopy_projection_m(topology, side)
    ...
    return SLSCheck(
        metric="canopy_tip_dy",
        side=side,
        deflection_mm=dy_mm,
        ratio=ratio,
        actual_ratio=projection_m * 1000 / abs(dy_mm) if dy_mm else 9999,
        limit_mm=projection_m * 1000 / ratio,
        reference_symbol="P",
        controlling_combo=combo_name,
    )
```

`SLSCheck` gains optional `side: str | None = None` field.

Default limits: wind `P/120`, EQ `P/240`. User-editable in Frame tab (visible only when ≥ 1 canopy enabled).

Wired in `analysis_runner.py::_run_design_checks()`:
```python
for side in ("left", "right"):
    if topology.has_canopy(side):
        for is_eq in (False, True):
            ratio = app.canopy_tip_ratio_eq.get() if is_eq else app.canopy_tip_ratio_wind.get()
            sls_checks += [check_canopy_tip_deflection(..., side=side, ratio=ratio, is_eq=is_eq)]
```

---

## §6 — GUI

### Frame tab — GEOMETRY section additions

```
[✓] Enable left canopy
    Attach height [6.0] m      Projection [2.4] m
    Pitch         [5]°         Section    [63020N ▾]
    Le factor     [1.0]        Wind mode  (•)Auto ( )Manual
    ↳ derived label: "Tip height: 5.79 m  ✓ head clearance ok"

[ ] Enable right canopy
    (same 6 fields, hidden until ticked)
```

SLS limit block (below existing apex/drift limits, visible only when canopy active):
```
Canopy tip deflection   wind: P/[120]   EQ: P/[240]
```

Toggle behaviour: same as `_on_stiffeners_enabled_change` — `pack()` / `pack_forget()` on the input sub-frame. Tip height label updates live via `trace` on `projection`, `pitch_deg`, and `attach_height` vars.

Validation: red field + disabled Generate button on hard errors; yellow warning label on soft (clearance).

### Wind tab additions

Per-case panel gains canopy pressure summary rows (described in §4).

---

## §7 — Preview Canvas

### Member tint by role

In `frame_render.py`:
```python
ROLE_COLORS = {
    "column": "#5ad",
    "rafter": "#5ad",
    "canopy": "#7bcfee",
    "crane_post": "#5ad",
}
```

### Tip clearance dimension (DIM overlay)

When `[DIM]` is on, show tip height as a draggable vertical dimension near the tip node. Red if `< 2.1 m`.

### Canopy UDL arrows

`draw_loads()` in `loads.py` iterates `case.canopy_loads` and calls `_draw_udl_segment()` for each, arrows oriented normal to the canopy member direction.

### SLS tip deflection badge

One draggable badge per active canopy, positioned near the tip node. Shows actual achieved ratio (e.g. `P/187`). Green ≤ limit, red > limit. Uses existing `_label_partners` mechanism.

### ULS overlay

Canopy members get coloured and labelled by `MemberDesignCheck.util_combined` / `util_shear` automatically — same as all other members.

---

## §8 — SpaceGass Export

No changes to `spacegass_writer.py`. Canopy nodes/members written transparently from topology.

Canopy wind loads written as MEMBLOADS entries (same path as roof/wall loads) via `case.canopy_loads`.

Header comment block gains:
```
* Canopy left:  attach=6.00m, projection=2.40m, pitch=5.0deg, section=63020N
* Canopy right: (disabled)
```

---

## §9 — Testing

| File | Coverage | Est. LOC |
|---|---|---|
| `test_canopy_geometry.py` | `CanopyConfig` validation, `tip_height`, `_attach_canopies()` for: attach=eave, attach<eave, left only, both, with crane | ~150 |
| `test_canopy_wind_b4.py` | `attached_canopy_cpn()`: table corners, interpolation, out-of-range, all 8 cases wind direction mapping | ~80 |
| `test_canopy_pynite.py` | Round-trip through PyNite: tip deflects under UDL, reactions balance, no DOF errors | ~100 |
| `test_canopy_cfs_check.py` | `role="canopy"` checked, Le = `le_factor × 2 × projection`, fail when overloaded | ~80 |
| `test_canopy_sls.py` | `check_canopy_tip_deflection()` correct ratio, pass/fail boundary, left+right independently | ~70 |
| `test_canopy_spacegass.py` | NODES/MEMBERS/MEMBLOADS correct for left+right frame | ~80 |

Extensions to existing tests: `test_topology.py` (Member.role), `test_combinations.py` (canopy stations survive superposition).

Total new tests: ~560 LOC. Suite grows from 244 to ~268 tests.

---

## §10 — File Budget

| File | Est. current LOC | Δ | After | Status |
|---|---|---|---|---|
| `models/geometry.py` | ~450 | +130 | ~580 | OK |
| `standards/wind_nzs1170_2.py` | ~520 | +110 | ~630 | ⚠ warn — monitor, split in follow-on |
| `standards/serviceability.py` | ~180 | +50 | ~230 | OK |
| `gui/tabs/frame_tab.py` | ~480 | +120 | ~600 | ⚠ warn — monitor, split in follow-on |
| `gui/canvas/frame_render.py` | ~510 | +60 | ~570 | OK |
| `gui/persistence.py` | ~270 | +40 | ~310 | OK |
| `io/spacegass_writer.py` | ~600 | +20 | ~620 | ⚠ already at warn — minimal touch only |
| `solvers/pynite_solver.py` | ~430 | +30 | ~460 | OK |
| `analysis/results.py` | ~210 | +15 | ~225 | OK |
| `standards/cfs_check.py` | ~310 | +25 | ~335 | OK |

Three files reach the warn threshold during this feature. They are not split as part of this feature to keep the diff clean. Follow-on refactor tickets should be raised after merge.

---

## §11 — Manual Verification Checklist

1. Read actual §B.4 table values from reference PDF before writing `_TABLE_B4_CPN_*` dicts
2. Open generated SpaceGass file in SG14.25 — canopy renders in 3D view
3. PyNite in-app results match SpaceGass analysis within 1% on a test frame
4. GUI smoke: enable canopy → change params → preview updates live
5. Toggle ULS/SLS overlays → canopy member coloured, tip badge visible and draggable
6. Persist config → close → reopen → canopy restored
7. Stress: both canopies + crane + stiffeners + partial supports active simultaneously
8. Tip clearance warning triggers at < 2.1 m
9. Out-of-range §B.4 geometry flags red and enables manual input
