# Partial Stiffeners — Design Spec

**Date:** 2026-04-30
**Branch:** `feature/partial-stiffeners`
**Status:** Approved for implementation planning

## Problem

Cold-formed steel portal frames see concentrated bending moments at the knees and (sometimes) near the apex. Today the user must size the entire rafter / column to the worst case section. Engineers want to use a stiffened variant (e.g. `63020S1`, `63020S2`) only where it's needed — for example, 5 m of `S2` extending from the knee tapering to the base `63020` mid-span, plus a short `S1` zone near the apex.

The app must let the user define these stiffener segments along columns and rafters, run the analysis with each segment carrying its true section properties, and check capacity per segment.

## Goals

1. Let the user define an ordered list of `(length, section)` segments along each column and rafter type.
2. Provide a visual + numeric editor that is drag-friendly and easy to adjust.
3. Run analysis and CFS capacity checks per sub-member with each segment's section properties.
4. Reorganise the Frame tab to make room for the new editor; move Load and Serviceability inputs into their own tabs.
5. Preserve full backward compatibility — frames with no stiffener layout behave exactly as today.

## Non-Goals

- Per-segment effective length / bracing modelling. Segments use the member-level `col_Le` / `raf_Le` for span-table lookup. Flybrace specification is a separate future feature.
- Automatic optimisation of stiffener layouts. The user defines the layout; the app reports utilisation.
- **Auto-suggest from ULS results** — proposing a stiffener zone length when a member fails ULS (e.g. *"Add S1 at knee, 3 m"*). Deferred to a follow-up spec once the editor is in real use; needs its own heuristic (walk moment envelope, find where `M*` crosses base `φMbx`) and preview/accept UX.
- Preset taper patterns. May be added later as a wrapper over the data model.

## Architecture

### Data model

New dataclass in `models/sections.py` (or a new `models/stiffeners.py` if it grows):

```python
@dataclass
class StiffenerSegment:
    length_m: float        # Length of this segment along the member axis
    section_name: str      # SpaceGass section name (must exist in section library)

@dataclass
class StiffenerLayout:
    base_section: str                      # e.g. "63020"
    segments: list[StiffenerSegment]       # Ordered from "start" joint to "end" joint
    # For columns: start = base, end = knee
    # For rafters: start = knee, end = apex (or knee->knee for mono right column not applicable)
```

Fields added to `PortalFrameGeometry`:

```python
column_stiffeners: StiffenerLayout | None = None
rafter_stiffeners: StiffenerLayout | None = None
mirror_columns: bool = True                # When True, both columns share column_stiffeners
mirror_rafters: bool = True                # When True, both rafters share rafter_stiffeners
column_stiffeners_right: StiffenerLayout | None = None  # Used only when mirror_columns=False
rafter_stiffeners_right: StiffenerLayout | None = None  # Used only when mirror_rafters=False
```

`None` everywhere = current behaviour (full backward compat).

Segments are interpreted from the *start* joint of the member. For the right column / right rafter when mirroring is ON, the layout is mirrored so that the "knee end" segments line up on the knee side regardless of member orientation.

### Topology splitting

A new pass `_apply_stiffener_segments(topo)` runs in `PortalFrameGeometry.to_topology()` *after* `_insert_crane_brackets()`.

For each existing column / rafter member:

1. Look up the relevant `StiffenerLayout` (resolving mirror logic).
2. If `None`, skip — the member stays whole with its original `section_id`.
3. Otherwise: walk along the member axis from the start node, inserting a new node at each segment boundary, and replacing the original member with N sub-members each carrying a `section_id` allocated for the segment's section name.

Section ID allocation:

- IDs `1, 2` remain reserved for base column / base rafter.
- A new `topo.section_assignments: dict[int, str]` maps every `section_id` (including 1 and 2) to a SpaceGass section name.
- Stiffener segment sections get fresh IDs (3, 4, ...) allocated lazily — the same `(member_type, section_name)` pair always reuses the same ID within a topology build.

Crane bracket nodes (added earlier) are preserved. If a stiffener boundary lands within ±1 mm of a bracket node, the bracket node is reused instead of inserting a duplicate.

Validation:

- Sum of `segment.length_m` must equal the member axial length within ±1 mm. Builder raises `ValueError` otherwise.
- Each `section_name` must resolve in the loaded section library. Builder raises `ValueError` on unknown names.

### GUI changes

#### Tab reorganisation

Current Frame tab is split:

- **Frame tab** — geometry, sections, supports, **new Stiffeners panel under Sections**.
- **New "Gravity Load" tab** — DL / LL / SDL inputs currently in the Frame tab's Load sub-section.
- **New "Deflection Limits" tab** — apex deflection and eave drift limits (currently under Frame tab).

Tab order: `Frame | Gravity Load | Wind | Earthquake | Crane | Deflection Limits | Combos`.

#### Stiffener editor

One panel per member type (Column and Rafter), each with the same UI:

- **Header row**: `Base section: [dropdown]   ☑ Mirror left/right`
- **Segment bar** — horizontal canvas widget representing the member axis. Coloured rectangles for each segment, draggable handles between them.
  - Snap: 0.1 m default; Shift = free; Ctrl = 0.5 m.
  - Live numeric labels above the bar at each boundary.
  - Endpoints labelled "Knee"/"Apex" (rafter) or "Base"/"Knee" (column).
- **Segment table** — synchronised with the bar:
  - Columns: From (m) | To (m) | Section (dropdown) | Delete (×)
  - Editing From/To moves the adjacent segment boundary so segments stay contiguous.
  - Section dropdown filtered to same family as base section (suffix-based — anything starting with the base section's stem). A "Show all sections" checkbox lifts the filter.
- **Buttons**: `[+ Add segment]` (splits the largest segment in half), `[Reset to base section]` (collapses to one full-length base segment).
- **Mirror OFF** reveals a second editor below for the right side.

#### Canvas segment colouring

`gui/canvas/frame_render.py::update_frame()` already iterates members. It will read `topology.section_assignments` and colour each member sub-segment by its section name. Three predefined shades per family (base = light, S1 = mid, S2 = dark); hash-based fallback for other sections.

The same colours are used in the editor bar so the on-frame visual matches the editor.

#### Mass readout

A small read-only panel below each stiffener editor shows section usage:

```
Rafter mass (per frame, both rafters):
  63020S2     2.0 m × 2  =  4.0 m   ×  6.32 kg/m  =  25.3 kg
  63020S1     3.0 m × 2  =  6.0 m   ×  5.78 kg/m  =  34.7 kg
  63020       6.5 m × 2  = 13.0 m   ×  5.21 kg/m  =  67.7 kg
                                            Total = 127.7 kg
```

Implementation:

- `CFS_Section` already has section properties; mass per metre is derived from `area_mm2 × 7850 kg/m³ × 1e-6` if not directly provided by the XML library. If `MassPerLength` is present in the XML, use it; otherwise compute.
- A helper `compute_section_usage(topology) -> dict[str, SectionUsage]` aggregates per-section length and mass across all sub-members.
- Same helper is reused by a new "Mass summary" line in the SpaceGass header comment, so the export captures the cost picture too.

This is a small panel (~50 lines of GUI) and gives engineers an immediate sense of cost vs. capacity tradeoffs as they edit.

#### Validation feedback

- Family check: if the chosen base section has no stiffener variants in the span table, attempting to add a segment with a different section name shows a warning banner above the segment table: *"Section {name} has no stiffener family — segments will use unrelated sections, which may not be intended."*
- Auto-remap on base section change: existing segments matching the old base name are remapped to the new base; segments using the old family's S1/S2 are remapped to the new family's S1/S2 if those exist, otherwise left unchanged with a remap warning.

### Analysis pipeline

#### PyNite solver

`PyNiteSolver._build_model()` already iterates `topology.members`. It will read each member's `section_id`, look up the section name via `topology.section_assignments`, and call `add_section(name, A, Iy, Iz, J)` once per unique section. No structural code changes — only the input data is richer.

#### CFS capacity check

`standards/cfs_check.check_member()` is called per member. With segmented topology, each sub-member is checked independently:

- `phi_Mbx` and `phi_Nc` looked up using the **sub-member's section name** and the **original member-level effective length** (`col_Le` for any column sub-member, `raf_Le` for any rafter sub-member).
- `phi_Vy` looked up by section name only (no L dependence).
- Combined check unchanged.

Rationale for member-level Le: segmentation is a capacity / property change, not a bracing change. Flybraces and purlin restraints will be a future feature with its own bracing inputs.

The HUD `[ULS]` overlay continues to colour each sub-member by its own utilisation.

#### Partial base fixity

In `solvers/pynite_solver.py::_compute_partial_ktheta()`, when the base column is stiffened:

1. Walk the column's stiffener layout.
2. Pick the section with the **smallest Iz** (typically the un-stiffened base, e.g. `63020` rather than `63020S2`).
3. Compute `kθ = α · 4 · E · Iz_min / L` using that section's Iz.

The Supports panel adds a status line below the partial-fixity slider:
> *"Base fixity computed using {section_name} (weakest in column stack), Iz = {value} mm⁴"*

This avoids over-stating rotational stiffness when the base segment of the column is the un-stiffened variant.

### SpaceGass export

`io/spacegass_writer.py`:

- `SECTIONS` block emits one row per unique `section_id` in `topology.section_assignments`. Each row references the FS library by name (existing convention).
- `MEMBERS` block emits all sub-members. SpaceGass v14 accepts segmented columns/rafters as separate members with no special handling.
- Header comment lists the stiffener layout summary for human reference, e.g. `# Rafter stiffener layout: 63020S2 (0-2.0m) -> 63020S1 (2.0-5.0m) -> 63020 (5.0-10.0m) -> 63020S1 (10.0-11.5m)`.

### Persistence

JSON config schema (`io/config.py`) gains:

```json
{
  "geometry": {
    ...,
    "mirror_columns": true,
    "mirror_rafters": true,
    "column_stiffeners": {
      "base_section": "63020",
      "segments": [
        {"length_m": 1.5, "section_name": "63020S2"},
        {"length_m": 4.5, "section_name": "63020"}
      ]
    },
    "rafter_stiffeners": {...},
    "column_stiffeners_right": null,
    "rafter_stiffeners_right": null
  }
}
```

Missing fields default to `None` / `True`, preserving back-compat with existing configs.

## Component Boundaries

| Unit | Responsibility | Depends on |
|---|---|---|
| `models/stiffeners.py` (new) | `StiffenerLayout`, `StiffenerSegment` dataclasses; pure data | nothing |
| `models/geometry.py` | `_apply_stiffener_segments()` topology pass; section ID allocation; `section_assignments` map | `models/stiffeners.py` |
| `gui/stiffener_editor.py` (new) | Visual + table editor widget; drag, snap, sync, validation; mass readout panel | tk, layout dataclass, `compute_section_usage` |
| `analysis/section_usage.py` (new) | `compute_section_usage(topology)` — per-section length + mass aggregator | topology, `CFS_Section` |
| `gui/tabs/frame_tab.py` | Hosts stiffener editor under Sections; tab reorg | `gui/stiffener_editor.py` |
| `gui/tabs/gravity_load_tab.py` (new) | Holds current Load inputs | `models/loads.py` |
| `gui/tabs/deflection_limits_tab.py` (new) | Holds apex + drift limit inputs | `standards/serviceability.py` |
| `solvers/pynite_solver.py` | Reads `section_assignments`; one `add_section` per unique name; weakest-Iz pick for partial fixity | topology data |
| `standards/cfs_check.py` | Per-sub-member capacity using sub-member's section name + member-level Le | span table |
| `io/spacegass_writer.py` | Emits all sections + sub-members; header comment summary | topology data |
| `io/config.py` | JSON read/write of stiffener layouts; back-compat defaults | model dataclasses |

## Testing

Unit tests:

- `tests/test_stiffener_layout.py` — segment validation (sum of lengths, unknown sections), serialisation round-trip.
- `tests/test_geometry_stiffeners.py` — split topology produces correct sub-members, section IDs, and `section_assignments`; mirror logic; coexistence with crane brackets.
- `tests/test_cfs_check_stiffeners.py` — per-sub-member capacity uses correct section + member-level Le.
- `tests/test_partial_fixity_stiffeners.py` — kθ computed with weakest-Iz section.
- `tests/test_spacegass_writer_stiffeners.py` — output contains one section row per unique section, all sub-members listed.
- `tests/test_config_stiffeners.py` — JSON config back-compat (missing fields), round-trip with stiffeners.
- `tests/test_section_usage.py` — `compute_section_usage()` aggregates lengths + mass correctly across mirrored and asymmetric layouts.

GUI smoke test:

- Launch app, enable stiffener editor, drag a handle, save+reload config, verify rendering and analysis run end-to-end. Grep stderr for `Traceback`.

## Rollout

Branch: `feature/partial-stiffeners` (created).

Commit checkpoints (one PR-worthy commit each):

1. Data model — `StiffenerLayout` + `_apply_stiffener_segments()` + `section_assignments`; tests.
2. Solver + capacity check + SpaceGass writer wiring; tests.
3. Partial-fixity weakest-Iz hook; tests.
4. GUI: stiffener editor widget (visual bar + table + mirror).
5. GUI: Frame tab integration + tab reorg (Gravity Load, Deflection Limits).
6. Canvas segment colouring overlay.
7. Section usage helper + mass readout panel.
8. Persistence + back-compat tests.

Steps 1–3 are headless and can be merged behind feature use (no GUI exposure yet). Steps 4–7 light up the user-facing flow.

## Open Questions

None outstanding — proceeding to implementation plan.
