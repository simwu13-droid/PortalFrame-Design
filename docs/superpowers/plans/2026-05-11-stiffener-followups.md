# Stiffener Follow-ups Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tighten the partial-stiffeners feature with three follow-on items: (1) per-sub-member effective length in CFS capacity checks, (2) correct section inheritance when crane brackets split a stiffened column, (3) an auto-suggest optimiser that proposes minimum-mass layouts for a given section family.

**Architecture:**
- Feature A (per-sub-member L_eff): pure logic change inside `standards/cfs_check.py::check_all_members`. No new module, no UI change. Rule: `L_eff_used = min(user_L_role, sub_member_geometric_length)` — capacity lookup cannot use an unbraced length greater than the member's own length.
- Feature B (crane × stiffeners): one-line correctness fix in `geometry.py::_insert_crane_brackets` — the two new sub-members must inherit the **parent member's** `section_id`, not the hardcoded `1`. Plus regression test.
- Feature C (auto-suggest): new pure-logic module `standards/stiffener_optimiser.py` doing a bounded grid search over (n_segments × break-points × section choices), scoring each candidate with the existing PyNite + ULS/SLS check pipeline, returning the lightest passing layout. UI: a `Suggest…` button on the Frame tab that opens a small dialog (section family, max segments) and writes the result back into the StiffenerEditor.

**Tech Stack:** Python 3.12, pytest, PyNite (in-app FEM), tkinter (UI hook only).

---

## Task 1: Per-sub-member L_eff in capacity check

**Files:**
- Modify: `portal_frame/standards/cfs_check.py` (function `check_all_members`)
- Test: `tests/test_cfs_check_sub_member_L.py` (new)

**Background:**
`check_all_members` currently passes `L_col` (or `L_raf`) verbatim into `check_member` for every member, including stiffener sub-members. That is wrong whenever a sub-member is geometrically shorter than the user's girt/purlin spacing — the span-table lookup uses an unbraced length longer than the physical segment, dragging φNc/φMbx down and making the design conservative-to-the-point-of-misleading.

The rule we want: `L_eff_used = min(user_L_role, member_geometric_length_m)`.

- [ ] **Step 1.1: Write the failing test**

Create `tests/test_cfs_check_sub_member_L.py`:

```python
"""L_eff per sub-member: lookup must use min(user_L, sub_member_length)."""

import math

from portal_frame.analysis.results import (
    AnalysisOutput, CaseResult, MemberResult, MemberStationResult,
)
from portal_frame.models.geometry import (
    Node, Member, FrameTopology,
)
from portal_frame.models.sections import CFS_Section
from portal_frame.standards.cfs_check import check_all_members


def _flat_member_result(mid: int, n_stations: int = 5) -> MemberResult:
    sts = [
        MemberStationResult(
            x_local=i / (n_stations - 1),
            axial=-50.0, shear=10.0, moment=20.0,
            dy_local=0.0, dx_local=0.0,
        )
        for i in range(n_stations)
    ]
    return MemberResult(member_id=mid, stations=sts)


def _envelope_pair(member_ids):
    members = {mid: _flat_member_result(mid) for mid in member_ids}
    max_cr = CaseResult(case_name="ULS-MAX", members=members, nodes={}, reactions={})
    min_cr = CaseResult(case_name="ULS-MIN", members=members, nodes={}, reactions={})
    return max_cr, min_cr


def _section(name: str = "63020S2") -> CFS_Section:
    # Real CFS_Section dataclass fields (see portal_frame/models/sections.py):
    # name, library, library_name, group, Ax, J, Iy, Iz, Iw, Sy, Sz
    return CFS_Section(
        name=name, library="LIBRARY_SG14_SECTION_FS.slsc",
        library_name="FS", group="63020",
        Ax=300.0, J=1.0, Iy=1.0e6, Iz=1.0e6,
    )


def test_sub_member_L_eff_clamped_to_geometric_length(monkeypatch):
    """A 1.0 m sub-member with user L_col=3.0 should look up at L=1.0."""

    # Topology: a single 1.0 m vertical sub-member (section_id=3, named "63020S2")
    topo = FrameTopology()
    topo.nodes[1] = Node(1, 0.0, 0.0)
    topo.nodes[2] = Node(2, 0.0, 1.0)
    topo.members[1] = Member(1, 1, 2, 3)
    topo.section_assignments = {1: "63020N", 2: "63020N", 3: "63020S2"}

    seen_L = []

    def fake_phi_Nc(name, L):
        seen_L.append(("Nc", name, L))
        return 200.0

    def fake_phi_Mbx(name, L):
        seen_L.append(("Mbx", name, L))
        return 30.0

    def fake_phi_Vy(name):
        return 50.0

    monkeypatch.setattr("portal_frame.standards.cfs_check.phi_Nc", fake_phi_Nc)
    monkeypatch.setattr("portal_frame.standards.cfs_check.phi_Mbx", fake_phi_Mbx)
    monkeypatch.setattr("portal_frame.standards.cfs_check.phi_Vy", fake_phi_Vy)

    sec = _section("63020S2")
    col_sec = _section("63020N")
    raf_sec = _section("63020N")

    check_all_members(
        topology=topo,
        envelope_curves=_envelope_pair([1]),
        column_section=col_sec,
        rafter_section=raf_sec,
        L_col=3.0,
        L_raf=3.0,
    )

    # All recorded lookups for this 1.0 m sub-member must use L=1.0, not 3.0
    relevant = [entry for entry in seen_L if entry[1] == "63020S2"]
    assert relevant, "expected at least one capacity lookup for 63020S2"
    for kind, name, L in relevant:
        assert math.isclose(L, 1.0, abs_tol=1e-6), (
            f"{kind}({name}) used L={L}, expected min(3.0, 1.0)=1.0"
        )


def test_sub_member_L_eff_does_not_exceed_user_value(monkeypatch):
    """A 5.0 m sub-member with user L_col=2.0 should still use L=2.0."""

    topo = FrameTopology()
    topo.nodes[1] = Node(1, 0.0, 0.0)
    topo.nodes[2] = Node(2, 0.0, 5.0)
    topo.members[1] = Member(1, 1, 2, 1)
    topo.section_assignments = {1: "63020N", 2: "63020N"}

    seen_L = []

    def fake_phi_Nc(name, L):
        seen_L.append(L)
        return 200.0

    monkeypatch.setattr("portal_frame.standards.cfs_check.phi_Nc", fake_phi_Nc)
    monkeypatch.setattr(
        "portal_frame.standards.cfs_check.phi_Mbx", lambda n, L: 30.0)
    monkeypatch.setattr(
        "portal_frame.standards.cfs_check.phi_Vy", lambda n: 50.0)

    col_sec = _section("63020N")
    raf_sec = _section("63020N")
    check_all_members(
        topology=topo,
        envelope_curves=_envelope_pair([1]),
        column_section=col_sec,
        rafter_section=raf_sec,
        L_col=2.0,
        L_raf=2.0,
    )

    assert seen_L, "expected at least one phi_Nc lookup"
    for L in seen_L:
        assert math.isclose(L, 2.0, abs_tol=1e-6), (
            f"used L={L}, expected user-input 2.0 (cap should be user value)"
        )
```

- [ ] **Step 1.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_cfs_check_sub_member_L.py -v`

Expected: first test FAILS — current code passes `L_col=3.0` instead of clamped 1.0. Second test PASSES (the 5 m sub-member never enters the min() branch because user L=2.0 is already smaller).

- [ ] **Step 1.3: Implement the clamp in `check_all_members`**

In `portal_frame/standards/cfs_check.py`, locate the loop body of `check_all_members` (around line 173-180). Replace:

```python
    for mid, member in topology.members.items():
        sec_name = sec_map.get(member.section_id, column_section.name)
        section = section_lookup.get(sec_name, column_section)
        # Classify column vs rafter by geometry (vertical = column)
        # so stiffener sub-members (section_id >= 3) are classified correctly.
        is_column = _is_column_member(topology, member)
        role = "col" if is_column else "raf"
        L_eff = L_col if is_column else L_raf
```

with:

```python
    for mid, member in topology.members.items():
        sec_name = sec_map.get(member.section_id, column_section.name)
        section = section_lookup.get(sec_name, column_section)
        # Classify column vs rafter by geometry (vertical = column)
        # so stiffener sub-members (section_id >= 3) are classified correctly.
        is_column = _is_column_member(topology, member)
        role = "col" if is_column else "raf"
        user_L = L_col if is_column else L_raf
        L_eff = min(user_L, _member_length(topology, member))
```

Then add a small helper at the bottom of the file, next to `_is_column_member`:

```python
def _member_length(topology, member) -> float:
    """Geometric length of a member in metres."""
    import math
    n1 = topology.nodes[member.node_start]
    n2 = topology.nodes[member.node_end]
    return math.hypot(n2.x - n1.x, n2.y - n1.y)
```

- [ ] **Step 1.4: Run the test and confirm it passes**

Run: `python -m pytest tests/test_cfs_check_sub_member_L.py -v`

Expected: both tests PASS.

- [ ] **Step 1.5: Run the full suite for regressions**

Run: `python -m pytest tests/ -v`

Expected: all tests pass. The change is conservative (L_eff only shrinks, never grows), so existing tests that use unstiffened topologies should be unaffected — their member length equals or exceeds user_L for realistic inputs. If any existing test fails because it constructed a tiny synthetic member with a larger user_L, fix that test by either (a) increasing the member length or (b) decreasing the user_L to match the test intent.

- [ ] **Step 1.6: Commit**

```bash
git add portal_frame/standards/cfs_check.py tests/test_cfs_check_sub_member_L.py
git commit -m "feat(cfs-check): clamp L_eff to sub-member geometric length"
```

---

## Task 2: Crane brackets inherit parent section_id

**Files:**
- Modify: `portal_frame/models/geometry.py` (function `_insert_crane_brackets`)
- Test: `tests/test_geometry_crane_stiffener.py` (new)

**Background:**
`_insert_crane_brackets` (geometry.py:197-247) runs AFTER `_apply_stiffener_segments`. When it splits a column member at the rail height, both new sub-members are created with `section_id=1`. That's wrong if the column was already stiffened: the parent sub-member's actual section (e.g. `section_id=3` mapping to `"63020S2"`) is silently overwritten by the column's "base" section, corrupting both the PyNite analysis (wrong A/Iz at that node range) and the CFS capacity check.

Fix: read `m.section_id` once at the start of the split and reuse it for both new members.

- [ ] **Step 2.1: Write the failing test**

Create `tests/test_geometry_crane_stiffener.py`:

```python
"""Crane bracket inside a stiffened column must inherit the parent section."""

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def test_bracket_inside_stiffener_segment_inherits_section():
    """Column: base 'A' for 2m, then 'B' for 4m. Rail height 3m falls in the
    upper 'B' segment. Both sub-members straddling the bracket node must
    have the section assigned to 'B', NOT the default column section."""
    geom = PortalFrameGeometry(
        span=12.0, eave_height=6.0, roof_pitch=10.0,
        bay_spacing=6.0, roof_type="gable",
        column_stiffeners=StiffenerLayout(
            base_section="A",
            segments=[
                StiffenerSegment(2.0, "A"),
                StiffenerSegment(4.0, "B"),
            ],
        ),
        mirror_columns=True,
        crane_rail_height=3.0,
    )
    topo = geom.to_topology_with_sections("A", "RAFTER")

    # Find left-column sub-members that touch the bracket node (y=3.0).
    # There must be exactly two: 2.0→3.0m segment ("B") and 3.0→6.0m segment ("B").
    bracket_y = 3.0
    left_col_touching = []
    for m in topo.members.values():
        n1 = topo.nodes[m.node_start]
        n2 = topo.nodes[m.node_end]
        if not (abs(n1.x) < 1e-6 and abs(n2.x) < 1e-6):
            continue  # not the left column (x=0)
        if abs(n1.y - bracket_y) < 1e-6 or abs(n2.y - bracket_y) < 1e-6:
            left_col_touching.append(m)

    assert len(left_col_touching) == 2, (
        f"expected 2 left-column sub-members at bracket y={bracket_y}, "
        f"got {len(left_col_touching)}"
    )
    for m in left_col_touching:
        name = topo.section_assignments[m.section_id]
        assert name == "B", (
            f"member {m.id} between y={topo.nodes[m.node_start].y:.2f} and "
            f"y={topo.nodes[m.node_end].y:.2f} has section '{name}', expected 'B'"
        )


def test_bracket_below_stiffener_boundary_inherits_lower_section():
    """Rail height 1.5 m falls in the lower 'A' segment (0–2 m).
    Both bracket-adjacent sub-members must have section 'A'."""
    geom = PortalFrameGeometry(
        span=12.0, eave_height=6.0, roof_pitch=10.0,
        bay_spacing=6.0, roof_type="gable",
        column_stiffeners=StiffenerLayout(
            base_section="A",
            segments=[
                StiffenerSegment(2.0, "A"),
                StiffenerSegment(4.0, "B"),
            ],
        ),
        mirror_columns=True,
        crane_rail_height=1.5,
    )
    topo = geom.to_topology_with_sections("A", "RAFTER")

    bracket_y = 1.5
    left_col_touching = [
        m for m in topo.members.values()
        if abs(topo.nodes[m.node_start].x) < 1e-6
        and abs(topo.nodes[m.node_end].x) < 1e-6
        and (abs(topo.nodes[m.node_start].y - bracket_y) < 1e-6
             or abs(topo.nodes[m.node_end].y - bracket_y) < 1e-6)
    ]
    assert len(left_col_touching) == 2
    for m in left_col_touching:
        assert topo.section_assignments[m.section_id] == "A"
```

- [ ] **Step 2.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_geometry_crane_stiffener.py -v`

Expected: both tests FAIL. The currently-created bracket sub-members have `section_id=1` which maps to "A" in this test setup — so `test_bracket_below_stiffener_boundary_inherits_lower_section` may accidentally pass. `test_bracket_inside_stiffener_segment_inherits_section` will FAIL because the upper sub-members should map to "B" but currently map to "A".

If the second test happens to pass, that's OK — we still need the first test to FAIL before the fix, and to PASS after.

- [ ] **Step 2.3: Fix `_insert_crane_brackets`**

In `portal_frame/models/geometry.py`, locate the loop in `_insert_crane_brackets` (around lines 223-245). Replace:

```python
        for m in columns_to_split:
            n_start = topo.nodes[m.node_start]
            n_end = topo.nodes[m.node_end]

            # Bracket node at same x as the column, at crane_rail_height
            bracket_node = Node(next_node_id, n_start.x, h)
            topo.nodes[next_node_id] = bracket_node

            # Determine which end is bottom and which is top
            if n_start.y < n_end.y:
                bot_id, top_id = m.node_start, m.node_end
            else:
                bot_id, top_id = m.node_end, m.node_start

            # Remove original column member
            del topo.members[m.id]

            # Add two new segments: base-to-bracket and bracket-to-top
            topo.members[next_member_id] = Member(next_member_id, bot_id, next_node_id, 1)
            next_member_id += 1
            topo.members[next_member_id] = Member(next_member_id, next_node_id, top_id, 1)
            next_member_id += 1
            next_node_id += 1
```

with:

```python
        for m in columns_to_split:
            n_start = topo.nodes[m.node_start]
            n_end = topo.nodes[m.node_end]
            parent_sid = m.section_id  # inherit so stiffener segments survive

            # Bracket node at same x as the column, at crane_rail_height
            bracket_node = Node(next_node_id, n_start.x, h)
            topo.nodes[next_node_id] = bracket_node

            # Determine which end is bottom and which is top
            if n_start.y < n_end.y:
                bot_id, top_id = m.node_start, m.node_end
            else:
                bot_id, top_id = m.node_end, m.node_start

            # Remove original column member
            del topo.members[m.id]

            # Add two new segments: base-to-bracket and bracket-to-top.
            # Both keep the parent's section_id — if the parent was a stiffener
            # sub-member (section_id >= 3), that section assignment must
            # propagate to BOTH new sub-members, not be replaced by 1.
            topo.members[next_member_id] = Member(
                next_member_id, bot_id, next_node_id, parent_sid)
            next_member_id += 1
            topo.members[next_member_id] = Member(
                next_member_id, next_node_id, top_id, parent_sid)
            next_member_id += 1
            next_node_id += 1
```

- [ ] **Step 2.4: Run the test and confirm it passes**

Run: `python -m pytest tests/test_geometry_crane_stiffener.py -v`

Expected: both tests PASS.

- [ ] **Step 2.5: Run full suite for regressions**

Run: `python -m pytest tests/ -v`

Expected: all tests pass. The previously-hardcoded `1` matches the parent's section_id whenever crane brackets sit on an unstiffened column, so existing crane tests are unaffected.

- [ ] **Step 2.6: Commit**

```bash
git add portal_frame/models/geometry.py tests/test_geometry_crane_stiffener.py
git commit -m "fix(geometry): crane bracket sub-members inherit parent section_id"
```

---

## Task 3: Optimiser core — scoring a single layout

**Files:**
- Create: `portal_frame/standards/stiffener_optimiser.py`
- Test: `tests/test_stiffener_optimiser_score.py` (new)

**Background:**
Before searching, we need a function that takes a candidate `(column_layout, rafter_layout)` plus the rest of the frame inputs and returns one number: total steel mass (kg) if the layout passes ULS + SLS, or `None` if it fails. This isolates the analysis-pipeline call so the search loop in later tasks stays simple.

**Pipeline facts (verified against the codebase, do not deviate):**
- `AnalysisRequest` fields are `topology, column_section, rafter_section, supports, load_input, span, eave_height, roof_pitch, bay_spacing` (`portal_frame/solvers/base.py:13-25`). Wind cases, earthquake, and crane inputs live INSIDE `LoadInput` (not as separate `AnalysisRequest` kwargs).
- `PyNiteSolver` is used as: `solver = PyNiteSolver(); solver.build_model(req); solver.solve(); output = solver.output`. The output is an `AnalysisOutput` whose envelopes and combo results are **already computed** by `solver.solve()` (it internally calls `compute_envelopes` and `compute_envelope_curves`, see `pynite_solver.py:76-82`). DO NOT call those again.
- `check_apex_deflection` / `check_eave_drift` signatures take `limit_ratio_wind, limit_ratio_eq, limit_ratio_dead` (apex) and `limit_ratio_wind, limit_ratio_eq, limit_ratio_eq_uls, k_dm` (drift). Integers, not floats (`standards/serviceability.py:147, 211`).

- [ ] **Step 3.1: Write the failing test**

Create `tests/test_stiffener_optimiser_score.py`:

```python
"""Scoring a single stiffener layout — returns mass if passes, None if fails."""

import math

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.io.section_library import load_all_sections
from portal_frame.standards.stiffener_optimiser import (
    OptimiserInputs, score_layout,
)


def _base_inputs():
    from portal_frame.models.supports import SupportCondition
    geom = PortalFrameGeometry(
        span=12.0, eave_height=5.0, roof_pitch=10.0,
        bay_spacing=6.0, roof_type="gable",
    )
    # Wind cases live inside LoadInput in this codebase. Empty list is fine —
    # the solver will only run G/Q cases. ULS combos = 1.35G, 1.2G+1.5Q.
    loads = LoadInput(
        dead_load_roof=0.15, dead_load_wall=0.10, live_load_roof=0.25,
        wind_cases=[],
        include_self_weight=True,
        ws_factor=0.75,
        earthquake=None,
        crane=None,
    )
    lib = load_all_sections()
    return OptimiserInputs(
        geometry=geom,
        loads=loads,
        supports=SupportCondition(
            left_base="pinned", right_base="pinned",
            fixity_percent=0.0, sls_partial_only=True,
        ),
        column_section_name="63020S2",
        rafter_section_name="63020S2",
        section_library=lib,
        L_col=1.5,
        L_raf=1.5,
        sls_apex_ratio_wind=180,
        sls_apex_ratio_eq=360,
        sls_apex_ratio_dead=0,
        sls_drift_ratio_wind=150,
        sls_drift_ratio_eq=300,
        sls_drift_ratio_eq_uls=0,
        drift_kdm=1.2,
    )


def test_score_returns_positive_mass_for_unstiffened_passing_layout():
    """Unstiffened single-section layout with a strong section must pass and
    return a positive total mass (kg)."""
    inputs = _base_inputs()
    result = score_layout(inputs, column_layout=None, rafter_layout=None)
    assert result is not None, "expected layout to pass ULS + SLS"
    assert result > 0.0
    # Sanity: 12 m span + ~6 m rafter each side + 5 m cols. Total length ≈ 22 m.
    # 63020S2 mass per metre is small (a few kg/m). Expect mass somewhere in
    # the tens-to-low-hundreds kg range — a wide sanity band.
    assert 10.0 < result < 1000.0


def test_score_returns_none_when_section_too_weak():
    """If we force a very-weak (or unknown-to-span-table) section everywhere,
    the design check should fail (NO_DATA counts as fail for the optimiser)
    and the score should be None."""
    inputs = _base_inputs()
    inputs.column_section_name = "100x1"   # has no span-table entry → NO_DATA
    inputs.rafter_section_name = "100x1"
    result = score_layout(inputs, column_layout=None, rafter_layout=None)
    assert result is None


def test_score_two_segment_column_layout_passes_and_is_lighter_than_uniform_strong():
    """A two-segment column with a lighter top section should weigh less than
    the same column built entirely from the heavier base section, when both
    pass."""
    inputs = _base_inputs()
    inputs.column_section_name = "63020S2"  # heavier (used as the strong end)
    # Mixed: bottom 2.5 m of 63020S2, top 2.5 m of lighter 63020N
    mixed = StiffenerLayout(
        base_section="63020S2",
        segments=[
            StiffenerSegment(2.5, "63020S2"),
            StiffenerSegment(2.5, "63020N"),
        ],
    )
    mixed_mass = score_layout(inputs, column_layout=mixed, rafter_layout=None)
    uniform_mass = score_layout(inputs, column_layout=None, rafter_layout=None)
    if mixed_mass is None or uniform_mass is None:
        # If either fails on this frame, the test is not informative — just
        # assert both behaved (one number, one None is fine, both None is fine).
        return
    assert mixed_mass < uniform_mass, (
        f"mixed-section column ({mixed_mass:.1f} kg) should weigh less than "
        f"uniform heavy column ({uniform_mass:.1f} kg)"
    )
```

- [ ] **Step 3.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_stiffener_optimiser_score.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'portal_frame.standards.stiffener_optimiser'`.

- [ ] **Step 3.3: Implement `OptimiserInputs` and `score_layout`**

Create `portal_frame/standards/stiffener_optimiser.py`:

```python
"""Stiffener layout optimiser — scoring + grid search.

Given a frame and a set of acceptable sections, find the lightest layout
that still passes ULS (CFS capacity) and SLS (apex deflection + eave drift).

The scoring function isolates one full analysis pass per candidate:
    build topology → run PyNite → run CFS checks → run SLS checks
    → return mass if all pass, else None.

The search function (Task 5) sweeps candidate layouts and returns the
best (lightest) one.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass

from portal_frame.analysis.section_usage import compute_section_usage
from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput
from portal_frame.models.stiffeners import StiffenerLayout
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver
from portal_frame.standards.cfs_check import check_all_members
from portal_frame.standards.serviceability import (
    check_apex_deflection, check_eave_drift,
)


@dataclass
class OptimiserInputs:
    """Everything `score_layout` needs to evaluate one candidate.

    Holds references — `score_layout` deep-copies `geometry` before mutating
    its stiffener fields, so the caller's instance is untouched.
    """
    geometry: PortalFrameGeometry
    loads: LoadInput               # wind/EQ/crane live INSIDE LoadInput
    supports: SupportCondition
    column_section_name: str
    rafter_section_name: str
    section_library: dict
    L_col: float
    L_raf: float
    # SLS limits — integers, matching apex/drift check signatures
    sls_apex_ratio_wind: int = 180
    sls_apex_ratio_eq: int = 360
    sls_apex_ratio_dead: int = 0
    sls_drift_ratio_wind: int = 150
    sls_drift_ratio_eq: int = 300
    sls_drift_ratio_eq_uls: int = 0
    drift_kdm: float = 1.2


def score_layout(
    inputs: OptimiserInputs,
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
) -> float | None:
    """Run the full pipeline for one (column_layout, rafter_layout) candidate.

    Returns total mass in kg if every CFS check is PASS and every SLS check is
    within limits, otherwise None.

    Notes:
    - `PyNiteSolver.solve()` already populates envelopes and combo_results on
      `solver.output` — do not call compute_envelopes / compute_envelope_curves
      again.
    - `check_all_members` returns checks with status ∈ {"PASS","FAIL","NO_DATA"}.
      Treat NO_DATA as a failed candidate (we cannot prove safety).
    """
    # 1. Build a mutated copy of the geometry with these layouts applied
    geom = copy.deepcopy(inputs.geometry)
    geom.column_stiffeners = column_layout
    geom.rafter_stiffeners = rafter_layout
    geom.mirror_columns = True
    geom.mirror_rafters = True

    col_sec = inputs.section_library[inputs.column_section_name]
    raf_sec = inputs.section_library[inputs.rafter_section_name]

    topo = geom.to_topology_with_sections(
        inputs.column_section_name, inputs.rafter_section_name)

    # 2. Build request and run PyNite (envelopes computed internally)
    req = AnalysisRequest(
        topology=topo,
        column_section=col_sec,
        rafter_section=raf_sec,
        supports=inputs.supports,
        load_input=inputs.loads,
        span=geom.span,
        eave_height=geom.eave_height,
        roof_pitch=geom.roof_pitch,
        bay_spacing=geom.bay_spacing,
    )
    try:
        solver = PyNiteSolver()
        solver.build_model(req)
        solver.solve()
    except Exception:
        # A degenerate candidate (zero-length segment, unstable model, etc.)
        # is not a valid design — skip it rather than crash the whole search.
        return None
    out = solver.output
    if out is None or out.uls_envelope_curves is None:
        return None

    # 3. ULS capacity check
    design_checks = check_all_members(
        topology=topo,
        envelope_curves=out.uls_envelope_curves,
        column_section=col_sec,
        rafter_section=raf_sec,
        L_col=inputs.L_col,
        L_raf=inputs.L_raf,
        combo_results=out.combo_results,
    )
    for dc in design_checks:
        if dc.status != "PASS":
            return None

    # 4. SLS apex + drift (real signatures use `limit_ratio_*` int params)
    apex_checks = check_apex_deflection(
        topology=topo,
        combo_results=out.combo_results,
        combo_descriptions=out.combo_descriptions,
        limit_ratio_wind=inputs.sls_apex_ratio_wind,
        limit_ratio_eq=inputs.sls_apex_ratio_eq,
        limit_ratio_dead=inputs.sls_apex_ratio_dead,
    )
    drift_checks = check_eave_drift(
        topology=topo,
        combo_results=out.combo_results,
        combo_descriptions=out.combo_descriptions,
        limit_ratio_wind=inputs.sls_drift_ratio_wind,
        limit_ratio_eq=inputs.sls_drift_ratio_eq,
        limit_ratio_eq_uls=inputs.sls_drift_ratio_eq_uls,
        k_dm=inputs.drift_kdm,
    )
    for sls in (*apex_checks, *drift_checks):
        if sls.status != "PASS":
            return None

    # 5. Mass = sum over all sections in the topology
    usage = compute_section_usage(topo, inputs.section_library)
    return sum(u.mass_kg for u in usage.values())
```

- [ ] **Step 3.4: Run the test**

Run: `python -m pytest tests/test_stiffener_optimiser_score.py -v`

Expected: all three tests PASS.

If `test_score_returns_positive_mass_for_unstiffened_passing_layout` fails because the chosen 12 m / 5 m / 10° frame happens to not pass under default loads, adjust the frame inputs in `_base_inputs()` to a configuration that does pass (e.g. shorter span or stronger section) — the test's purpose is to prove `score_layout` returns mass when the design passes, not to validate any particular frame.

- [ ] **Step 3.5: Run the full suite**

Run: `python -m pytest tests/ -v`

Expected: all tests pass; no regressions.

- [ ] **Step 3.6: Commit**

```bash
git add portal_frame/standards/stiffener_optimiser.py tests/test_stiffener_optimiser_score.py
git commit -m "feat(optimiser): score_layout — mass-or-None for one candidate layout"
```

---

## Task 4: Candidate generator — bounded layout enumeration

**Files:**
- Modify: `portal_frame/standards/stiffener_optimiser.py` (add `enumerate_candidates`)
- Test: `tests/test_stiffener_optimiser_enumerate.py` (new)

**Background:**
The search space is bounded by three knobs the user controls: max segments per member (1, 2, or 3), allowed section names (a small family like `["63020N", "63020S1", "63020S2"]`), and break-point granularity (one snap per 0.5 m of member length, no segment smaller than 0.5 m).

The candidate generator yields `StiffenerLayout` instances for ONE member (column OR rafter). The caller forms the cartesian product of column candidates × rafter candidates.

- [ ] **Step 4.1: Write the failing test**

Create `tests/test_stiffener_optimiser_enumerate.py`:

```python
"""enumerate_candidates: bounded enumeration of stiffener layouts."""

from portal_frame.models.stiffeners import StiffenerLayout
from portal_frame.standards.stiffener_optimiser import enumerate_candidates


def test_one_segment_one_section_yields_single_uniform_layout():
    """1 segment × 1 section over 5.0 m → exactly one candidate."""
    cands = list(enumerate_candidates(
        member_length_m=5.0,
        section_names=["A"],
        max_segments=1,
        snap_m=0.5,
        min_seg_m=0.5,
    ))
    assert len(cands) == 1
    layout = cands[0]
    assert layout.base_section == "A"
    assert len(layout.segments) == 1
    assert abs(layout.segments[0].length_m - 5.0) < 1e-9


def test_one_segment_two_sections_yields_two_candidates():
    """1 segment × {A,B} → two uniform candidates."""
    cands = list(enumerate_candidates(
        member_length_m=5.0,
        section_names=["A", "B"],
        max_segments=1,
        snap_m=0.5,
        min_seg_m=0.5,
    ))
    names = sorted(c.segments[0].section_name for c in cands)
    assert names == ["A", "B"]


def test_two_segments_one_section_collapses_to_one_uniform_candidate():
    """If only one section is available, splitting yields the same uniform
    design no matter where you break it — enumerate must dedupe by emitting
    only one uniform candidate (no spurious break-points)."""
    cands = list(enumerate_candidates(
        member_length_m=4.0,
        section_names=["A"],
        max_segments=2,
        snap_m=0.5,
        min_seg_m=0.5,
    ))
    # Should be exactly one: the uniform layout.
    assert len(cands) == 1


def test_two_segments_two_sections_enumerates_break_points():
    """2 segments × {A,B} over 4.0 m with 0.5 m snap → break points at
    0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5 (7 positions). Each break can be
    AB or BA. Plus 2 uniform layouts (AA, BB). Expected: 7*2 + 2 = 16."""
    cands = list(enumerate_candidates(
        member_length_m=4.0,
        section_names=["A", "B"],
        max_segments=2,
        snap_m=0.5,
        min_seg_m=0.5,
    ))
    # Drop pure-uniform (same section in every segment) to count mixed
    # combinations, then add the 2 uniform back.
    def _section_tuple(layout):
        return tuple(s.section_name for s in layout.segments)
    counts = {}
    for c in cands:
        counts[_section_tuple(c)] = counts.get(_section_tuple(c), 0) + 1
    # ("A",)  uniform with 1 segment is NOT possible here — max_segments=2
    # means *up to* 2; the uniform candidates should appear as 1-segment
    # layouts. So expect 2 uniform + 7 AB + 7 BA = 16.
    assert len(cands) == 16


def test_no_segment_smaller_than_min_seg_m():
    """Every emitted segment length must be >= min_seg_m."""
    cands = list(enumerate_candidates(
        member_length_m=3.0,
        section_names=["A", "B"],
        max_segments=2,
        snap_m=0.5,
        min_seg_m=1.0,
    ))
    for c in cands:
        for seg in c.segments:
            assert seg.length_m >= 1.0 - 1e-9
```

- [ ] **Step 4.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_stiffener_optimiser_enumerate.py -v`

Expected: FAIL with `ImportError: cannot import name 'enumerate_candidates'`.

- [ ] **Step 4.3: Implement `enumerate_candidates`**

Append to `portal_frame/standards/stiffener_optimiser.py`:

```python
from typing import Iterator

from portal_frame.models.stiffeners import StiffenerSegment


def enumerate_candidates(
    *,
    member_length_m: float,
    section_names: list[str],
    max_segments: int,
    snap_m: float = 0.5,
    min_seg_m: float = 0.5,
) -> Iterator[StiffenerLayout]:
    """Yield candidate StiffenerLayouts for one member.

    - Uniform layouts (1 segment) for each section in `section_names`.
    - Mixed layouts up to `max_segments` segments with break-points snapped
      to multiples of `snap_m` and no segment shorter than `min_seg_m`.
    - When all segments in a multi-segment layout would use the same section,
      that layout is skipped (dedup against the uniform 1-segment version).
    """
    if member_length_m <= 0 or not section_names:
        return

    # 1-segment uniform layouts
    for name in section_names:
        yield StiffenerLayout(
            base_section=name,
            segments=[StiffenerSegment(member_length_m, name)],
        )

    if max_segments < 2:
        return

    # 2..max_segments layouts. Use recursion over break-point positions.
    snap_positions = []
    k = 1
    while True:
        pos = k * snap_m
        if pos >= member_length_m - 1e-9:
            break
        snap_positions.append(pos)
        k += 1

    def _split_lengths(n_segs: int) -> Iterator[list[float]]:
        """All ordered tuples of `n_segs` lengths summing to member_length_m
        with each length a multiple of snap_m and >= min_seg_m."""
        def _rec(remaining: float, segs_left: int) -> Iterator[list[float]]:
            if segs_left == 1:
                if remaining + 1e-9 >= min_seg_m:
                    yield [remaining]
                return
            # try every snap-aligned length for the first segment
            L = min_seg_m
            while L <= remaining - min_seg_m + 1e-9:
                tail_required = (segs_left - 1) * min_seg_m
                if remaining - L + 1e-9 >= tail_required:
                    for rest in _rec(remaining - L, segs_left - 1):
                        yield [L, *rest]
                L += snap_m
        yield from _rec(member_length_m, n_segs)

    def _section_tuples(n_segs: int) -> Iterator[tuple[str, ...]]:
        """All ordered section assignments of length n_segs, excluding the
        all-same case (already emitted as a 1-segment uniform layout)."""
        if n_segs == 1:
            yield from ((n,) for n in section_names)
            return

        def _rec(prefix: tuple[str, ...]) -> Iterator[tuple[str, ...]]:
            if len(prefix) == n_segs:
                yield prefix
                return
            for n in section_names:
                yield from _rec(prefix + (n,))
        for combo in _rec(()):
            if len(set(combo)) > 1:  # skip all-same → already a uniform layout
                yield combo

    for n_segs in range(2, max_segments + 1):
        for lengths in _split_lengths(n_segs):
            for names in _section_tuples(n_segs):
                yield StiffenerLayout(
                    base_section=names[0],
                    segments=[
                        StiffenerSegment(L, name)
                        for L, name in zip(lengths, names)
                    ],
                )
```

- [ ] **Step 4.4: Run the test**

Run: `python -m pytest tests/test_stiffener_optimiser_enumerate.py -v`

Expected: all five tests PASS.

If the count test (`test_two_segments_two_sections_enumerates_break_points`) fails by a small amount (e.g. one off), inspect the snap-position generation and adjust the recursion — the math should be: with member_length_m=4.0, snap_m=0.5, min_seg_m=0.5, a 2-segment split has first-segment lengths in {0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5} = 7 options. For each, there are 2 mixed name pairs (AB, BA). Plus 2 uniform 1-segment layouts. Total = 16.

- [ ] **Step 4.5: Commit**

```bash
git add portal_frame/standards/stiffener_optimiser.py tests/test_stiffener_optimiser_enumerate.py
git commit -m "feat(optimiser): enumerate_candidates — bounded layout enumeration"
```

---

## Task 5: Optimiser search loop — `find_lightest_layout`

**Files:**
- Modify: `portal_frame/standards/stiffener_optimiser.py` (add `find_lightest_layout`)
- Test: `tests/test_stiffener_optimiser_search.py` (new)

**Background:**
The search drives `score_layout` over the cartesian product of column candidates × rafter candidates and returns the cheapest passing pair. The search must:
- Allow `None` (no stiffener) as a candidate for either member.
- Report progress through an optional callback (will be wired to a tk progress bar later).
- Allow early exit if the caller cancels (callback returns `False`).

- [ ] **Step 5.1: Write the failing test**

Create `tests/test_stiffener_optimiser_search.py`:

```python
"""find_lightest_layout: integrated search returns the minimum-mass passing pair."""

from portal_frame.io.section_library import load_all_sections
from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput
from portal_frame.standards.stiffener_optimiser import (
    OptimiserInputs, find_lightest_layout,
)


def _inputs():
    geom = PortalFrameGeometry(
        span=12.0, eave_height=5.0, roof_pitch=10.0,
        bay_spacing=6.0, roof_type="gable",
    )
    loads = LoadInput(
        dead_load_roof=0.15, dead_load_wall=0.10, live_load_roof=0.25,
    )
    return OptimiserInputs(
        geometry=geom,
        loads=loads,
        column_section_name="63020S2",
        rafter_section_name="63020S2",
        section_library=load_all_sections(),
        L_col=1.5,
        L_raf=1.5,
    )


def test_search_returns_a_passing_layout_and_records_mass():
    inputs = _inputs()
    result = find_lightest_layout(
        inputs,
        column_family=["63020S2", "63020N"],
        rafter_family=["63020S2"],
        column_max_segments=2,
        rafter_max_segments=1,
        snap_m=1.0,
    )
    assert result is not None
    assert result.mass_kg > 0
    # Optimiser must not pick a layout that doesn't pass — score is implicitly
    # finite. We just check the returned struct is sane.
    assert result.column_layout is None or len(result.column_layout.segments) >= 1
    assert result.rafter_layout is None or len(result.rafter_layout.segments) >= 1


def test_search_progress_callback_receives_increasing_progress():
    inputs = _inputs()
    seen = []
    def _cb(done, total):
        seen.append((done, total))
        return True
    find_lightest_layout(
        inputs,
        column_family=["63020S2"],
        rafter_family=["63020S2"],
        column_max_segments=1,
        rafter_max_segments=1,
        snap_m=1.0,
        progress=_cb,
    )
    assert seen, "progress callback should be invoked"
    # `done` strictly non-decreasing and ends at `total`
    assert seen[-1][0] == seen[-1][1]
    for (d1, t1), (d2, t2) in zip(seen, seen[1:]):
        assert t1 == t2  # total unchanged through the search
        assert d2 >= d1


def test_search_cancels_when_callback_returns_false():
    inputs = _inputs()
    calls = {"n": 0}
    def _cb(done, total):
        calls["n"] += 1
        return calls["n"] < 2  # cancel after first call
    result = find_lightest_layout(
        inputs,
        column_family=["63020S2", "63020N"],
        rafter_family=["63020S2", "63020N"],
        column_max_segments=2,
        rafter_max_segments=2,
        snap_m=1.0,
        progress=_cb,
    )
    # Cancelling early may return whatever-best-found-so-far OR None.
    # The contract is just that the search returns (doesn't hang) and that
    # the callback was invoked exactly twice.
    assert calls["n"] == 2
    # result may be None or a partial best; both acceptable
    _ = result
```

- [ ] **Step 5.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_stiffener_optimiser_search.py -v`

Expected: FAIL with `ImportError: cannot import name 'find_lightest_layout'`.

- [ ] **Step 5.3: Implement `find_lightest_layout` and `OptimiserResult`**

Append to `portal_frame/standards/stiffener_optimiser.py`:

```python
from dataclasses import dataclass as _dc
from typing import Callable, Optional


@_dc
class OptimiserResult:
    column_layout: StiffenerLayout | None
    rafter_layout: StiffenerLayout | None
    mass_kg: float


def find_lightest_layout(
    inputs: OptimiserInputs,
    *,
    column_family: list[str],
    rafter_family: list[str],
    column_max_segments: int = 2,
    rafter_max_segments: int = 2,
    snap_m: float = 0.5,
    min_seg_m: float = 0.5,
    progress: Optional[Callable[[int, int], bool]] = None,
) -> OptimiserResult | None:
    """Grid-search the cartesian product of column × rafter layouts and
    return the lightest passing pair.

    `progress(done, total)` is invoked after each candidate. Returning False
    from the callback cancels the search early.

    Both `None` layouts (unstiffened on either side) are always included.
    """
    geom = inputs.geometry
    L_col = geom.eave_height
    # Rafter length differs by roof type:
    # - gable: each rafter spans apex_x horizontally, (ridge-eave) vertically
    # - mono:  single rafter spans the full span horizontally
    rise = geom.ridge_height - geom.eave_height
    if geom.roof_type == "mono":
        L_raf = math.hypot(geom.span, rise)
    else:
        L_raf = math.hypot(geom.apex_x, rise)

    column_candidates: list[StiffenerLayout | None] = [None]
    column_candidates.extend(enumerate_candidates(
        member_length_m=L_col,
        section_names=column_family,
        max_segments=column_max_segments,
        snap_m=snap_m,
        min_seg_m=min_seg_m,
    ))

    rafter_candidates: list[StiffenerLayout | None] = [None]
    rafter_candidates.extend(enumerate_candidates(
        member_length_m=L_raf,
        section_names=rafter_family,
        max_segments=rafter_max_segments,
        snap_m=snap_m,
        min_seg_m=min_seg_m,
    ))

    total = len(column_candidates) * len(rafter_candidates)
    # Guard against runaway combinatorial blow-up. A single PyNite run on a
    # gable frame is ~0.1-1 s; >2000 candidates becomes minutes of waiting.
    # If the caller asks for that, fail loud rather than silently freeze.
    MAX_CANDIDATES = 2000
    if total > MAX_CANDIDATES:
        raise ValueError(
            f"Search space too large: {total} candidates "
            f"(max {MAX_CANDIDATES}). Reduce section family, max_segments, "
            f"or coarsen snap_m."
        )
    best: OptimiserResult | None = None
    done = 0

    for cl in column_candidates:
        for rl in rafter_candidates:
            mass = score_layout(inputs, column_layout=cl, rafter_layout=rl)
            done += 1
            if mass is not None:
                if best is None or mass < best.mass_kg:
                    best = OptimiserResult(
                        column_layout=cl, rafter_layout=rl, mass_kg=mass)
            if progress is not None:
                cont = progress(done, total)
                if cont is False:
                    return best
    return best
```

- [ ] **Step 5.4: Run the test**

Run: `python -m pytest tests/test_stiffener_optimiser_search.py -v`

Expected: all three tests PASS.

- [ ] **Step 5.5: Run full suite**

Run: `python -m pytest tests/ -v`

Expected: all tests pass.

- [ ] **Step 5.6: Commit**

```bash
git add portal_frame/standards/stiffener_optimiser.py tests/test_stiffener_optimiser_search.py
git commit -m "feat(optimiser): find_lightest_layout — grid search w/ progress + cancel"
```

---

## Task 6: GUI — `Suggest…` dialog wired into the Frame tab

**Files:**
- Modify: `portal_frame/gui/tabs/frame_tab.py` (add `Suggest…` button next to the StiffenerEditor)
- Create: `portal_frame/gui/dialogs/optimiser_dialog.py` (small modal)
- Test: smoke test via `python -m portal_frame.run_gui` (manual)

**Background:**
The pure-logic optimiser is callable; the user wants a button. Behaviour:
1. Click `Suggest…` next to the column or rafter StiffenerEditor.
2. Dialog opens with: section family (multi-select checkbox list of names already in the library), max segments (1/2/3), snap (0.25/0.5/1.0 m), Run / Cancel.
3. Click Run → progress bar + Cancel; on completion, write the returned layout into the editor (`editor.set_layout(result.column_layout or unchanged)`).
4. Close dialog.

- [ ] **Step 6.1: Build the dialog skeleton**

Create `portal_frame/gui/dialogs/optimiser_dialog.py`:

```python
"""Stiffener optimiser dialog — section family + segment cap + progress."""

import threading
import tkinter as tk
from tkinter import ttk

from portal_frame.gui.theme import COLORS, FONT
from portal_frame.standards.stiffener_optimiser import (
    find_lightest_layout, OptimiserInputs,
)


class OptimiserDialog(tk.Toplevel):
    """Modal dialog. Caller passes `OptimiserInputs` plus a callback
    `on_result(result)` that receives the OptimiserResult (or None).

    The dialog runs the search on a background thread so the Tk loop
    stays responsive — progress callbacks marshal back via `after()`.
    """

    def __init__(self, parent, *, inputs: OptimiserInputs,
                 available_sections: list[str],
                 on_result):
        super().__init__(parent)
        self.title("Suggest stiffener layout")
        self.configure(bg=COLORS["bg_panel"])
        self.transient(parent)
        self.grab_set()

        self.inputs = inputs
        self.available_sections = list(available_sections)
        self.on_result = on_result
        self._cancel = False
        self._worker: threading.Thread | None = None

        self._build_ui()

    def _build_ui(self):
        outer = tk.Frame(self, bg=COLORS["bg_panel"], padx=12, pady=10)
        outer.pack(fill="both", expand=True)

        tk.Label(outer, text="Section family (column + rafter)",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"],
                 font=FONT).pack(anchor="w")

        self._section_vars: dict[str, tk.BooleanVar] = {}
        sec_frame = tk.Frame(outer, bg=COLORS["bg_panel"])
        sec_frame.pack(fill="x", pady=(2, 8))
        for name in self.available_sections:
            v = tk.BooleanVar(value=False)
            self._section_vars[name] = v
            tk.Checkbutton(sec_frame, text=name, variable=v,
                           bg=COLORS["bg_panel"], fg=COLORS["fg"],
                           selectcolor=COLORS["bg_panel"]).pack(anchor="w")

        # Segments cap
        row2 = tk.Frame(outer, bg=COLORS["bg_panel"])
        row2.pack(fill="x", pady=(0, 8))
        tk.Label(row2, text="Max segments per member",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")
        self._max_seg = tk.IntVar(value=2)
        ttk.Combobox(row2, values=[1, 2, 3], textvariable=self._max_seg,
                     state="readonly", width=4).pack(side="left", padx=6)

        # Snap
        row3 = tk.Frame(outer, bg=COLORS["bg_panel"])
        row3.pack(fill="x", pady=(0, 8))
        tk.Label(row3, text="Break-point snap (m)",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")
        self._snap = tk.DoubleVar(value=0.5)
        ttk.Combobox(row3, values=[0.25, 0.5, 1.0], textvariable=self._snap,
                     state="readonly", width=6).pack(side="left", padx=6)

        # Progress
        self._progress = ttk.Progressbar(outer, mode="determinate")
        self._progress.pack(fill="x", pady=(8, 4))
        self._status = tk.Label(outer, text="Idle", bg=COLORS["bg_panel"],
                                fg=COLORS["fg"])
        self._status.pack(anchor="w")

        # Buttons
        btns = tk.Frame(outer, bg=COLORS["bg_panel"])
        btns.pack(fill="x", pady=(10, 0))
        ttk.Button(btns, text="Run", command=self._run).pack(side="right")
        ttk.Button(btns, text="Cancel", command=self._on_cancel).pack(
            side="right", padx=(0, 6))

    def _run(self):
        family = [n for n, v in self._section_vars.items() if v.get()]
        if not family:
            self._status.config(text="Select at least one section.")
            return
        max_seg = int(self._max_seg.get())
        snap = float(self._snap.get())
        self._cancel = False
        self._progress.config(value=0, maximum=1)
        self._status.config(text="Searching…")

        def _bg():
            def _progress(done, total):
                self.after(0, lambda: self._update_progress(done, total))
                return not self._cancel
            result = find_lightest_layout(
                self.inputs,
                column_family=family,
                rafter_family=family,
                column_max_segments=max_seg,
                rafter_max_segments=max_seg,
                snap_m=snap,
                progress=_progress,
            )
            self.after(0, lambda: self._finish(result))

        self._worker = threading.Thread(target=_bg, daemon=True)
        self._worker.start()

    def _update_progress(self, done, total):
        self._progress.config(value=done, maximum=total)
        self._status.config(text=f"{done}/{total} layouts evaluated")

    def _on_cancel(self):
        self._cancel = True
        self.after(100, self.destroy)

    def _finish(self, result):
        if result is None:
            self._status.config(text="No passing layout found.")
        else:
            self._status.config(
                text=f"Best layout: {result.mass_kg:.1f} kg total mass")
        self.on_result(result)
        self.after(800, self.destroy)
```

- [ ] **Step 6.2: Add `Suggest…` button in Frame tab next to the editor**

Open `portal_frame/gui/tabs/frame_tab.py`. Locate where `StiffenerEditor` widgets are constructed (search for `StiffenerEditor(`). Immediately below each editor, add a button:

```python
ttk.Button(parent_frame, text="Suggest…",
           command=lambda: _open_optimiser(app, target="column")).pack(
    anchor="e", pady=(4, 0))
```

And below the rafter editor:

```python
ttk.Button(parent_frame, text="Suggest…",
           command=lambda: _open_optimiser(app, target="rafter")).pack(
    anchor="e", pady=(4, 0))
```

Then at the bottom of `frame_tab.py`, add:

```python
def _open_optimiser(app, *, target: str):
    """Open the optimiser dialog. `target` is 'column' or 'rafter' — selects
    which editor receives the result."""
    from portal_frame.gui.dialogs.optimiser_dialog import OptimiserDialog

    inputs = _build_optimiser_inputs(app)
    available = list(app.section_library.keys())

    def _on_result(result):
        if result is None:
            return
        if target == "column" and result.column_layout is not None:
            app._column_stiffener_editor.set_layout(result.column_layout)
            app._column_stiffener_layout = result.column_layout
        elif target == "rafter" and result.rafter_layout is not None:
            app._rafter_stiffener_editor.set_layout(result.rafter_layout)
            app._rafter_stiffener_layout = result.rafter_layout
        # Stale results — force re-analyse before user trusts new design
        from portal_frame.gui.analysis_runner import invalidate_analysis
        invalidate_analysis(app)

    # `app` IS the tk.Tk root (PortalFrameApp subclasses tk.Tk, see app.py:49)
    OptimiserDialog(app, inputs=inputs,
                    available_sections=available,
                    on_result=_on_result)


def _build_optimiser_inputs(app):
    """Collect everything the optimiser needs by reusing build_analysis_request.

    This avoids any drift between the optimiser and the actual analysis path.
    """
    from portal_frame.gui.analysis_runner import build_analysis_request
    from portal_frame.standards.stiffener_optimiser import OptimiserInputs

    # build_analysis_request already validates section selections, builds the
    # geometry, supports, LoadInput (with wind_cases/earthquake/crane nested),
    # and the topology. We unpack what we need.
    req = build_analysis_request(app)
    return OptimiserInputs(
        geometry=app._build_geometry(),
        loads=req.load_input,
        supports=req.supports,
        column_section_name=app.col_section.get(),
        rafter_section_name=app.raf_section.get(),
        section_library=app.section_library,
        L_col=float(app.col_Le.get()),
        L_raf=float(app.raf_Le.get()),
        sls_apex_ratio_wind=int(round(app.apex_limit_wind.get())),
        sls_apex_ratio_eq=int(round(app.apex_limit_eq.get())),
        sls_apex_ratio_dead=int(round(app.apex_limit_dead.get())),
        sls_drift_ratio_wind=int(round(app.drift_limit_wind.get())),
        sls_drift_ratio_eq=int(round(app.drift_limit_eq.get())),
        sls_drift_ratio_eq_uls=int(round(app.drift_limit_eq_uls.get())),
        drift_kdm=float(app.drift_kdm.get()),
    )
```

**Attribute references are verified against `portal_frame/gui/analysis_runner.py:303-317`** (apex/drift limits) and the existing `build_analysis_request` helper at line 13. No `app.root` indirection — `PortalFrameApp` subclasses `tk.Tk`. `StiffenerEditor.set_layout` exists at `portal_frame/gui/stiffener_editor.py:94`.

- [ ] **Step 6.3: Smoke-test the GUI**

Run: `python -m portal_frame.run_gui`

Then verify Traceback-free startup:

```bash
python -m portal_frame.run_gui 2>&1 | tee /tmp/gui_smoke.log &
sleep 5
grep -i traceback /tmp/gui_smoke.log && echo FAIL || echo OK
```

(On Windows shell, use the equivalent PowerShell.) Manually click `Suggest…` next to the column editor, select 2 sections, run, observe progress, verify a layout populates the editor.

- [ ] **Step 6.4: Commit**

```bash
git add portal_frame/gui/tabs/frame_tab.py portal_frame/gui/dialogs/optimiser_dialog.py
git commit -m "feat(gui): Suggest stiffener layout — optimiser dialog wired to Frame tab"
```

---

## Task 7: Final verification

- [ ] **Step 7.1: Full test suite**

Run: `python -m pytest tests/ -v`

Expected: all tests pass (existing + new ~10-15 tests added by tasks 1-5).

- [ ] **Step 7.2: GUI end-to-end manual smoke**

1. Launch GUI: `python -m portal_frame.run_gui`
2. Load a known config (e.g. one with crane + stiffeners on the column).
3. Verify CFS check results in the Frame tab: a short stiffener sub-member should now show a higher capacity (because L_eff is now its geometric length, not the user's `L_col`). Compare against the previous behaviour mentally — utilisations should drop slightly for short segments.
4. Verify the crane bracket: turn crane ON, set rail height to fall inside the **upper** stiffener segment (e.g. base 2m + upper 4m, rail at 3m). Visually confirm the canvas shows the bracket-adjacent sub-members in the **upper** segment's colour (Task 17 from the original plan colours sub-members by section).
5. Click `Suggest…`, pick 2 sections, run. Confirm the editor populates with a passing layout and the mass readout updates.

- [ ] **Step 7.3: Rebuild dist (optional, only if shipping)**

```bash
pyinstaller build.spec --clean -y
```

Verify `dist/PortalFrameGenerator.exe` runs.

- [ ] **Step 7.4: Final commit if anything was tweaked during verification**

```bash
git status
# if dirty:
git add -A
git commit -m "chore: final verification touch-ups for stiffener follow-ups"
```

---

## Self-Review Checklist

- **Spec coverage**: feature A (per-sub-member L_eff) → Task 1. Feature B (crane × stiffener inheritance) → Task 2. Feature C (auto-suggest) → Tasks 3-6. ✅
- **Placeholder scan**: no "TBD" / "implement later". Task 3 and Task 6 give exact code against verified APIs (`AnalysisRequest`, `PyNiteSolver.build_model/solve/output`, `check_apex_deflection`/`check_eave_drift` integer-ratio kwargs, `build_analysis_request(app)`). ✅
- **API consistency**: `OptimiserInputs` holds wind/EQ/crane inside `LoadInput` (matching `solvers/base.py:13-25`). `score_layout` uses `solver.output` (envelopes already computed, see `pynite_solver.py:81-82`), does NOT re-call `compute_envelopes`. SLS limits typed as `int` to match `serviceability.py:147,211`. ✅
- **App attributes verified**: `app.col_section`, `app.raf_section`, `app.col_Le`, `app.raf_Le`, `app.apex_limit_{wind,eq,dead}`, `app.drift_limit_{wind,eq,eq_uls}`, `app.drift_kdm`, `app._build_geometry()` — all confirmed in `analysis_runner.py:303-317` and `app.py`. `app` IS `tk.Tk` (not `app.root`). ✅
- **`StiffenerEditor.set_layout`** exists at `stiffener_editor.py:94`. ✅
- **Roof-type branch**: Task 5 has explicit gable/mono rafter-length code. ✅
- **Combinatorial guard**: `MAX_CANDIDATES = 2000` in `find_lightest_layout` prevents accidental multi-hour searches. ✅
- **Cancel on stale**: Task 6 calls `invalidate_analysis(app)` after writing optimiser results to the editor so the user doesn't see results from the prior layout. ✅
