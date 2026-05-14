# Partial Stiffeners Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow CFS columns and rafters to be split into stiffener segments (e.g. `63020S2 → 63020S1 → 63020`) defined in a visual GUI editor, with per-segment analysis, capacity checks, and SpaceGass export.

**Architecture:** A new `StiffenerLayout` data model is attached to `PortalFrameGeometry`. A new topology pass (`_apply_stiffener_segments`) splits columns and rafters into sub-members, each carrying its own `section_id`. A `topology.section_assignments: dict[int, str]` maps every section ID to a section name; the PyNite solver, capacity checker and SpaceGass writer all consume this map. The Frame tab gains a visual segment editor, and the Load + Deflection-Limits inputs migrate to their own tabs.

**Tech Stack:** Python 3.11+, `dataclasses`, tkinter, `Pynite==2.4.1`, pytest, openpyxl (existing).

**Spec:** `docs/superpowers/specs/2026-04-30-partial-stiffeners-design.md`

**Branch:** `feature/partial-stiffeners` (already created and current).

---

## Task 1: `StiffenerSegment` and `StiffenerLayout` dataclasses

**Files:**
- Create: `portal_frame/models/stiffeners.py`
- Test:   `tests/test_stiffener_layout.py`

- [ ] **Step 1.1: Write the failing test**

Create `tests/test_stiffener_layout.py`:

```python
"""Tests for StiffenerLayout / StiffenerSegment data model."""

import pytest

from portal_frame.models.stiffeners import (
    StiffenerLayout, StiffenerSegment, validate_layout_length,
)


def test_segment_stores_length_and_section():
    s = StiffenerSegment(length_m=2.5, section_name="63020S2")
    assert s.length_m == 2.5
    assert s.section_name == "63020S2"


def test_layout_total_length_sums_segments():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(2.0, "63020S2"),
            StiffenerSegment(3.0, "63020S1"),
            StiffenerSegment(5.5, "63020"),
        ],
    )
    assert layout.total_length == pytest.approx(10.5)


def test_validate_layout_length_passes_within_tolerance():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(5.0, "63020")],
    )
    # ±1 mm tolerance
    validate_layout_length(layout, member_length_m=5.0005)
    validate_layout_length(layout, member_length_m=4.9995)


def test_validate_layout_length_rejects_mismatch():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(5.0, "63020")],
    )
    with pytest.raises(ValueError, match="does not match member length"):
        validate_layout_length(layout, member_length_m=6.0)


def test_layout_with_empty_segments_is_invalid():
    layout = StiffenerLayout(base_section="63020", segments=[])
    with pytest.raises(ValueError, match="at least one segment"):
        validate_layout_length(layout, member_length_m=5.0)
```

- [ ] **Step 1.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_stiffener_layout.py -v`
Expected: ImportError — `portal_frame.models.stiffeners` does not exist.

- [ ] **Step 1.3: Implement the data model**

Create `portal_frame/models/stiffeners.py`:

```python
"""Stiffener layout data model — segmented sections along a member axis."""

from dataclasses import dataclass, field

LENGTH_TOL_M = 1e-3  # ±1 mm tolerance for layout/member-length matching


@dataclass
class StiffenerSegment:
    """One segment along a column or rafter, with its own CFS section."""
    length_m: float
    section_name: str


@dataclass
class StiffenerLayout:
    """Ordered stiffener segments along a column or rafter.

    Segments are interpreted from the *start* joint of the member:
      - Column: start = base, end = knee
      - Rafter: start = knee, end = apex (left rafter); when mirrored to the
        right rafter the segments are reversed so the knee end stays at the
        knee end of the mirrored member.
    """
    base_section: str
    segments: list[StiffenerSegment] = field(default_factory=list)

    @property
    def total_length(self) -> float:
        return sum(s.length_m for s in self.segments)

    def section_names(self) -> set[str]:
        names = {self.base_section}
        names.update(s.section_name for s in self.segments)
        return names


def validate_layout_length(layout: StiffenerLayout,
                           member_length_m: float) -> None:
    """Raise ValueError if layout total != member length within tolerance."""
    if not layout.segments:
        raise ValueError(
            "StiffenerLayout must have at least one segment "
            "(use None for an unsegmented member instead)."
        )
    delta = abs(layout.total_length - member_length_m)
    if delta > LENGTH_TOL_M:
        raise ValueError(
            f"StiffenerLayout total length {layout.total_length:.4f} m "
            f"does not match member length {member_length_m:.4f} m "
            f"(delta {delta*1000:.2f} mm)."
        )
```

- [ ] **Step 1.4: Run the test and confirm it passes**

Run: `python -m pytest tests/test_stiffener_layout.py -v`
Expected: 5 passed.

- [ ] **Step 1.5: Commit**

```bash
git add portal_frame/models/stiffeners.py tests/test_stiffener_layout.py
git commit -m "feat(stiffeners): add StiffenerLayout / StiffenerSegment data model"
```

---

## Task 2: Topology section_assignments map (no behaviour change)

**Files:**
- Modify: `portal_frame/models/geometry.py`
- Test:   `tests/test_topology_section_assignments.py` (new)

Goal: Add a `section_assignments: dict[int, str] | None` field on `FrameTopology` (default None) and populate it in `_build_gable_topology` and `_build_mono_topology` with `{1: "<column section>", 2: "<rafter section>"}` placeholder names. This lets downstream code switch to the map without yet exposing stiffeners.

For now, the topology builder doesn't *know* the section names — they live on the geometry config. We'll plumb names through in a later task. Here we just add the optional field defaulting to `None` so existing behaviour is unchanged.

- [ ] **Step 2.1: Write the failing test**

Create `tests/test_topology_section_assignments.py`:

```python
"""Tests for FrameTopology.section_assignments map."""

from portal_frame.models.geometry import (
    FrameTopology, Node, Member,
)


def test_section_assignments_defaults_to_none():
    topo = FrameTopology(
        nodes={1: Node(1, 0, 0)},
        members={},
    )
    assert topo.section_assignments is None


def test_section_assignments_can_be_set():
    topo = FrameTopology(
        nodes={1: Node(1, 0, 0)},
        members={},
        section_assignments={1: "63020", 2: "63020"},
    )
    assert topo.section_assignments == {1: "63020", 2: "63020"}
```

- [ ] **Step 2.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_topology_section_assignments.py -v`
Expected: TypeError — `__init__()` got an unexpected keyword argument `section_assignments`.

- [ ] **Step 2.3: Add the field**

In `portal_frame/models/geometry.py`, modify the `FrameTopology` dataclass (currently around lines 26–54). Add the field declaration after `members`:

```python
@dataclass
class FrameTopology:
    """Universal intermediate representation of a structural frame.

    Everything downstream (writers, solvers, preview) consumes FrameTopology.
    Different geometry builders produce FrameTopology instances.
    """
    nodes: dict[int, Node]
    members: dict[int, Member]
    # section_id -> section name. None for legacy-style topologies that rely
    # on the old "1 = column, 2 = rafter" hardcoded convention.
    section_assignments: dict[int, str] | None = None

    # ... existing methods unchanged
```

- [ ] **Step 2.4: Run the test and confirm it passes**

Run: `python -m pytest tests/test_topology_section_assignments.py -v`
Expected: 2 passed.

- [ ] **Step 2.5: Run full existing test suite to verify no regressions**

Run: `python -m pytest tests/ -v`
Expected: All previously passing tests still pass. (`section_assignments=None` default is back-compat.)

- [ ] **Step 2.6: Commit**

```bash
git add portal_frame/models/geometry.py tests/test_topology_section_assignments.py
git commit -m "feat(topology): add section_assignments map (default None)"
```

---

## Task 3: Stiffener fields on `PortalFrameGeometry`

**Files:**
- Modify: `portal_frame/models/geometry.py`
- Test:   `tests/test_geometry_stiffener_fields.py` (new)

Goal: Add `column_stiffeners`, `rafter_stiffeners`, `mirror_columns`, `mirror_rafters`, `column_stiffeners_right`, `rafter_stiffeners_right` fields on `PortalFrameGeometry`. Defaults preserve current behaviour.

- [ ] **Step 3.1: Write the failing test**

Create `tests/test_geometry_stiffener_fields.py`:

```python
"""Tests for stiffener-related fields on PortalFrameGeometry."""

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def _base_geom():
    return PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
    )


def test_defaults_have_no_stiffeners():
    g = _base_geom()
    assert g.column_stiffeners is None
    assert g.rafter_stiffeners is None
    assert g.column_stiffeners_right is None
    assert g.rafter_stiffeners_right is None
    assert g.mirror_columns is True
    assert g.mirror_rafters is True


def test_column_stiffeners_can_be_set():
    g = _base_geom()
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(3.0, "63020"),
        ],
    )
    assert g.column_stiffeners.total_length == 4.5


def test_mirror_off_allows_separate_right_layout():
    g = _base_geom()
    g.mirror_rafters = False
    g.rafter_stiffeners = StiffenerLayout(
        base_section="63020", segments=[StiffenerSegment(6.0, "63020")],
    )
    g.rafter_stiffeners_right = StiffenerLayout(
        base_section="63020S1", segments=[StiffenerSegment(6.0, "63020S1")],
    )
    assert g.rafter_stiffeners.base_section == "63020"
    assert g.rafter_stiffeners_right.base_section == "63020S1"
```

- [ ] **Step 3.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_geometry_stiffener_fields.py -v`
Expected: AttributeError on `column_stiffeners`.

- [ ] **Step 3.3: Add the fields**

In `portal_frame/models/geometry.py`, add an import at the top:

```python
from portal_frame.models.stiffeners import StiffenerLayout
```

Then extend `PortalFrameGeometry` (around lines 57–79). Add these fields immediately after `crane_rail_height: float | None = None`:

```python
    # ── Stiffener layouts (None = no segmentation, current behaviour) ──
    column_stiffeners: StiffenerLayout | None = None
    rafter_stiffeners: StiffenerLayout | None = None
    mirror_columns: bool = True
    mirror_rafters: bool = True
    column_stiffeners_right: StiffenerLayout | None = None
    rafter_stiffeners_right: StiffenerLayout | None = None
```

- [ ] **Step 3.4: Run the test and confirm it passes**

Run: `python -m pytest tests/test_geometry_stiffener_fields.py -v`
Expected: 3 passed.

- [ ] **Step 3.5: Run full suite for regressions**

Run: `python -m pytest tests/ -v`
Expected: All previously passing tests still pass.

- [ ] **Step 3.6: Commit**

```bash
git add portal_frame/models/geometry.py tests/test_geometry_stiffener_fields.py
git commit -m "feat(geometry): add stiffener-layout fields to PortalFrameGeometry"
```

---

## Task 4: `_apply_stiffener_segments` topology splitter

**Files:**
- Modify: `portal_frame/models/geometry.py`
- Test:   `tests/test_geometry_stiffener_split.py` (new)

Goal: Implement the topology pass that walks each column / rafter, splits it into sub-members per `StiffenerLayout`, and populates `section_assignments`.

- [ ] **Step 4.1: Write the failing test (small case first — symmetric mirrored rafter)**

Create `tests/test_geometry_stiffener_split.py`:

```python
"""Tests for PortalFrameGeometry._apply_stiffener_segments."""

import math

import pytest

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def _gable_geom_with_rafter_layout(rafter_layout):
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.rafter_stiffeners = rafter_layout
    return g


def test_no_stiffeners_keeps_original_topology():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    topo = g.to_topology()
    # 5 nodes / 4 members (gable, no crane, no stiffeners)
    assert len(topo.nodes) == 5
    assert len(topo.members) == 4
    # section_assignments should be present and base only
    assert topo.section_assignments == {1: "<column>", 2: "<rafter>"}


def test_rafter_split_produces_extra_members_and_nodes():
    # Rafter length for 10 m span, 5 deg pitch (symmetric), apex at x=5
    # Rafter axial length = sqrt(5^2 + (5*tan5)^2)
    apex_x = 5.0
    rafter_len = math.sqrt(apex_x**2 + (apex_x * math.tan(math.radians(5)))**2)
    layout = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(2.0, "63020S2"),
            StiffenerSegment(rafter_len - 2.0, "63020"),
        ],
    )
    g = _gable_geom_with_rafter_layout(layout)
    topo = g.to_topology()

    # Original 5 nodes + 2 split points (one on each rafter due to mirror)
    assert len(topo.nodes) == 5 + 2
    # Original 4 members; 2 rafters each split into 2 -> +2 members net
    assert len(topo.members) == 4 + 2

    # section_assignments should include 63020S2 and 63020
    sec_names = set(topo.section_assignments.values())
    assert "63020S2" in sec_names
    assert "63020" in sec_names


def test_column_split_with_mirror():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(2.5, "63020"),
        ],
    )
    topo = g.to_topology()
    # 5 + 2 (one split per column)
    assert len(topo.nodes) == 7
    # 4 + 2
    assert len(topo.members) == 6


def test_layout_length_mismatch_raises():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(99.0, "63020")],  # wrong length
    )
    with pytest.raises(ValueError, match="does not match member length"):
        g.to_topology()


def test_mirror_off_uses_separate_right_layout():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    apex_x = 5.0
    rafter_len = math.sqrt(apex_x**2 + (apex_x * math.tan(math.radians(5)))**2)
    g.mirror_rafters = False
    g.rafter_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(2.0, "63020S2"),
            StiffenerSegment(rafter_len - 2.0, "63020"),
        ],
    )
    g.rafter_stiffeners_right = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(rafter_len, "63020")],  # no split right
    )
    topo = g.to_topology()
    # Left rafter splits into 2; right stays whole.
    # 5 + 1 (one split node) = 6 nodes
    assert len(topo.nodes) == 6
    # 4 + 1 = 5 members
    assert len(topo.members) == 5
```

- [ ] **Step 4.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_geometry_stiffener_split.py -v`
Expected: tests fail (no `_apply_stiffener_segments`, no `section_assignments` populated).

- [ ] **Step 4.3: Implement the splitter**

In `portal_frame/models/geometry.py`:

(a) Update `to_topology()` to populate `section_assignments` and call the new pass. Replace the existing `to_topology` method with:

```python
    def to_topology(self) -> FrameTopology:
        """Dispatch to the appropriate topology builder."""
        if self.roof_type == "mono":
            topo = self._build_mono_topology()
        else:
            topo = self._build_gable_topology()
        topo.section_assignments = {1: "<column>", 2: "<rafter>"}
        topo = self._insert_crane_brackets(topo)
        topo = self._apply_stiffener_segments(topo)
        return topo
```

(b) Add the splitter method. Place it after `_insert_crane_brackets` and before `_build_gable_topology`:

```python
    def _apply_stiffener_segments(self, topo: FrameTopology) -> FrameTopology:
        """Split column / rafter members into sub-members per StiffenerLayout.

        - Columns (section_id == 1): start = base node, end = knee node.
            mirror_columns=True applies column_stiffeners to BOTH columns.
        - Rafters (section_id == 2): start = knee node, end = apex node.
            For the right rafter under mirror, segments are reversed so that
            the knee-end stays adjacent to the right knee.
        """
        from portal_frame.models.stiffeners import (
            StiffenerLayout, validate_layout_length,
        )

        col_layout = self.column_stiffeners
        col_layout_r = (col_layout if self.mirror_columns
                        else self.column_stiffeners_right)
        raf_layout = self.rafter_stiffeners
        raf_layout_r = (raf_layout if self.mirror_rafters
                        else self.rafter_stiffeners_right)

        if all(layout is None for layout in
               (col_layout, col_layout_r, raf_layout, raf_layout_r)):
            return topo

        # Allocate fresh IDs for new sections/nodes/members
        next_node_id = max(topo.nodes) + 1
        next_member_id = max(topo.members) + 1
        # section_id allocation: 1=col base name, 2=raf base name, 3+ = others
        next_section_id = max(topo.section_assignments) + 1
        # Reuse same section_id for the same name across the topology
        name_to_id: dict[str, int] = {}

        # Group columns by base x (left vs right), rafters left-of-apex vs right
        apex_x = self.apex_x
        columns_left = []
        columns_right = []
        rafters_left = []
        rafters_right = []
        for m in list(topo.members.values()):
            n_start = topo.nodes[m.node_start]
            n_end = topo.nodes[m.node_end]
            if m.section_id == 1:
                if min(n_start.x, n_end.x) < apex_x / 2:
                    columns_left.append(m)
                else:
                    columns_right.append(m)
            elif m.section_id == 2:
                # Determine handedness by comparing midpoint x to apex_x
                mid_x = 0.5 * (n_start.x + n_end.x)
                if mid_x < apex_x:
                    rafters_left.append(m)
                else:
                    rafters_right.append(m)

        def section_id_for(name: str, role_id: int) -> int:
            """Allocate or reuse a section_id for `name`. role_id (1 or 2)
            is reused if the name matches the existing role's name."""
            nonlocal next_section_id
            existing = topo.section_assignments.get(role_id)
            if existing == name:
                return role_id
            if name in name_to_id:
                return name_to_id[name]
            sid = next_section_id
            next_section_id += 1
            name_to_id[name] = sid
            topo.section_assignments[sid] = name
            return sid

        def split_member(m, layout, *, reverse: bool, role_id: int):
            """Replace member m with N sub-members per layout, walking from
            its 'start' joint. If reverse=True, segments are taken in
            reverse order (used for mirrored right side)."""
            nonlocal next_node_id, next_member_id

            n_start = topo.nodes[m.node_start]
            n_end = topo.nodes[m.node_end]

            # Choose start/end so we walk in the layout's natural direction:
            # column: start = lower y (base); rafter: start = lower y (knee)
            if role_id == 1:
                if n_start.y > n_end.y:
                    n_start, n_end = n_end, n_start
                    a_id, b_id = m.node_end, m.node_start
                else:
                    a_id, b_id = m.node_start, m.node_end
            else:  # rafter — start = lower y end (knee)
                if n_start.y > n_end.y:
                    n_start, n_end = n_end, n_start
                    a_id, b_id = m.node_end, m.node_start
                else:
                    a_id, b_id = m.node_start, m.node_end

            dx = n_end.x - n_start.x
            dy = n_end.y - n_start.y
            length = math.hypot(dx, dy)
            validate_layout_length(layout, length)

            segs = list(reversed(layout.segments)) if reverse else list(layout.segments)

            del topo.members[m.id]

            cumulative = 0.0
            prev_id = a_id
            ux = dx / length
            uy = dy / length
            for i, seg in enumerate(segs):
                cumulative += seg.length_m
                if i == len(segs) - 1:
                    end_id = b_id
                else:
                    nx = n_start.x + ux * cumulative
                    ny = n_start.y + uy * cumulative
                    new_node = Node(next_node_id, nx, ny)
                    topo.nodes[next_node_id] = new_node
                    end_id = next_node_id
                    next_node_id += 1
                sid = section_id_for(seg.section_name, role_id)
                topo.members[next_member_id] = Member(
                    next_member_id, prev_id, end_id, sid,
                )
                next_member_id += 1
                prev_id = end_id

        # Apply layouts
        if col_layout is not None:
            for m in columns_left:
                split_member(m, col_layout, reverse=False, role_id=1)
        if col_layout_r is not None and (col_layout_r is not col_layout):
            for m in columns_right:
                split_member(m, col_layout_r, reverse=False, role_id=1)
        elif col_layout is not None and self.mirror_columns:
            for m in columns_right:
                split_member(m, col_layout, reverse=False, role_id=1)

        if raf_layout is not None:
            for m in rafters_left:
                split_member(m, raf_layout, reverse=False, role_id=2)
        if raf_layout_r is not None and (raf_layout_r is not raf_layout):
            for m in rafters_right:
                split_member(m, raf_layout_r, reverse=False, role_id=2)
        elif raf_layout is not None and self.mirror_rafters:
            for m in rafters_right:
                split_member(m, raf_layout, reverse=True, role_id=2)

        return topo
```

- [ ] **Step 4.4: Run the test**

Run: `python -m pytest tests/test_geometry_stiffener_split.py -v`
Expected: 5 passed. If a test fails on node/member counts, double-check the column/rafter grouping (apex_x split rule); if it fails on `section_assignments`, confirm `to_topology` populates the placeholder map *before* the splitter runs.

- [ ] **Step 4.5: Run the full suite**

Run: `python -m pytest tests/ -v`
Expected: All previously passing tests pass. The placeholder names `<column>` and `<rafter>` should not break anything because no consumer reads `section_assignments` yet.

- [ ] **Step 4.6: Commit**

```bash
git add portal_frame/models/geometry.py tests/test_geometry_stiffener_split.py
git commit -m "feat(topology): split columns/rafters by StiffenerLayout"
```

---

## Task 5: Plumb section names into `section_assignments`

**Files:**
- Modify: `portal_frame/models/geometry.py`
- Modify: `portal_frame/io/spacegass_writer.py`
- Modify: `portal_frame/solvers/pynite_solver.py`
- Modify: `portal_frame/gui/analysis_runner.py` (if it builds AnalysisRequest manually — verify and update)
- Test:   extend `tests/test_geometry_stiffener_split.py`

Goal: Replace the placeholder `<column>` / `<rafter>` strings with real section names. The splitter already does this for sub-members; here we set the **base** entries (1 and 2) to the actual column/rafter section name supplied by the caller.

The cleanest approach is to add an optional helper `to_topology_with_sections(col_name, raf_name)` so existing `to_topology()` calls keep working with placeholders, and new call sites pass real names.

- [ ] **Step 5.1: Write the failing test**

Append to `tests/test_geometry_stiffener_split.py`:

```python
def test_to_topology_with_sections_sets_base_names():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    topo = g.to_topology_with_sections("63020", "650180295S2")
    assert topo.section_assignments[1] == "63020"
    assert topo.section_assignments[2] == "650180295S2"


def test_to_topology_with_sections_includes_stiffener_names():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(2.5, "63020"),
        ],
    )
    topo = g.to_topology_with_sections("63020", "650180295S2")
    names = set(topo.section_assignments.values())
    assert "63020" in names
    assert "63020S2" in names
    assert "650180295S2" in names
```

- [ ] **Step 5.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_geometry_stiffener_split.py -v`
Expected: AttributeError — `to_topology_with_sections` does not exist.

- [ ] **Step 5.3: Add the helper**

In `portal_frame/models/geometry.py`, add the method to `PortalFrameGeometry` immediately below `to_topology`:

```python
    def to_topology_with_sections(self, column_section_name: str,
                                  rafter_section_name: str) -> FrameTopology:
        """Like to_topology() but seeds section_assignments with real names.

        Use this from solver / writer call sites that know which sections
        were chosen. The legacy to_topology() leaves placeholder names; the
        splitter still populates names for stiffener segments correctly.
        """
        if self.roof_type == "mono":
            topo = self._build_mono_topology()
        else:
            topo = self._build_gable_topology()
        topo.section_assignments = {
            1: column_section_name,
            2: rafter_section_name,
        }
        topo = self._insert_crane_brackets(topo)
        topo = self._apply_stiffener_segments(topo)
        return topo
```

- [ ] **Step 5.4: Run tests**

Run: `python -m pytest tests/test_geometry_stiffener_split.py -v`
Expected: 7 passed.

- [ ] **Step 5.5: Wire the writer / solver / analysis_runner to use the new helper**

In `portal_frame/io/config.py` (around line 93), change:

```python
    topology = config.geometry.to_topology()
```
to:
```python
    topology = config.geometry.to_topology_with_sections(
        col_sec.name, raf_sec.name,
    )
```

Search for other call sites:

Run: `python -m pytest tests/ --co -q 2>&1 | head -5`  *(sanity check)*

Then:

```bash
grep -rn "to_topology()" portal_frame/ tests/
```

Update each non-test call site that has access to the column / rafter section names to use `to_topology_with_sections(col.name, raf.name)`. Likely call sites:
- `portal_frame/gui/analysis_runner.py` — `_generate` and `_analyse`
- `portal_frame/cli.py`

Leave any test-only call sites untouched (they don't depend on real section names).

- [ ] **Step 5.6: Run the full test suite**

Run: `python -m pytest tests/ -v`
Expected: All tests pass. If anything broke, the cause is most likely a consumer reading `section_assignments[id]` and getting the placeholder `<column>` — switch its caller to the new helper.

- [ ] **Step 5.7: Commit**

```bash
git add -u
git commit -m "feat(topology): plumb section names through to section_assignments"
```

---

## Task 6: PyNite solver consumes `section_assignments`

**Files:**
- Modify: `portal_frame/solvers/pynite_solver.py`
- Test:   `tests/test_pynite_stiffener.py` (new)

Goal: `_new_model` must call `add_section()` once per unique section name in `topology.section_assignments`, and `add_member` must reference the right section per sub-member.

- [ ] **Step 6.1: Write the failing test**

Create `tests/test_pynite_stiffener.py`:

```python
"""End-to-end PyNite analysis with a stiffened column."""

import math

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.models.loads import LoadInput
from portal_frame.models.supports import SupportCondition
from portal_frame.io.section_library import load_all_sections, get_section
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver


def test_solver_runs_with_stiffener_split():
    library = load_all_sections()
    col = get_section("63020", library)
    raf = get_section("63020", library)

    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(2.5, "63020"),
        ],
    )
    topology = g.to_topology_with_sections(col.name, raf.name)

    req = AnalysisRequest(
        topology=topology,
        column_section=col,
        rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        load_input=LoadInput(
            dead_load_roof=0.15,
            dead_load_wall=0.10,
            live_load_roof=0.25,
            wind_cases=[],
            include_self_weight=True,
        ),
        span=g.span,
        eave_height=g.eave_height,
        roof_pitch=g.roof_pitch,
        bay_spacing=g.bay_spacing,
    )

    solver = PyNiteSolver()
    solver.build_model(req)
    result = solver.solve()
    assert result.solved
    # Solver should have produced case results for at least G + Q
    assert "G" in solver.output.case_results
    assert "Q" in solver.output.case_results
```

- [ ] **Step 6.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_pynite_stiffener.py -v`
Expected: KeyError or "section not defined" — the solver currently only knows "Col" and "Raf".

- [ ] **Step 6.3: Modify `_new_model` to register all sections**

In `portal_frame/solvers/pynite_solver.py`, replace the section-registration and member-construction blocks (currently around lines 128–161). Replace:

```python
        # Sections
        col = r.column_section
        raf = r.rafter_section
        model.add_section("Col", col.Ax_m, col.Iy_m, col.Iz_m, col.J_m)
        model.add_section("Raf", raf.Ax_m, raf.Iy_m, raf.Iz_m, raf.J_m)
```

with:

```python
        # Sections — one entry per unique name in section_assignments.
        # Falls back to {1: column, 2: rafter} for legacy topologies.
        sec_assignments = (r.topology.section_assignments
                           or {1: r.column_section.name,
                               2: r.rafter_section.name})
        section_lookup = self._build_section_lookup(r, sec_assignments)
        for sid, sec_name in sec_assignments.items():
            sec = section_lookup[sec_name]
            model.add_section(
                f"S{sid}", sec.Ax_m, sec.Iy_m, sec.Iz_m, sec.J_m,
            )
```

Replace the existing member loop:

```python
        # Members
        for mid, mem in r.topology.members.items():
            sec_name = "Col" if mem.section_id == 1 else "Raf"
            model.add_member(f"M{mid}", f"N{mem.node_start}",
                             f"N{mem.node_end}", "Steel", sec_name)
```

with:

```python
        # Members — name section by section_id
        for mid, mem in r.topology.members.items():
            model.add_member(
                f"M{mid}", f"N{mem.node_start}", f"N{mem.node_end}",
                "Steel", f"S{mem.section_id}",
            )
```

Add the helper method `_build_section_lookup` to `PyNiteSolver`. Place it after `_compute_partial_ktheta`:

```python
    def _build_section_lookup(self, r, sec_assignments):
        """Resolve every section name in sec_assignments to a CFS_Section.

        Section objects come from r.column_section / r.rafter_section first,
        then fall back to the loaded XML library. Built once per solve.
        """
        from portal_frame.io.section_library import load_all_sections, get_section
        lookup = {
            r.column_section.name: r.column_section,
            r.rafter_section.name: r.rafter_section,
        }
        missing = {n for n in sec_assignments.values() if n not in lookup}
        if missing:
            library = load_all_sections()
            for name in missing:
                lookup[name] = get_section(name, library)
        return lookup
```

- [ ] **Step 6.4: Run the test**

Run: `python -m pytest tests/test_pynite_stiffener.py -v`
Expected: 1 passed.

- [ ] **Step 6.5: Run the full suite**

Run: `python -m pytest tests/ -v`
Expected: All tests pass.

- [ ] **Step 6.6: Commit**

```bash
git add portal_frame/solvers/pynite_solver.py tests/test_pynite_stiffener.py
git commit -m "feat(solver): PyNite registers sections from topology.section_assignments"
```

---

## Task 7: Per-sub-member capacity check

**Files:**
- Modify: `portal_frame/standards/cfs_check.py`
- Test:   `tests/test_cfs_check_stiffeners.py` (new)

Goal: `check_all_members` looks up each sub-member's section name from `topology.section_assignments` and runs `check_member` per sub-member. The original member-level `L_col` / `L_raf` is reused for every sub-member.

- [ ] **Step 7.1: Write the failing test**

Create `tests/test_cfs_check_stiffeners.py`:

```python
"""Per-sub-member capacity check uses section_assignments + member-level Le."""

from portal_frame.models.geometry import (
    FrameTopology, Node, Member,
)
from portal_frame.models.sections import CFS_Section
from portal_frame.analysis.results import (
    CaseResult, MemberResult, MemberStationResult,
)
from portal_frame.standards.cfs_check import check_all_members


def _stub_section(name, Ax=600.0, Iz=1e6):
    return CFS_Section(
        name=name, library="lib", library_name="FS", group="G",
        Ax=Ax, J=1e3, Iy=1e5, Iz=Iz,
    )


def test_check_all_members_per_subsegment():
    # Topology: 1 column split into 2 sub-members + 1 rafter, all S-IDs distinct.
    nodes = {
        1: Node(1, 0.0, 0.0),
        2: Node(2, 0.0, 1.5),  # mid-column node
        3: Node(3, 0.0, 4.0),  # knee
        4: Node(4, 5.0, 4.4),  # apex
    }
    members = {
        1: Member(1, 1, 2, 1),  # base column segment (63020)
        2: Member(2, 2, 3, 3),  # upper column segment (63020S2)
        3: Member(3, 3, 4, 2),  # rafter (63020)
    }
    topo = FrameTopology(
        nodes=nodes, members=members,
        section_assignments={1: "63020", 2: "63020", 3: "63020S2"},
    )

    # Build dummy envelope curves with one station each (just to exercise
    # the per-sub-member dispatch — capacity-table lookup may return None).
    def stations():
        return [MemberStationResult(
            station=0.0, x=0.0, y=0.0, axial=0.0, shear=0.0, moment=0.0,
            dy_local=0.0, dx_local=0.0,
        )]
    max_cr = CaseResult(name="ULS-1", members={
        mid: MemberResult(member_id=mid, stations=stations())
        for mid in members
    })
    min_cr = CaseResult(name="ULS-1", members={
        mid: MemberResult(member_id=mid, stations=stations())
        for mid in members
    })

    col_sec = _stub_section("63020")
    raf_sec = _stub_section("63020")

    checks = check_all_members(
        topology=topo,
        envelope_curves=(max_cr, min_cr),
        column_section=col_sec,
        rafter_section=raf_sec,
        L_col=4.0,
        L_raf=5.5,
    )

    by_id = {c.member_id: c for c in checks}
    # Base column segment: name should be "63020"
    assert by_id[1].section_name == "63020"
    # Upper column segment: name should be "63020S2"
    assert by_id[2].section_name == "63020S2"
    # All column sub-members use L_col = 4.0
    assert by_id[1].L_eff == 4.0
    assert by_id[2].L_eff == 4.0
    # Rafter uses L_raf = 5.5
    assert by_id[3].L_eff == 5.5
```

- [ ] **Step 7.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_cfs_check_stiffeners.py -v`
Expected: assertion failure — current code uses `column_section` regardless of `section_id`, so all column sub-members get `column_section.name` ("63020") rather than the per-segment name.

- [ ] **Step 7.3: Modify `check_all_members`**

In `portal_frame/standards/cfs_check.py`, replace the body of `check_all_members` (currently around lines 142–218). Replace:

```python
    checks: list[MemberDesignCheck] = []
    for mid, member in topology.members.items():
        is_column = member.section_id == 1
        section = column_section if is_column else rafter_section
        role = "col" if is_column else "raf"
        L_eff = L_col if is_column else L_raf
        # ...
```

with:

```python
    # Resolve a CFS_Section per sub-member by name. Fall back to the legacy
    # 1=column / 2=rafter convention when section_assignments is None.
    sec_map = topology.section_assignments
    if sec_map is None:
        sec_map = {1: column_section.name, 2: rafter_section.name}
    section_lookup = _resolve_section_lookup(
        sec_map, column_section, rafter_section,
    )

    checks: list[MemberDesignCheck] = []
    for mid, member in topology.members.items():
        sec_name = sec_map.get(member.section_id)
        section = section_lookup.get(sec_name, column_section)
        # role / L_eff: a member is treated as a column sub-segment iff its
        # base section_id maps to the column section name OR to a known
        # column-stiffener variant. For simplicity here, classify by member
        # geometry — but the simplest robust check is: section_id 1 is
        # always the original column id, and any new ids that came from
        # column-splitting share the column's role. We classify by node
        # heights (column = both nodes share x; rafter = nodes differ in x
        # and y both).
        is_column = _is_column_member(topology, member)
        role = "col" if is_column else "raf"
        L_eff = L_col if is_column else L_raf

        if mid not in max_cr.members or mid not in min_cr.members:
            continue
        # ... rest of the loop body unchanged ...
```

(Keep the rest of the loop body the same — it already reads `section`, `L_eff`, `role`, `mid`.)

Add the two helpers at the bottom of the file:

```python
def _resolve_section_lookup(sec_map, column_section, rafter_section):
    """Map every section name in sec_map to a CFS_Section.

    Falls back to the section library for any name not equal to the
    column/rafter sections passed in by the caller.
    """
    lookup = {
        column_section.name: column_section,
        rafter_section.name: rafter_section,
    }
    missing = {n for n in sec_map.values() if n not in lookup}
    if missing:
        from portal_frame.io.section_library import (
            load_all_sections, get_section,
        )
        library = load_all_sections()
        for name in missing:
            try:
                lookup[name] = get_section(name, library)
            except Exception:
                # Unknown section -> use the column section as a safe stub.
                # check_member will return NO_DATA from the span-table lookup.
                lookup[name] = column_section
    return lookup


def _is_column_member(topology, member) -> bool:
    """A column sub-member has both endpoints at the same x coordinate."""
    n1 = topology.nodes[member.node_start]
    n2 = topology.nodes[member.node_end]
    return abs(n1.x - n2.x) < 1e-6
```

- [ ] **Step 7.4: Run the test**

Run: `python -m pytest tests/test_cfs_check_stiffeners.py -v`
Expected: 1 passed.

- [ ] **Step 7.5: Run the full suite**

Run: `python -m pytest tests/ -v`
Expected: All tests pass.

- [ ] **Step 7.6: Commit**

```bash
git add portal_frame/standards/cfs_check.py tests/test_cfs_check_stiffeners.py
git commit -m "feat(cfs-check): per-sub-member capacity using section_assignments"
```

---

## Task 8: Partial-fixity uses weakest column section

**Files:**
- Modify: `portal_frame/solvers/pynite_solver.py`
- Test:   `tests/test_partial_fixity_stiffeners.py` (new)

Goal: `_compute_partial_ktheta` walks the column stack and picks the smallest `Iz` for the kθ formula when the column is stiffened.

- [ ] **Step 8.1: Write the failing test**

Create `tests/test_partial_fixity_stiffeners.py`:

```python
"""Partial base fixity uses the smallest-Iz section in a stiffened column."""

from portal_frame.models.geometry import (
    FrameTopology, Node, Member,
)
from portal_frame.models.sections import CFS_Section
from portal_frame.models.loads import LoadInput
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver


def _section(name, Iz):
    return CFS_Section(
        name=name, library="lib", library_name="FS", group="G",
        Ax=600.0, J=1e3, Iy=1e5, Iz=Iz,
    )


def test_ktheta_uses_smallest_Iz_in_column_stack():
    # Column with three sub-members: 63020S2 (top stiffener) and 63020 (base+mid)
    Iz_base = 1.0e6
    Iz_S2 = 5.0e6
    nodes = {
        1: Node(1, 0.0, 0.0),
        2: Node(2, 0.0, 1.5),
        3: Node(3, 0.0, 3.0),  # eave/knee
        4: Node(4, 5.0, 3.4),  # apex
        5: Node(5, 10.0, 3.0),
        6: Node(6, 10.0, 0.0),
    }
    members = {
        1: Member(1, 1, 2, 1),  # base column segment (63020)
        2: Member(2, 2, 3, 3),  # upper column segment (63020S2)
        3: Member(3, 3, 4, 2),  # rafter
        4: Member(4, 4, 5, 2),
        5: Member(5, 5, 6, 1),
    }
    topo = FrameTopology(
        nodes=nodes, members=members,
        section_assignments={1: "63020", 2: "63020", 3: "63020S2"},
    )

    base_sec = _section("63020", Iz_base)
    raf_sec = _section("63020", Iz_base)

    req = AnalysisRequest(
        topology=topo,
        column_section=base_sec,
        rafter_section=raf_sec,
        supports=SupportCondition(
            left_base="partial", right_base="partial",
            fixity_percent=50.0,
        ),
        load_input=LoadInput(
            dead_load_roof=0.0, dead_load_wall=0.0, live_load_roof=0.0,
            wind_cases=[], include_self_weight=False,
        ),
        span=10.0, eave_height=3.0, roof_pitch=5.0, bay_spacing=6.0,
    )

    solver = PyNiteSolver()
    solver._request = req

    base_node = nodes[1]
    k_theta = solver._compute_partial_ktheta(base_node)

    # Expected: alpha=0.5, E=200e6 kN/m^2, Iz=Iz_base * 1e-12 m^4, L=3.0
    expected = 0.5 * 4.0 * 200e6 * (Iz_base * 1e-12) / 3.0
    assert k_theta == pytest.approx(expected, rel=1e-9)


def test_ktheta_picks_smallest_when_S2_exists_in_stack():
    """If the column stack has a stiffener variant with larger Iz, use the smaller."""
    import pytest as _pytest  # local alias to keep imports tidy
    Iz_base = 1.0e6
    Iz_S2 = 5.0e6
    nodes = {
        1: Node(1, 0.0, 0.0),
        2: Node(2, 0.0, 1.5),
        3: Node(3, 0.0, 3.0),
        4: Node(4, 5.0, 3.4),
        5: Node(5, 10.0, 3.0),
        6: Node(6, 10.0, 0.0),
    }
    members = {
        # Base segment is the *stronger* one — solver should still pick the
        # weaker (63020) for kθ when present anywhere in the column stack.
        1: Member(1, 1, 2, 3),  # base segment (63020S2, larger Iz)
        2: Member(2, 2, 3, 1),  # upper segment (63020, smaller Iz)
        3: Member(3, 3, 4, 2),
        4: Member(4, 4, 5, 2),
        5: Member(5, 5, 6, 1),
    }
    topo = FrameTopology(
        nodes=nodes, members=members,
        section_assignments={1: "63020", 2: "63020", 3: "63020S2"},
    )

    base_sec_strong = _section("63020S2", Iz_S2)
    raf_sec = _section("63020", Iz_base)
    req = AnalysisRequest(
        topology=topo,
        column_section=base_sec_strong,
        rafter_section=raf_sec,
        supports=SupportCondition(
            left_base="partial", right_base="partial", fixity_percent=50.0,
        ),
        load_input=LoadInput(
            dead_load_roof=0.0, dead_load_wall=0.0, live_load_roof=0.0,
            wind_cases=[], include_self_weight=False,
        ),
        span=10.0, eave_height=3.0, roof_pitch=5.0, bay_spacing=6.0,
    )

    solver = PyNiteSolver()
    solver._request = req
    base_node = nodes[1]
    k_theta = solver._compute_partial_ktheta(base_node)

    # Smallest Iz in the column stack is Iz_base (63020), not Iz_S2.
    expected = 0.5 * 4.0 * 200e6 * (Iz_base * 1e-12) / 3.0
    assert k_theta == _pytest.approx(expected, rel=1e-9)
```

Add `import pytest` at the top of the file.

- [ ] **Step 8.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_partial_fixity_stiffeners.py -v`
Expected: second test fails — current implementation uses `r.column_section.Iz_m` (the strong one) directly.

- [ ] **Step 8.3: Modify `_compute_partial_ktheta`**

In `portal_frame/solvers/pynite_solver.py`, modify `_compute_partial_ktheta` to scan the column stack. Replace its body:

```python
        E = 200e6  # kN/m^2, matches add_material("Steel", 200e6, ...)
        Iz = r.column_section.Iz_m
```

with:

```python
        E = 200e6  # kN/m^2, matches add_material("Steel", 200e6, ...)
        Iz = self._weakest_column_Iz_m(base_node)
```

Add the helper method just below `_compute_partial_ktheta`:

```python
    def _weakest_column_Iz_m(self, base_node) -> float:
        """Smallest Iz_m across all column sub-members above this base node.

        Used by partial-fixity kθ so a stiffened upper column does not
        over-state rotational stiffness at the base. Falls back to
        `r.column_section.Iz_m` when section_assignments is unset.
        """
        r = self._request
        sec_map = r.topology.section_assignments
        if sec_map is None:
            return r.column_section.Iz_m

        # Build a lookup name -> CFS_Section.
        lookup = {r.column_section.name: r.column_section,
                  r.rafter_section.name: r.rafter_section}
        missing = {n for n in sec_map.values() if n not in lookup}
        if missing:
            from portal_frame.io.section_library import (
                load_all_sections, get_section,
            )
            library = load_all_sections()
            for name in missing:
                try:
                    lookup[name] = get_section(name, library)
                except Exception:
                    pass  # leave it out; weakest-Iz scan ignores unknowns

        # Find column sub-members above this base node — same x as base.
        x0 = base_node.x
        col_section_names = set()
        for m in r.topology.members.values():
            n_start = r.topology.nodes[m.node_start]
            n_end = r.topology.nodes[m.node_end]
            if abs(n_start.x - x0) < 1e-6 and abs(n_end.x - x0) < 1e-6:
                name = sec_map.get(m.section_id)
                if name is not None:
                    col_section_names.add(name)

        candidates = [lookup[n].Iz_m for n in col_section_names if n in lookup]
        if not candidates:
            return r.column_section.Iz_m
        return min(candidates)
```

- [ ] **Step 8.4: Run the test**

Run: `python -m pytest tests/test_partial_fixity_stiffeners.py -v`
Expected: 2 passed.

- [ ] **Step 8.5: Run the full suite**

Run: `python -m pytest tests/ -v`
Expected: All tests pass.

- [ ] **Step 8.6: Commit**

```bash
git add portal_frame/solvers/pynite_solver.py tests/test_partial_fixity_stiffeners.py
git commit -m "feat(supports): partial fixity uses smallest column-stack Iz"
```

---

## Task 9: SpaceGass writer emits per-name SECTIONS + sub-members

**Files:**
- Modify: `portal_frame/io/spacegass_writer.py`
- Test:   `tests/test_spacegass_writer_stiffeners.py` (new)

Goal: `_sections()` emits one row per distinct name in `section_assignments`, all referencing the FS library; `_members()` continues to emit every member (already correct).

- [ ] **Step 9.1: Write the failing test**

Create `tests/test_spacegass_writer_stiffeners.py`:

```python
"""SpaceGass SECTIONS block emits one row per unique name in topology."""

from portal_frame.models.geometry import (
    FrameTopology, Node, Member, PortalFrameGeometry,
)
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.models.loads import LoadInput
from portal_frame.models.supports import SupportCondition
from portal_frame.io.section_library import load_all_sections, get_section
from portal_frame.io.spacegass_writer import SpaceGassWriter


def test_sections_block_lists_every_unique_name():
    library = load_all_sections()
    col = get_section("63020", library)
    raf = get_section("63020", library)

    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(2.5, "63020"),
        ],
    )
    topo = g.to_topology_with_sections(col.name, raf.name)

    writer = SpaceGassWriter(
        topology=topo,
        column_section=col,
        rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        loads=LoadInput(
            dead_load_roof=0.15, dead_load_wall=0.10, live_load_roof=0.25,
            wind_cases=[], include_self_weight=True,
        ),
        span=g.span, eave_height=g.eave_height,
        roof_pitch=g.roof_pitch, bay_spacing=g.bay_spacing,
    )

    sections_block = writer._sections()
    assert '"63020"' in sections_block
    assert '"63020S2"' in sections_block
    # No duplicate "63020" rows: one for the column base, one for the rafter
    # (same name) is permitted only if section_assignments has duplicates,
    # so we just count distinct (sec_id, name) entries.
    lines = [ln for ln in sections_block.splitlines()
             if ln and not ln.startswith("SECTIONS")]
    # Expect exactly len(section_assignments) data lines
    assert len(lines) == len(topo.section_assignments)
```

- [ ] **Step 9.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_spacegass_writer_stiffeners.py -v`
Expected: failure — current `_sections()` only emits 2 hardcoded rows.

- [ ] **Step 9.3: Modify `_sections()`**

In `portal_frame/io/spacegass_writer.py`, replace `_sections` (around lines 198–203):

```python
    def _sections(self) -> str:
        lines = ["SECTIONS"]
        sec_map = self.topology.section_assignments or {
            1: self.col_sec.name,
            2: self.raf_sec.name,
        }
        # Resolve every name to a section so we can emit library_name.
        section_lookup = self._resolve_section_lookup(sec_map)
        for sid in sorted(sec_map):
            name = sec_map[sid]
            sec = section_lookup.get(name)
            lib = sec.library_name if sec is not None else self.col_sec.library_name
            lines.append(f'{sid},"{name}","{lib}"')
        lines.append("")
        return "\n".join(lines)

    def _resolve_section_lookup(self, sec_map):
        lookup = {self.col_sec.name: self.col_sec,
                  self.raf_sec.name: self.raf_sec}
        missing = {n for n in sec_map.values() if n not in lookup}
        if missing:
            from portal_frame.io.section_library import (
                load_all_sections, get_section,
            )
            library = load_all_sections()
            for name in missing:
                try:
                    lookup[name] = get_section(name, library)
                except Exception:
                    pass
        return lookup
```

- [ ] **Step 9.4: Run the test**

Run: `python -m pytest tests/test_spacegass_writer_stiffeners.py -v`
Expected: 1 passed.

- [ ] **Step 9.5: Add a stiffener summary header comment (optional but specified)**

Still in `spacegass_writer.py`, find the header area built by `_header()` (search for `def _header`). Append a stiffener summary line if any stiffener layout is present. After the existing header lines, add:

```python
        if self.topology.section_assignments and len(self.topology.section_assignments) > 2:
            unique = sorted(set(self.topology.section_assignments.values()))
            lines.append(f'! Stiffener layout: sections = {", ".join(unique)}')
```

(Adjust the exact location based on the header method's structure — the goal is one comment line in the SpaceGass output starting with `!` so SpaceGass treats it as a comment.)

- [ ] **Step 9.6: Run the full suite**

Run: `python -m pytest tests/ -v`
Expected: All tests pass.

- [ ] **Step 9.7: Commit**

```bash
git add portal_frame/io/spacegass_writer.py tests/test_spacegass_writer_stiffeners.py
git commit -m "feat(spacegass): emit one SECTIONS row per unique section name"
```

---

## Task 10: JSON config persistence (back-compat)

**Files:**
- Modify: `portal_frame/io/config.py`
- Test:   `tests/test_config_stiffeners.py` (new)

Goal: Round-trip `column_stiffeners`, `rafter_stiffeners`, `mirror_*`, and `*_stiffeners_right` through JSON. Missing fields default to `None` / `True` (current behaviour).

- [ ] **Step 10.1: Write the failing test**

Create `tests/test_config_stiffeners.py`:

```python
"""JSON config round-trip with stiffener layouts."""

from portal_frame.io.config import FrameConfig, _layout_from_dict, _layout_to_dict
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def test_back_compat_no_stiffeners_field():
    cfg = {
        "geometry": {"span": 10.0, "eave_height": 4.0, "roof_pitch": 5.0},
        "sections": {"column": "63020", "rafter": "63020"},
        "supports": {"left_base": "pinned", "right_base": "pinned"},
        "loads": {"dead_load_roof": 0.15, "dead_load_wall": 0.10,
                  "live_load_roof": 0.25, "wind_cases": []},
    }
    fc = FrameConfig.from_dict(cfg)
    assert fc.geometry.column_stiffeners is None
    assert fc.geometry.rafter_stiffeners is None
    assert fc.geometry.mirror_columns is True
    assert fc.geometry.mirror_rafters is True


def test_layout_round_trip():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(3.0, "63020"),
        ],
    )
    d = _layout_to_dict(layout)
    assert d["base_section"] == "63020"
    assert d["segments"] == [
        {"length_m": 1.5, "section_name": "63020S2"},
        {"length_m": 3.0, "section_name": "63020"},
    ]
    back = _layout_from_dict(d)
    assert back.base_section == layout.base_section
    assert back.segments == layout.segments


def test_from_dict_loads_stiffeners():
    cfg = {
        "geometry": {
            "span": 10.0, "eave_height": 4.0, "roof_pitch": 5.0,
            "column_stiffeners": {
                "base_section": "63020",
                "segments": [
                    {"length_m": 1.5, "section_name": "63020S2"},
                    {"length_m": 2.5, "section_name": "63020"},
                ],
            },
            "mirror_columns": True,
            "rafter_stiffeners": None,
        },
        "sections": {"column": "63020", "rafter": "63020"},
        "supports": {"left_base": "pinned", "right_base": "pinned"},
        "loads": {"dead_load_roof": 0.15, "dead_load_wall": 0.10,
                  "live_load_roof": 0.25, "wind_cases": []},
    }
    fc = FrameConfig.from_dict(cfg)
    cs = fc.geometry.column_stiffeners
    assert cs is not None
    assert cs.base_section == "63020"
    assert len(cs.segments) == 2
    assert cs.segments[0].section_name == "63020S2"
```

- [ ] **Step 10.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_config_stiffeners.py -v`
Expected: ImportError on `_layout_from_dict` / `_layout_to_dict`, plus failures because `from_dict` does not read stiffener fields.

- [ ] **Step 10.3: Add helpers and wire into `FrameConfig.from_dict`**

In `portal_frame/io/config.py`, add at module top:

```python
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def _layout_from_dict(d: dict | None) -> StiffenerLayout | None:
    if d is None:
        return None
    return StiffenerLayout(
        base_section=d["base_section"],
        segments=[StiffenerSegment(s["length_m"], s["section_name"])
                  for s in d.get("segments", [])],
    )


def _layout_to_dict(layout: StiffenerLayout | None) -> dict | None:
    if layout is None:
        return None
    return {
        "base_section": layout.base_section,
        "segments": [
            {"length_m": s.length_m, "section_name": s.section_name}
            for s in layout.segments
        ],
    }
```

In `FrameConfig.from_dict`, after the existing `geom = PortalFrameGeometry(...)` block, populate the stiffener fields:

```python
        geom.column_stiffeners = _layout_from_dict(g.get("column_stiffeners"))
        geom.rafter_stiffeners = _layout_from_dict(g.get("rafter_stiffeners"))
        geom.column_stiffeners_right = _layout_from_dict(g.get("column_stiffeners_right"))
        geom.rafter_stiffeners_right = _layout_from_dict(g.get("rafter_stiffeners_right"))
        geom.mirror_columns = g.get("mirror_columns", True)
        geom.mirror_rafters = g.get("mirror_rafters", True)
```

- [ ] **Step 10.4: Run the test**

Run: `python -m pytest tests/test_config_stiffeners.py -v`
Expected: 3 passed.

- [ ] **Step 10.5: Run full suite**

Run: `python -m pytest tests/ -v`
Expected: All tests pass.

- [ ] **Step 10.6: Commit**

```bash
git add portal_frame/io/config.py tests/test_config_stiffeners.py
git commit -m "feat(config): JSON round-trip for stiffener layouts (back-compat)"
```

---

## Task 11: Section usage helper (for mass readout + SpaceGass header)

**Files:**
- Create: `portal_frame/analysis/section_usage.py`
- Test:   `tests/test_section_usage.py` (new)

- [ ] **Step 11.1: Write the failing test**

Create `tests/test_section_usage.py`:

```python
"""Tests for analysis.section_usage.compute_section_usage."""

import math

import pytest

from portal_frame.models.geometry import (
    FrameTopology, Node, Member,
)
from portal_frame.models.sections import CFS_Section
from portal_frame.analysis.section_usage import (
    compute_section_usage, SectionUsage,
)


def _section(name, Ax_mm2=600.0):
    return CFS_Section(
        name=name, library="lib", library_name="FS", group="G",
        Ax=Ax_mm2, J=1e3, Iy=1e5, Iz=1e6,
    )


def test_compute_section_usage_aggregates_lengths_and_mass():
    nodes = {
        1: Node(1, 0.0, 0.0),
        2: Node(2, 0.0, 1.5),
        3: Node(3, 0.0, 4.0),
    }
    members = {
        1: Member(1, 1, 2, 1),  # 1.5 m of "63020"
        2: Member(2, 2, 3, 3),  # 2.5 m of "63020S2"
    }
    topo = FrameTopology(
        nodes=nodes, members=members,
        section_assignments={1: "63020", 2: "63020", 3: "63020S2"},
    )
    sec_lookup = {
        "63020": _section("63020", Ax_mm2=600.0),
        "63020S2": _section("63020S2", Ax_mm2=750.0),
    }
    usage = compute_section_usage(topo, sec_lookup)

    # 7850 kg/m^3 * 1e-6 m^2/mm^2 = 7.85e-3 kg/(m*mm^2)
    expected_mass_63020 = 1.5 * 600.0 * 7.85e-3
    expected_mass_S2 = 2.5 * 750.0 * 7.85e-3

    assert usage["63020"] == SectionUsage(
        section_name="63020",
        length_m=pytest.approx(1.5),
        mass_kg=pytest.approx(expected_mass_63020),
    )
    assert usage["63020S2"] == SectionUsage(
        section_name="63020S2",
        length_m=pytest.approx(2.5),
        mass_kg=pytest.approx(expected_mass_S2),
    )
```

- [ ] **Step 11.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_section_usage.py -v`
Expected: ImportError.

- [ ] **Step 11.3: Implement the helper**

Create `portal_frame/analysis/section_usage.py`:

```python
"""Section usage aggregator — per-section length + mass over a topology."""

import math
from dataclasses import dataclass

STEEL_DENSITY_KG_M3 = 7850.0


@dataclass(eq=True)
class SectionUsage:
    section_name: str
    length_m: float
    mass_kg: float


def compute_section_usage(topology, section_lookup) -> dict[str, SectionUsage]:
    """Aggregate per-section length and mass across all members in topology.

    Args:
        topology: FrameTopology with section_assignments populated.
        section_lookup: dict[str, CFS_Section] used to read Ax (mm^2).
            Sections missing from the lookup contribute length but mass=0.
    Returns:
        dict mapping section_name -> SectionUsage (sorted insertion order).
    """
    sec_map = topology.section_assignments or {}
    accum: dict[str, list[float]] = {}  # name -> [length_m, mass_kg]

    for m in topology.members.values():
        name = sec_map.get(m.section_id)
        if name is None:
            continue
        n1 = topology.nodes[m.node_start]
        n2 = topology.nodes[m.node_end]
        L = math.hypot(n2.x - n1.x, n2.y - n1.y)

        sec = section_lookup.get(name)
        # Ax is in mm^2; mass per metre = density * area (m^2)
        mass_per_m = (
            STEEL_DENSITY_KG_M3 * (sec.Ax * 1e-6) if sec is not None else 0.0
        )
        mass = L * mass_per_m

        if name not in accum:
            accum[name] = [0.0, 0.0]
        accum[name][0] += L
        accum[name][1] += mass

    return {
        name: SectionUsage(name, vals[0], vals[1])
        for name, vals in accum.items()
    }
```

- [ ] **Step 11.4: Run the test**

Run: `python -m pytest tests/test_section_usage.py -v`
Expected: 1 passed.

- [ ] **Step 11.5: Commit**

```bash
git add portal_frame/analysis/section_usage.py tests/test_section_usage.py
git commit -m "feat(analysis): add compute_section_usage helper"
```

---

## Task 12: Headless smoke test — full pipeline with stiffeners

**Files:**
- Test: `tests/test_pipeline_stiffeners.py` (new)

Goal: One end-to-end test exercising config -> topology -> solver -> capacity check -> SpaceGass writer with stiffeners. Catches integration regressions in one run.

- [ ] **Step 12.1: Write the test**

Create `tests/test_pipeline_stiffeners.py`:

```python
"""End-to-end smoke: config -> analysis -> SpaceGass with stiffeners."""

import math

from portal_frame.io.config import FrameConfig, build_from_config
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def test_pipeline_with_stiffeners():
    apex_x = 5.0
    rafter_len = math.sqrt(apex_x**2 + (apex_x * math.tan(math.radians(5)))**2)
    cfg = {
        "geometry": {
            "span": 10.0, "eave_height": 4.0, "roof_pitch": 5.0,
            "bay_spacing": 6.0,
            "column_stiffeners": {
                "base_section": "63020",
                "segments": [
                    {"length_m": 1.5, "section_name": "63020S2"},
                    {"length_m": 2.5, "section_name": "63020"},
                ],
            },
            "rafter_stiffeners": {
                "base_section": "63020",
                "segments": [
                    {"length_m": 2.0, "section_name": "63020S2"},
                    {"length_m": rafter_len - 2.0, "section_name": "63020"},
                ],
            },
            "mirror_columns": True,
            "mirror_rafters": True,
        },
        "sections": {"column": "63020", "rafter": "63020"},
        "supports": {"left_base": "pinned", "right_base": "pinned"},
        "loads": {
            "dead_load_roof": 0.15, "dead_load_wall": 0.10,
            "live_load_roof": 0.25, "wind_cases": [],
        },
    }
    out = build_from_config(cfg)
    # Sanity: SECTIONS block contains both 63020 and 63020S2 entries
    assert '"63020"' in out
    assert '"63020S2"' in out
    # MEMBERS block must have more than the original 4 members
    members_block = out.split("MEMBERS")[1].split("\n\n")[0]
    member_lines = [
        ln for ln in members_block.splitlines() if ln and "," in ln
    ]
    assert len(member_lines) > 4
```

- [ ] **Step 12.2: Run the test**

Run: `python -m pytest tests/test_pipeline_stiffeners.py -v`
Expected: 1 passed. Any failure here is an integration bug; trace using the per-task tests above.

- [ ] **Step 12.3: Commit**

```bash
git add tests/test_pipeline_stiffeners.py
git commit -m "test: end-to-end pipeline smoke for stiffeners"
```

---

## Task 13: GUI — extract Gravity Load tab

**Files:**
- Create: `portal_frame/gui/tabs/gravity_load_tab.py`
- Modify: `portal_frame/gui/tabs/frame_tab.py`
- Modify: `portal_frame/gui/app.py` (register new tab)

Goal: Move the existing Load (DL/LL/SDL) inputs out of the Frame tab into a new "Gravity Load" tab. No behaviour change; pure refactor.

This task is **mechanical**: identify the Load section in `frame_tab.py`, move the relevant `build_*` calls and helpers into `gravity_load_tab.py::build_gravity_load_tab(app, parent)`, and register the new tab in `app.py::_build_ui()`.

- [ ] **Step 13.1: Identify the Load section in `frame_tab.py`**

Run:
```bash
grep -n "dead_load\|live_load\|Load" portal_frame/gui/tabs/frame_tab.py | head -40
```

Identify the contiguous block that builds the Load inputs (typically a labelled frame containing `LabeledEntry` widgets for `dead_load_roof`, `dead_load_wall`, `live_load_roof`, `bay_spacing`, building depth, `include_self_weight`).

- [ ] **Step 13.2: Create the new tab file**

Create `portal_frame/gui/tabs/gravity_load_tab.py`:

```python
"""Gravity Load tab — DL / LL / SDL / bay spacing / building depth."""

import tkinter as tk
from tkinter import ttk

from portal_frame.gui.widgets import LabeledEntry
from portal_frame.gui.theme import COLORS, FONT


def build_gravity_load_tab(app, parent):
    """Populate the Gravity Load tab. Mirrors the prior Frame-tab Load section.

    Reads / writes via the same StringVars hung off `app` (e.g. app.dl_roof_var)
    so persistence and the analysis pipeline see no change.
    """
    frm = ttk.Frame(parent)
    frm.pack(fill="both", expand=True, padx=10, pady=10)

    # Move the existing widgets here. Replicate the labelled-frame structure
    # used in frame_tab.py, attaching widgets to the same StringVars on `app`.
    # Example (replace with the exact widgets from frame_tab.py):
    LabeledEntry(frm, "Dead load roof (kPa)", app.dl_roof_var).pack(fill="x")
    LabeledEntry(frm, "Dead load wall (kPa)", app.dl_wall_var).pack(fill="x")
    LabeledEntry(frm, "Live load roof (kPa)", app.ll_roof_var).pack(fill="x")
    LabeledEntry(frm, "Bay spacing (m)", app.bay_spacing_var).pack(fill="x")
    LabeledEntry(frm, "Building depth (m)", app.bldg_depth_var).pack(fill="x")
    ttk.Checkbutton(
        frm, text="Include self-weight",
        variable=app.self_weight_var,
    ).pack(anchor="w", pady=(6, 0))
```

(Adapt the variable names and widgets to match exactly what `frame_tab.py` currently uses — this code block is illustrative.)

- [ ] **Step 13.3: Remove the corresponding section from `frame_tab.py`**

Delete the same widget block from `frame_tab.py`. Leave the StringVars / variables on `app` intact (they live in `app.py`'s `__init__`, not in the tab builder).

- [ ] **Step 13.4: Register the new tab in `app.py`**

In `portal_frame/gui/app.py`, find `_build_ui()` (the method that adds tabs to the `ttk.Notebook`). Add the new tab after the Frame tab:

```python
        from portal_frame.gui.tabs.gravity_load_tab import build_gravity_load_tab
        gravity_frame = ttk.Frame(self.notebook)
        self.notebook.add(gravity_frame, text="Gravity Load")
        build_gravity_load_tab(self, gravity_frame)
```

Order: `Frame | Gravity Load | Wind | Earthquake | Crane | Combos`. (Deflection Limits comes in Task 14.)

- [ ] **Step 13.5: Smoke test the GUI**

Run:
```bash
python -m portal_frame.run_gui &
sleep 5
tasklist | grep python
```

Then *immediately* check stderr by re-launching foreground:
```bash
python -m portal_frame.run_gui 2>&1 | grep -i traceback | head -5
```
(Press Ctrl+C after a few seconds.) Expected: no Traceback. Click through the tabs to confirm Gravity Load shows the expected fields.

- [ ] **Step 13.6: Commit**

```bash
git add portal_frame/gui/tabs/gravity_load_tab.py portal_frame/gui/tabs/frame_tab.py portal_frame/gui/app.py
git commit -m "refactor(gui): extract Gravity Load tab from Frame tab"
```

---

## Task 14: GUI — extract Deflection Limits tab

**Files:**
- Create: `portal_frame/gui/tabs/deflection_limits_tab.py`
- Modify: `portal_frame/gui/tabs/frame_tab.py`
- Modify: `portal_frame/gui/app.py`

Same mechanical pattern as Task 13.

- [ ] **Step 14.1: Identify the SLS limits block in `frame_tab.py`**

Run:
```bash
grep -n "sls_apex\|sls_drift\|deflection\|drift" portal_frame/gui/tabs/frame_tab.py | head -20
```

- [ ] **Step 14.2: Create the new tab file**

Create `portal_frame/gui/tabs/deflection_limits_tab.py`:

```python
"""Deflection Limits tab — apex deflection + eave drift limits (wind + EQ)."""

import tkinter as tk
from tkinter import ttk

from portal_frame.gui.widgets import LabeledEntry


def build_deflection_limits_tab(app, parent):
    """Populate the Deflection Limits tab using app's existing StringVars."""
    frm = ttk.Frame(parent)
    frm.pack(fill="both", expand=True, padx=10, pady=10)

    apex_box = ttk.LabelFrame(frm, text="Apex deflection (vertical)")
    apex_box.pack(fill="x", pady=(0, 10))
    LabeledEntry(apex_box, "Wind: L /", app.sls_apex_wind_var).pack(fill="x")
    LabeledEntry(apex_box, "Earthquake: L /", app.sls_apex_eq_var).pack(fill="x")

    drift_box = ttk.LabelFrame(frm, text="Eave drift (horizontal)")
    drift_box.pack(fill="x")
    LabeledEntry(drift_box, "Wind: h /", app.sls_drift_wind_var).pack(fill="x")
    LabeledEntry(drift_box, "Earthquake: h /", app.sls_drift_eq_var).pack(fill="x")
```

(Use the actual variable names from `app.py`.)

- [ ] **Step 14.3: Remove the SLS limits block from `frame_tab.py`**

Delete the same widget block from `frame_tab.py`.

- [ ] **Step 14.4: Register the tab in `app.py`**

Add after the Crane tab and before Combos:

```python
        from portal_frame.gui.tabs.deflection_limits_tab import build_deflection_limits_tab
        defl_frame = ttk.Frame(self.notebook)
        self.notebook.add(defl_frame, text="Deflection Limits")
        build_deflection_limits_tab(self, defl_frame)
```

- [ ] **Step 14.5: Smoke test**

Run as in Task 13. Verify no Tracebacks and the tab shows all four ratio inputs.

- [ ] **Step 14.6: Commit**

```bash
git add portal_frame/gui/tabs/deflection_limits_tab.py portal_frame/gui/tabs/frame_tab.py portal_frame/gui/app.py
git commit -m "refactor(gui): extract Deflection Limits tab from Frame tab"
```

---

## Task 15: GUI — Stiffener editor widget (visual bar + table)

**Files:**
- Create: `portal_frame/gui/stiffener_editor.py`
- Test:   `tests/test_stiffener_editor_logic.py` (logic only, no Tk)

This is the largest GUI piece. Split it into three sub-tasks:

### Task 15a: Layout-manipulation logic (pure, testable)

**Goal:** Pure functions that operate on a `list[StiffenerSegment]` for boundary editing, splitting, deletion. No Tk involved — pure data ops.

- [ ] **Step 15a.1: Write the failing test**

Create `tests/test_stiffener_editor_logic.py`:

```python
"""Pure-logic tests for stiffener editor segment manipulation."""

import pytest

from portal_frame.models.stiffeners import StiffenerSegment
from portal_frame.gui.stiffener_editor_logic import (
    move_boundary, split_largest, delete_segment,
    snap_value, family_filter,
)


def test_snap_value_default_0p1():
    assert snap_value(2.13, snap_m=0.1) == pytest.approx(2.1)
    assert snap_value(2.17, snap_m=0.1) == pytest.approx(2.2)


def test_snap_value_free_when_zero():
    assert snap_value(2.13, snap_m=0.0) == pytest.approx(2.13)


def test_move_boundary_grows_left_shrinks_right():
    segs = [
        StiffenerSegment(2.0, "63020S2"),
        StiffenerSegment(3.0, "63020"),
    ]
    new = move_boundary(segs, boundary_index=0, new_position_m=2.5,
                        total_length_m=5.0)
    assert new[0].length_m == pytest.approx(2.5)
    assert new[1].length_m == pytest.approx(2.5)


def test_move_boundary_clamps_to_total_length():
    segs = [
        StiffenerSegment(2.0, "63020S2"),
        StiffenerSegment(3.0, "63020"),
    ]
    new = move_boundary(segs, 0, 99.0, total_length_m=5.0)
    # Max position is total_length - min segment width (use a tiny epsilon)
    assert new[0].length_m < 5.0
    assert new[1].length_m > 0.0


def test_split_largest_inserts_new_segment():
    segs = [StiffenerSegment(5.0, "63020")]
    new = split_largest(segs, base_section="63020")
    assert len(new) == 2
    assert sum(s.length_m for s in new) == pytest.approx(5.0)


def test_delete_segment_merges_into_neighbour():
    segs = [
        StiffenerSegment(2.0, "63020S2"),
        StiffenerSegment(3.0, "63020S1"),
        StiffenerSegment(5.0, "63020"),
    ]
    new = delete_segment(segs, index=1)
    assert len(new) == 2
    # The 3.0 m goes to the right neighbour (or left if index was last)
    assert sum(s.length_m for s in new) == pytest.approx(10.0)


def test_family_filter_keeps_same_family():
    sections = ["63020", "63020S1", "63020S2", "50020", "270115"]
    filtered = family_filter(sections, base="63020")
    assert "63020" in filtered
    assert "63020S1" in filtered
    assert "63020S2" in filtered
    assert "50020" not in filtered
```

- [ ] **Step 15a.2: Run the test and confirm it fails**

Run: `python -m pytest tests/test_stiffener_editor_logic.py -v`
Expected: ImportError.

- [ ] **Step 15a.3: Implement the logic module**

Create `portal_frame/gui/stiffener_editor_logic.py`:

```python
"""Pure logic for stiffener editor — segment manipulation, snapping, filtering.

No tkinter imports here. All UI side-effects belong in stiffener_editor.py.
"""

from portal_frame.models.stiffeners import StiffenerSegment

MIN_SEG_M = 0.1  # Minimum segment length to avoid zero-length sub-members


def snap_value(value_m: float, snap_m: float) -> float:
    if snap_m <= 0.0:
        return value_m
    return round(value_m / snap_m) * snap_m


def move_boundary(segments: list[StiffenerSegment], boundary_index: int,
                  new_position_m: float, total_length_m: float
                  ) -> list[StiffenerSegment]:
    """Move the boundary between segments[boundary_index] and [+1] to the
    given absolute position from the start of the member.

    Returns a new list — does not mutate the original.
    """
    cumulative = [0.0]
    for s in segments:
        cumulative.append(cumulative[-1] + s.length_m)

    lo = cumulative[boundary_index] + MIN_SEG_M
    hi = cumulative[boundary_index + 2] - MIN_SEG_M
    pos = max(lo, min(hi, new_position_m))

    new = list(segments)
    new[boundary_index] = StiffenerSegment(
        pos - cumulative[boundary_index], segments[boundary_index].section_name,
    )
    new[boundary_index + 1] = StiffenerSegment(
        cumulative[boundary_index + 2] - pos,
        segments[boundary_index + 1].section_name,
    )
    return new


def split_largest(segments: list[StiffenerSegment],
                  base_section: str) -> list[StiffenerSegment]:
    """Split the longest segment in half, naming both halves like the original."""
    if not segments:
        return [StiffenerSegment(MIN_SEG_M, base_section)]
    idx = max(range(len(segments)), key=lambda i: segments[i].length_m)
    target = segments[idx]
    half = target.length_m / 2.0
    new = list(segments)
    new[idx] = StiffenerSegment(half, target.section_name)
    new.insert(idx + 1, StiffenerSegment(half, target.section_name))
    return new


def delete_segment(segments: list[StiffenerSegment],
                   index: int) -> list[StiffenerSegment]:
    """Remove segments[index]; merge its length into the right neighbour
    (or left if index is the last)."""
    if len(segments) <= 1:
        return segments
    new = list(segments)
    removed = new.pop(index)
    target_idx = index if index < len(new) else index - 1
    target = new[target_idx]
    new[target_idx] = StiffenerSegment(
        target.length_m + removed.length_m, target.section_name,
    )
    return new


def family_filter(section_names: list[str], base: str) -> list[str]:
    """Keep only names that share the base's stem.

    Stem = leading digits of `base`. Names that start with that stem (e.g.
    "63020", "63020S1", "63020S2") match; "50020" does not.
    """
    stem = ""
    for ch in base:
        if ch.isdigit():
            stem += ch
        else:
            break
    if not stem:
        return list(section_names)
    return [n for n in section_names if n.startswith(stem)]
```

- [ ] **Step 15a.4: Run the test**

Run: `python -m pytest tests/test_stiffener_editor_logic.py -v`
Expected: 7 passed.

- [ ] **Step 15a.5: Commit**

```bash
git add portal_frame/gui/stiffener_editor_logic.py tests/test_stiffener_editor_logic.py
git commit -m "feat(gui): pure-logic helpers for stiffener editor"
```

### Task 15b: Stiffener editor widget (Tk view)

- [ ] **Step 15b.1: Implement the editor widget**

Create `portal_frame/gui/stiffener_editor.py`:

```python
"""Stiffener editor widget — visual segment bar + synchronised table.

Public API:
    StiffenerEditor(parent, *, member_label, available_sections, total_length_m,
                    initial_layout, on_change)

Properties:
    .layout -> StiffenerLayout (current state)
    .set_layout(layout)
    .set_total_length(L)
    .set_available_sections(names)
"""

import tkinter as tk
from tkinter import ttk

from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.gui.stiffener_editor_logic import (
    move_boundary, split_largest, delete_segment,
    snap_value, family_filter, MIN_SEG_M,
)

BAR_HEIGHT = 28
BAR_PAD = 4
HANDLE_W = 6
DEFAULT_SNAP = 0.1
SECTION_COLORS = {
    "base": "#7eb6ff",
    "S1":   "#5a8fd1",
    "S2":   "#2f5b9b",
    "fallback": "#888888",
}


class StiffenerEditor(ttk.Frame):
    def __init__(self, parent, *, member_label: str,
                 available_sections: list[str], total_length_m: float,
                 initial_layout: StiffenerLayout | None,
                 on_change=None):
        super().__init__(parent)
        self.member_label = member_label
        self.available_sections = list(available_sections)
        self.total_length_m = total_length_m
        self.on_change = on_change or (lambda layout: None)
        self._show_all = tk.BooleanVar(value=False)

        if initial_layout is None:
            base = (available_sections[0] if available_sections else "63020")
            initial_layout = StiffenerLayout(
                base_section=base,
                segments=[StiffenerSegment(total_length_m, base)],
            )
        self._layout = initial_layout

        self._build_ui()
        self._refresh()

    # ── public API ──
    @property
    def layout(self) -> StiffenerLayout:
        return self._layout

    def set_layout(self, layout: StiffenerLayout) -> None:
        self._layout = layout
        self._refresh()

    def set_total_length(self, L: float) -> None:
        self.total_length_m = L
        # Rescale segments proportionally to fit
        old_total = self._layout.total_length
        if old_total > 0:
            scale = L / old_total
            self._layout = StiffenerLayout(
                base_section=self._layout.base_section,
                segments=[
                    StiffenerSegment(s.length_m * scale, s.section_name)
                    for s in self._layout.segments
                ],
            )
        self._refresh()

    def set_available_sections(self, names: list[str]) -> None:
        self.available_sections = list(names)
        self._refresh()

    # ── UI build ──
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, text=self.member_label,
                  font=("Segoe UI", 9, "bold")).pack(side="left")

        ttk.Label(header, text="  Base section:").pack(side="left")
        self._base_var = tk.StringVar(value=self._layout.base_section)
        self._base_combo = ttk.Combobox(
            header, textvariable=self._base_var, width=14,
            values=self.available_sections, state="readonly",
        )
        self._base_combo.pack(side="left", padx=(2, 8))
        self._base_combo.bind("<<ComboboxSelected>>", self._on_base_change)

        self._mirror_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(header, text="Mirror left/right",
                        variable=self._mirror_var,
                        command=self._fire).pack(side="left")

        self._canvas = tk.Canvas(
            self, height=BAR_HEIGHT + 2 * BAR_PAD, bg="#222831",
            highlightthickness=0,
        )
        self._canvas.grid(row=1, column=0, sticky="ew", pady=(6, 4))
        self._canvas.bind("<Configure>", lambda e: self._refresh())
        self._canvas.bind("<B1-Motion>", self._on_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)
        self._dragging_handle = None

        # Table
        self._table_frame = ttk.Frame(self)
        self._table_frame.grid(row=2, column=0, sticky="ew", pady=(2, 4))

        # Buttons
        btns = ttk.Frame(self)
        btns.grid(row=3, column=0, sticky="ew")
        ttk.Button(btns, text="+ Add segment",
                   command=self._add_segment).pack(side="left")
        ttk.Button(btns, text="Reset to base section",
                   command=self._reset).pack(side="left", padx=(4, 0))
        ttk.Checkbutton(btns, text="Show all sections",
                        variable=self._show_all,
                        command=self._refresh).pack(side="right")

    # ── refresh & paint ──
    def _refresh(self):
        self._draw_bar()
        self._draw_table()
        self.on_change(self._layout)

    def _draw_bar(self):
        self._canvas.delete("all")
        w = max(1, self._canvas.winfo_width())
        h = self._canvas.winfo_reqheight()
        if self.total_length_m <= 0:
            return
        x = BAR_PAD
        for s in self._layout.segments:
            seg_w = (s.length_m / self.total_length_m) * (w - 2 * BAR_PAD)
            color = self._color_for(s.section_name)
            self._canvas.create_rectangle(
                x, BAR_PAD, x + seg_w, BAR_PAD + BAR_HEIGHT,
                fill=color, outline="#111", width=1, tags=("seg",),
            )
            self._canvas.create_text(
                x + seg_w / 2, BAR_PAD + BAR_HEIGHT / 2,
                text=s.section_name, fill="white",
                font=("Segoe UI", 8),
            )
            x += seg_w
        # Handles
        x = BAR_PAD
        for i, s in enumerate(self._layout.segments[:-1]):
            x += (s.length_m / self.total_length_m) * (w - 2 * BAR_PAD)
            self._canvas.create_rectangle(
                x - HANDLE_W / 2, 0, x + HANDLE_W / 2, h,
                fill="#ddd", outline="#000", tags=(f"handle:{i}",),
            )

    def _color_for(self, name: str) -> str:
        if name.endswith("S2"):
            return SECTION_COLORS["S2"]
        if name.endswith("S1"):
            return SECTION_COLORS["S1"]
        if name == self._layout.base_section:
            return SECTION_COLORS["base"]
        return SECTION_COLORS["fallback"]

    def _draw_table(self):
        for w in self._table_frame.winfo_children():
            w.destroy()
        for col, hdr in enumerate(("From (m)", "To (m)", "Section", "")):
            ttk.Label(self._table_frame, text=hdr,
                      font=("Segoe UI", 8, "bold")).grid(
                row=0, column=col, sticky="w", padx=2)
        cumulative = 0.0
        names = (self.available_sections if self._show_all.get()
                 else family_filter(self.available_sections,
                                    self._layout.base_section))
        for i, s in enumerate(self._layout.segments):
            row = i + 1
            from_v = tk.StringVar(value=f"{cumulative:.2f}")
            to_v = tk.StringVar(value=f"{cumulative + s.length_m:.2f}")
            ttk.Entry(self._table_frame, textvariable=from_v, width=8).grid(
                row=row, column=0, padx=2)
            entry_to = ttk.Entry(self._table_frame, textvariable=to_v, width=8)
            entry_to.grid(row=row, column=1, padx=2)
            entry_to.bind("<Return>",
                          lambda e, idx=i, v=to_v: self._on_to_edit(idx, v))
            sec_var = tk.StringVar(value=s.section_name)
            cb = ttk.Combobox(self._table_frame, textvariable=sec_var,
                              values=names, width=14, state="readonly")
            cb.grid(row=row, column=2, padx=2)
            cb.bind("<<ComboboxSelected>>",
                    lambda e, idx=i, v=sec_var: self._on_section_edit(idx, v))
            ttk.Button(self._table_frame, text="×", width=2,
                       command=lambda idx=i: self._on_delete(idx)).grid(
                row=row, column=3, padx=2)
            cumulative += s.length_m

    # ── event handlers ──
    def _on_base_change(self, _e):
        new_base = self._base_var.get()
        old_base = self._layout.base_section
        # Auto-remap: any segment using old_base -> new_base; "<old>S1"->"<new>S1" etc.
        def remap(name):
            if name == old_base:
                return new_base
            if name == old_base + "S1":
                return new_base + "S1"
            if name == old_base + "S2":
                return new_base + "S2"
            return name
        self._layout = StiffenerLayout(
            base_section=new_base,
            segments=[StiffenerSegment(s.length_m, remap(s.section_name))
                      for s in self._layout.segments],
        )
        self._refresh()

    def _on_drag(self, e):
        item = self._canvas.find_closest(e.x, e.y)
        if not item:
            return
        tags = self._canvas.gettags(item[0])
        for t in tags:
            if t.startswith("handle:"):
                self._dragging_handle = int(t.split(":", 1)[1])
                self._move_handle_to(e.x)
                return

    def _on_release(self, _e):
        self._dragging_handle = None

    def _move_handle_to(self, px):
        if self._dragging_handle is None:
            return
        w = max(1, self._canvas.winfo_width())
        frac = (px - BAR_PAD) / (w - 2 * BAR_PAD)
        new_pos_m = max(0.0, min(self.total_length_m, frac * self.total_length_m))
        new_pos_m = snap_value(new_pos_m, DEFAULT_SNAP)
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=move_boundary(
                self._layout.segments, self._dragging_handle,
                new_pos_m, self.total_length_m,
            ),
        )
        self._refresh()

    def _on_to_edit(self, idx, var):
        try:
            new_to = float(var.get())
        except ValueError:
            return self._refresh()
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=move_boundary(
                self._layout.segments, idx, new_to, self.total_length_m,
            ),
        )
        self._refresh()

    def _on_section_edit(self, idx, var):
        new_name = var.get()
        new_segs = list(self._layout.segments)
        new_segs[idx] = StiffenerSegment(new_segs[idx].length_m, new_name)
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section, segments=new_segs,
        )
        self._refresh()

    def _on_delete(self, idx):
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=delete_segment(self._layout.segments, idx),
        )
        self._refresh()

    def _add_segment(self):
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=split_largest(self._layout.segments,
                                   self._layout.base_section),
        )
        self._refresh()

    def _reset(self):
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=[StiffenerSegment(self.total_length_m,
                                       self._layout.base_section)],
        )
        self._refresh()

    def _fire(self):
        self.on_change(self._layout)
```

- [ ] **Step 15b.2: GUI smoke test**

Wire the editor temporarily into a small standalone harness or directly into the Frame tab (next task). For now, verify it imports without error:

```bash
python -c "from portal_frame.gui.stiffener_editor import StiffenerEditor; print('ok')"
```

Expected: `ok`.

- [ ] **Step 15b.3: Commit**

```bash
git add portal_frame/gui/stiffener_editor.py
git commit -m "feat(gui): StiffenerEditor widget — visual bar + table"
```

---

## Task 16: GUI — Wire stiffener editor into Frame tab + persistence

**Files:**
- Modify: `portal_frame/gui/tabs/frame_tab.py`
- Modify: `portal_frame/gui/persistence.py`
- Modify: `portal_frame/gui/app.py`

- [ ] **Step 16.1: Add stiffener panel under Sections in `frame_tab.py`**

In `frame_tab.py`, after the existing Sections row (column / rafter section dropdowns), add:

```python
    from portal_frame.gui.stiffener_editor import StiffenerEditor

    stif_box = ttk.LabelFrame(parent, text="Stiffeners (optional)")
    stif_box.pack(fill="x", padx=10, pady=(8, 0))

    # Build editors lazily once geometry & section names are known
    app._column_stiffener_editor = StiffenerEditor(
        stif_box, member_label="Column",
        available_sections=app._all_section_names(),
        total_length_m=float(app.eave_height_var.get() or 4.0),
        initial_layout=None,
        on_change=lambda layout: app._on_stiffener_change("column", layout),
    )
    app._column_stiffener_editor.pack(fill="x", pady=(4, 8))

    app._rafter_stiffener_editor = StiffenerEditor(
        stif_box, member_label="Rafter",
        available_sections=app._all_section_names(),
        total_length_m=app._compute_rafter_length(),
        initial_layout=None,
        on_change=lambda layout: app._on_stiffener_change("rafter", layout),
    )
    app._rafter_stiffener_editor.pack(fill="x")
```

- [ ] **Step 16.2: Add helpers + change handler in `app.py`**

In `portal_frame/gui/app.py`, add methods to `PortalFrameApp`:

```python
    def _all_section_names(self) -> list[str]:
        """Return sorted list of all section names from the loaded library."""
        from portal_frame.io.section_library import load_all_sections
        return sorted(load_all_sections().keys())

    def _compute_rafter_length(self) -> float:
        import math
        try:
            span = float(self.span_var.get())
            apex_x = span / 2.0  # symmetric default; refine with actual apex_x
            pitch = float(self.pitch_var.get())
        except (ValueError, AttributeError):
            return 6.0
        return math.hypot(apex_x, apex_x * math.tan(math.radians(pitch)))

    def _on_stiffener_change(self, which: str, layout):
        # Remember layouts so persistence + analysis pick them up.
        if which == "column":
            self._column_stiffener_layout = layout
        else:
            self._rafter_stiffener_layout = layout
```

In `__init__`, initialise the two layout caches:

```python
        self._column_stiffener_layout = None
        self._rafter_stiffener_layout = None
```

- [ ] **Step 16.3: Plumb layouts into `_collect_config` / `_apply_config` in `persistence.py`**

In `portal_frame/gui/persistence.py`, find `_collect_config(app)` (gathers config dict for save). Add to the geometry block:

```python
    from portal_frame.io.config import _layout_to_dict
    geom_cfg["column_stiffeners"] = _layout_to_dict(app._column_stiffener_layout)
    geom_cfg["rafter_stiffeners"] = _layout_to_dict(app._rafter_stiffener_layout)
    geom_cfg["mirror_columns"] = True   # TODO: pull from editor's mirror checkbox
    geom_cfg["mirror_rafters"] = True
```

In `_apply_config(app, cfg)`, after the existing geometry restoration:

```python
    from portal_frame.io.config import _layout_from_dict
    g = cfg.get("geometry", {})
    app._column_stiffener_layout = _layout_from_dict(g.get("column_stiffeners"))
    app._rafter_stiffener_layout = _layout_from_dict(g.get("rafter_stiffeners"))
    if app._column_stiffener_layout is not None and hasattr(app, "_column_stiffener_editor"):
        app._column_stiffener_editor.set_layout(app._column_stiffener_layout)
    if app._rafter_stiffener_layout is not None and hasattr(app, "_rafter_stiffener_editor"):
        app._rafter_stiffener_editor.set_layout(app._rafter_stiffener_layout)
```

- [ ] **Step 16.4: Plumb layouts into geometry-build path**

Search for where `PortalFrameGeometry(...)` is constructed in `app.py` (commonly inside `_generate` or `analysis_runner._build_geometry`). After construction, set:

```python
    geometry.column_stiffeners = app._column_stiffener_layout
    geometry.rafter_stiffeners = app._rafter_stiffener_layout
    geometry.mirror_columns = True
    geometry.mirror_rafters = True
```

- [ ] **Step 16.5: GUI smoke test**

```bash
python -m portal_frame.run_gui
# Add a stiffener segment via the editor
# Click "Generate" → ensure SpaceGass output is produced
# Click "Analyse" → ensure analysis completes and ULS overlay reflects sub-members
```

Expected: no Tracebacks; ULS overlay shows distinct colours for stiffener segments.

- [ ] **Step 16.6: Commit**

```bash
git add portal_frame/gui/tabs/frame_tab.py portal_frame/gui/app.py portal_frame/gui/persistence.py
git commit -m "feat(gui): wire stiffener editor into Frame tab + persistence"
```

---

## Task 17: Canvas — colour sub-members by section

**Files:**
- Modify: `portal_frame/gui/canvas/frame_render.py`

Goal: `update_frame()` reads `topology.section_assignments` and colours each member line per section name (matching the editor's colour scheme).

- [ ] **Step 17.1: Locate the member-drawing loop**

```bash
grep -n "create_line\|member_{mid}\|tags=" portal_frame/gui/canvas/frame_render.py | head -20
```

- [ ] **Step 17.2: Add a helper and use it**

In `frame_render.py`, add near the top:

```python
SECTION_COLORS = {
    "base":     "#7eb6ff",
    "S1":       "#5a8fd1",
    "S2":       "#2f5b9b",
    "fallback": "#ababab",
}


def _color_for_section(name: str, base_name: str) -> str:
    if name.endswith("S2"):
        return SECTION_COLORS["S2"]
    if name.endswith("S1"):
        return SECTION_COLORS["S1"]
    if name == base_name:
        return SECTION_COLORS["base"]
    return SECTION_COLORS["fallback"]
```

In the member-drawing loop, replace the static line colour with:

```python
    sec_assignments = getattr(topology, "section_assignments", None) or {}
    base_col_name = sec_assignments.get(1, "")
    base_raf_name = sec_assignments.get(2, "")
    for mid, m in topology.members.items():
        sec_name = sec_assignments.get(m.section_id, "")
        # Treat columns (vertical members) using the column base, rafters using rafter base
        n1 = topology.nodes[m.node_start]
        n2 = topology.nodes[m.node_end]
        is_col = abs(n1.x - n2.x) < 1e-6
        base_name = base_col_name if is_col else base_raf_name
        color = _color_for_section(sec_name, base_name)
        # ... existing create_line call, set fill=color
```

- [ ] **Step 17.3: GUI smoke test**

```bash
python -m portal_frame.run_gui
# Add stiffener segments → confirm canvas member colours reflect segment sections.
```

Expected: stiffener segments visibly darker; base-section members lighter; legend/colour matches editor.

- [ ] **Step 17.4: Commit**

```bash
git add portal_frame/gui/canvas/frame_render.py
git commit -m "feat(canvas): colour member sub-segments by section"
```

---

## Task 18: GUI — Mass readout panel

**Files:**
- Modify: `portal_frame/gui/stiffener_editor.py`
- Modify: `portal_frame/gui/tabs/frame_tab.py`

Goal: A small read-only label below each editor that shows length × kg/m × total. Updates on every `on_change` event using `compute_section_usage`.

- [ ] **Step 18.1: Add a mass readout panel to `StiffenerEditor`**

In `stiffener_editor.py`, in `_build_ui` add:

```python
        self._mass_label = ttk.Label(self, text="", font=("Consolas", 8),
                                     foreground="#bbbbbb", justify="left")
        self._mass_label.grid(row=4, column=0, sticky="w", pady=(2, 0))
```

Add a callable hook so the host can supply a section lookup:

```python
    def set_mass_lookup(self, fetch_section_lookup) -> None:
        """Provide a `fetch_section_lookup() -> dict[str, CFS_Section]` callable."""
        self._fetch_lookup = fetch_section_lookup
        self._refresh()
```

(Default `_fetch_lookup = lambda: {}` in `__init__`.)

In `_refresh()`, append:

```python
        self._update_mass_readout()
```

Implement:

```python
    def _update_mass_readout(self):
        try:
            lookup = self._fetch_lookup() if hasattr(self, "_fetch_lookup") else {}
        except Exception:
            lookup = {}
        DENSITY = 7850.0
        total = 0.0
        lines = []
        for s in self._layout.segments:
            sec = lookup.get(s.section_name)
            kg_m = (DENSITY * sec.Ax * 1e-6) if sec else 0.0
            mass = s.length_m * kg_m
            total += mass
            lines.append(
                f"  {s.section_name:>12s}  "
                f"{s.length_m:5.2f} m  ×  {kg_m:5.2f} kg/m  =  {mass:6.2f} kg"
            )
        lines.append(f"{'Total':>50}  {total:6.2f} kg")
        self._mass_label.config(text="\n".join(lines))
```

- [ ] **Step 18.2: Wire the lookup from `frame_tab.py`**

After creating the editor:

```python
    def _section_lookup():
        from portal_frame.io.section_library import load_all_sections
        return load_all_sections()

    app._column_stiffener_editor.set_mass_lookup(_section_lookup)
    app._rafter_stiffener_editor.set_mass_lookup(_section_lookup)
```

- [ ] **Step 18.3: GUI smoke test**

```bash
python -m portal_frame.run_gui
# Verify mass readout updates as segments are added/dragged/edited.
```

Expected: readout reflects per-section kg, refreshes live, no Tracebacks.

- [ ] **Step 18.4: Commit**

```bash
git add portal_frame/gui/stiffener_editor.py portal_frame/gui/tabs/frame_tab.py
git commit -m "feat(gui): mass readout panel under stiffener editor"
```

---

## Task 19: Final verification

- [ ] **Step 19.1: Full pytest suite**

Run: `python -m pytest tests/ -v`
Expected: all tests pass (≥ 244 + ~15 new).

- [ ] **Step 19.2: GUI smoke test (end-to-end)**

Run: `python -m portal_frame.run_gui 2>&1 | tee /tmp/gui_out.txt`

Click through:
1. Frame tab — set span 12 m, eave 4.5 m, pitch 5°.
2. Add column stiffener: 1.5 m of 63020S2 + remainder 63020.
3. Add rafter stiffener: 2.0 m of 63020S2 (knee zone) + remainder 63020.
4. Visit Gravity Load tab — confirm DL/LL inputs present.
5. Visit Deflection Limits tab — confirm ratio inputs present.
6. Generate SpaceGass file; open the resulting .txt and verify SECTIONS lists 63020 + 63020S2.
7. Run Analyse — verify ULS overlay colours sub-members and member popout works on a sub-member.

Then close the GUI and:

```bash
grep -i "traceback\|exception" /tmp/gui_out.txt | head -5
```

Expected: empty (no Tracebacks).

- [ ] **Step 19.3: Verify back-compat with an existing config**

Open a saved `.json` config from before this branch (one without stiffener fields) and load it. Expected: loads without error; editor shows a single full-length base segment.

- [ ] **Step 19.4: Final commit + PR readiness**

```bash
git log main..HEAD --oneline
git status
```

Expected: clean tree; ~16 commits on the branch; ready to merge.

---

## Self-Review Checklist (run after writing the plan)

- ✅ Spec section "Data model" → Tasks 1, 3
- ✅ Spec section "Topology splitting" → Tasks 2, 4, 5
- ✅ Spec section "GUI tab reorganisation" → Tasks 13, 14
- ✅ Spec section "Stiffener editor" → Tasks 15a, 15b, 16
- ✅ Spec section "Canvas segment colouring" → Task 17
- ✅ Spec section "Mass readout" → Tasks 11, 18
- ✅ Spec section "PyNite solver" → Task 6
- ✅ Spec section "CFS capacity check" → Task 7
- ✅ Spec section "Partial base fixity" → Task 8
- ✅ Spec section "SpaceGass export" → Task 9
- ✅ Spec section "Persistence" → Task 10
- ✅ Spec section "Validation & UX safeguards" → Tasks 4 (length), 15a (family filter), 15b (auto-remap on base change)
- ✅ Spec rollout step "Branch & rollout" → branch already created; Task 19 finalises
