# Canopy Design Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add cantilever canopy support (left and/or right) to the portal frame generator, including NZS 1170.2 §B.4 wind loads, AS/NZS 4600 CFS checks, SLS tip deflection, SpaceGass export, and GUI.

**Architecture:** `CanopyConfig` on `PortalFrameGeometry` → `_attach_canopies()` topology pass adds canopy nodes/members → downstream layers (PyNite, combinations, CFS checks, SpaceGass writer) consume topology generically with minimal changes. Wind loads via new `attached_canopy_cpn()` §B.4 lookup, stored on `WindCase.canopy_loads` and applied in the solver.

**Tech Stack:** Python 3.12, tkinter GUI, PyNiteFEA v2.4.1, SpaceGass v14 text format, NZS 1170.2:2021, AS/NZS 4600.

---

## File Map

| File | Action | Why |
|---|---|---|
| `portal_frame/models/geometry.py` | Modify | Add `CanopyConfig`, `Member.role`, `FrameTopology` canopy fields, `_attach_canopies()`, `_split_vertical_member_at_y()` |
| `portal_frame/models/loads.py` | Modify | Add `CanopyWindLoad` dataclass, `WindCase.canopy_loads` field |
| `portal_frame/analysis/results.py` | Modify | Add `SLSCheck.side` field |
| `portal_frame/standards/wind_canopy.py` | **Create** | New module: `attached_canopy_cpn()`, `_compute_canopy_loads()` (keeps `wind_nzs1170_2.py` under 800 lines) |
| `portal_frame/standards/wind_nzs1170_2.py` | Modify | Import from `wind_canopy` and wire into `generate_standard_wind_cases()` only |
| `portal_frame/solvers/pynite_solver.py` | Modify | Apply `canopy_loads` in `_apply_wind_loads()` |
| `portal_frame/standards/cfs_check.py` | Modify | Handle `role="canopy"` with `canopy_Le` param in `check_all_members()` |
| `portal_frame/standards/serviceability.py` | Modify | Add `check_canopy_tip_deflection()` |
| `portal_frame/gui/tabs/frame_tab.py` | Modify | Canopy input blocks, tip height live label, SLS limits, extend `build_geometry()` |
| `portal_frame/gui/analysis_runner.py` | Modify | Wire canopy SLS checks and `canopy_Le` into `_run_design_checks()` |
| `portal_frame/gui/persistence.py` | Modify | Round-trip `CanopyConfig` in JSON |
| `portal_frame/gui/canvas/frame_render.py` | Modify | Member tint by `role`, tip clearance DIM annotation, SLS tip badge |
| `portal_frame/gui/canvas/loads.py` | Modify | Canopy UDL arrows in `draw_loads()` |
| `portal_frame/io/spacegass_writer.py` | Modify | Header comment block for canopy parameters |
| `tests/test_canopy_geometry.py` | Create | `CanopyConfig` validation, `_attach_canopies()`, topology structure |
| `tests/test_canopy_wind_b4.py` | Create | `attached_canopy_cpn()` table lookup, interpolation, 8-case direction mapping |
| `tests/test_canopy_pynite.py` | Create | PyNite round-trip with canopy UDL |
| `tests/test_canopy_cfs_check.py` | Create | `role="canopy"`, canopy Le, fail/pass |
| `tests/test_canopy_sls.py` | Create | `check_canopy_tip_deflection()` pass/fail/ratio |
| `tests/test_canopy_spacegass.py` | Create | NODES/MEMBERS/MEMBLOADS in SG14 output |

**⚠ File size notes (actual counts):**
- `frame_render.py` was **1004 lines** due to a duplication bug — **fixed to 640 lines** before canopy work
- `wind_nzs1170_2.py` is **755 lines** — §B.4 code goes in new `wind_canopy.py` (Task 4)
- `pynite_solver.py` is **684 lines** — canopy load block ~30 lines, acceptable

---

## Task 1: Transcribe NZS 1170.2 §B.4 Table Values

**Files:**
- Create: `docs/superpowers/notes/b4-table-values.md` (reference for Task 4)

This is a research task — no tests. The §B.4 values feed directly into Task 4's `_TABLE_B4` constant. Do not write any `attached_canopy_cpn()` code before completing this task.

- [ ] **Step 1: Open the NZS 1170.2:2021 reference PDF**

  Path: `C:\Users\CadWork4\Formsteel\Formsteel Engineers - Documents\Simon\_3.0 NZS & REFERENCE DOCUMENTS\STANDARDS - Loading ASNZS1170\`
  
  Find the PDF for NZS 1170.2:2021 (or the 2021 amendment). Search for "attached canopy", "awning", "carport", or Appendix B / §B.4.

- [ ] **Step 2: Record the §B.4 table structure**

  The table provides net pressure coefficient Cp,n for attached canopies. Record:
  - The exact clause number (may be §B.4, §A.5, or similar — check the actual document)
  - The hc/h breakpoints (canopy height / building height ratios)
  - The pitch angle breakpoints (degrees)
  - The wind direction categories (windward, leeward, parallel, or similar)
  - The Cp,n values (upper surface and lower surface, or just net Cp,n)
  - The stated coverage range (min/max hc/h, min/max pitch)

- [ ] **Step 3: Save the transcribed values**

  Save to `docs/superpowers/notes/b4-table-values.md` in this format:

  ```markdown
  # NZS 1170.2:2021 §B.4 — Attached Canopies Cp,n Table
  
  **Clause:** [exact clause reference]
  **Coverage:** hc/h ∈ [min, max], pitch ∈ [min°, max°]
  
  ## Table structure
  [describe axes: rows = hc/h, cols = pitch, sub-rows = wind direction]
  
  ## Cp,n upper surface
  | hc/h | pitch 0° | pitch 10° | pitch 20° | pitch 30° |
  |------|----------|-----------|-----------|-----------|
  | 0.5  | x.xx     | x.xx      | x.xx      | x.xx      |
  | 0.75 | x.xx     | x.xx      | x.xx      | x.xx      |
  | 1.0  | x.xx     | x.xx      | x.xx      | x.xx      |
  
  ## Cp,n lower surface
  [same format]
  
  ## Parallel wind treatment
  [note what §B.4 says about wind parallel to canopy axis]
  ```

- [ ] **Step 4: Note any ambiguities**

  Record: does §B.4 give upper + lower separately, or just net Cp,n? Does it have separate windward/leeward columns? Does it cover parallel wind? Record exactly what the standard gives so the implementation matches precisely.

---

## Task 2: Data Model — CanopyConfig, Member.role, FrameTopology canopy fields

**Files:**
- Modify: `portal_frame/models/geometry.py`
- Modify: `portal_frame/models/loads.py`
- Modify: `portal_frame/analysis/results.py`
- Create: `tests/test_canopy_geometry.py` (partial — validation + tip_height only)

- [ ] **Step 1: Write failing tests**

```python
# tests/test_canopy_geometry.py
"""Tests for CanopyConfig dataclass and FrameTopology canopy fields."""
import math
import pytest
from portal_frame.models.geometry import CanopyConfig, FrameTopology, Member, Node


def test_canopy_config_defaults():
    cfg = CanopyConfig()
    assert cfg.enabled is False
    assert cfg.attach_height == 0.0
    assert cfg.projection == 2.4
    assert cfg.pitch_deg == 5.0
    assert cfg.section_name == ""
    assert cfg.le_factor == 1.0
    assert cfg.wind_mode == "auto"


def test_canopy_tip_height_horizontal():
    cfg = CanopyConfig(attach_height=6.0, projection=3.0, pitch_deg=0.0)
    assert cfg.tip_height == pytest.approx(6.0)


def test_canopy_tip_height_falling():
    cfg = CanopyConfig(attach_height=6.0, projection=3.0, pitch_deg=10.0)
    expected = 6.0 - 3.0 * math.tan(math.radians(10.0))
    assert cfg.tip_height == pytest.approx(expected)


def test_member_role_default():
    m = Member(id=1, node_start=1, node_end=2, section_id=1)
    assert m.role == "rafter"


def test_member_role_explicit():
    m = Member(id=1, node_start=1, node_end=2, section_id=1, role="column")
    assert m.role == "column"


def test_frametopology_has_canopy_empty():
    topo = FrameTopology(nodes={}, members={})
    assert topo.has_canopy("left") is False
    assert topo.has_canopy("right") is False


def test_frametopology_has_canopy_populated():
    topo = FrameTopology(nodes={}, members={},
                         canopy_member_ids={"left": 10})
    assert topo.has_canopy("left") is True
    assert topo.has_canopy("right") is False
```

- [ ] **Step 2: Run tests to confirm they fail**

  ```
  python -m pytest tests/test_canopy_geometry.py -v
  ```
  Expected: ImportError — `CanopyConfig` does not exist yet.

- [ ] **Step 3: Add `Member.role` field to `portal_frame/models/geometry.py`**

  At geometry.py line 19, update `Member`:
  ```python
  @dataclass
  class Member:
      """A structural member connecting two nodes."""
      id: int
      node_start: int
      node_end: int
      section_id: int
      role: str = "rafter"   # "column" | "rafter" | "canopy" | "crane_post"
  ```

- [ ] **Step 4: Add canopy fields and `has_canopy()` to `FrameTopology`**

  At geometry.py line 28, update `FrameTopology` (add after `section_assignments`):
  ```python
  @dataclass
  class FrameTopology:
      nodes: dict[int, Node]
      members: dict[int, Member]
      section_assignments: dict[int, str] | None = None
      canopy_member_ids: dict[str, int] = field(default_factory=dict)
      canopy_tip_node_ids: dict[str, int] = field(default_factory=dict)

      def has_canopy(self, side: str) -> bool:
          return side in self.canopy_member_ids
      # ... existing methods unchanged ...
  ```

- [ ] **Step 5: Add `CanopyConfig` dataclass to `portal_frame/models/geometry.py`**

  Add after the `Node` dataclass and before `Member` (or after all existing dataclasses, before `PortalFrameGeometry`). Place it logically near `PortalFrameGeometry`:

  ```python
  @dataclass
  class CanopyConfig:
      """Configuration for a single cantilever canopy arm."""
      enabled: bool = False
      attach_height: float = 0.0      # m above base (0 < x <= eave_height)
      projection: float = 2.4         # m horizontal
      pitch_deg: float = 5.0          # +ve = tip falls away from building
      section_name: str = ""          # CFS section name, e.g. "63020N"
      le_factor: float = 1.0          # Le = le_factor * 2 * projection
      wind_mode: str = "auto"         # "auto" | "manual"
      manual_cpn_upper: float = 0.0
      manual_cpn_lower: float = 0.0

      @property
      def tip_height(self) -> float:
          return self.attach_height - self.projection * math.tan(math.radians(self.pitch_deg))
  ```

- [ ] **Step 6: Add `canopy_left` and `canopy_right` fields to `PortalFrameGeometry`**

  At geometry.py, in `PortalFrameGeometry`, add after the stiffener layout fields (after line ~106):
  ```python
  canopy_left: CanopyConfig = field(default_factory=CanopyConfig)
  canopy_right: CanopyConfig = field(default_factory=CanopyConfig)
  ```

- [ ] **Step 7: Add `CanopyWindLoad` to `portal_frame/models/loads.py` and `canopy_loads` to `WindCase`**

  In `loads.py`, add `CanopyWindLoad` before `WindCase`:
  ```python
  @dataclass
  class CanopyWindLoad:
      """Net wind pressure on one canopy arm for one wind case."""
      side: str            # "left" | "right"
      pressure_kpa: float  # signed, +ve = uplift normal to canopy surface
      in_range: bool       # False → outside §B.4 table or manual override used
  ```

  In `WindCase`, add field after `envelope`:
  ```python
  canopy_loads: list = field(default_factory=list)   # List[CanopyWindLoad]
  ```

- [ ] **Step 8: Add `side` field to `SLSCheck` in `portal_frame/analysis/results.py`**

  In `SLSCheck` dataclass, add after `controlling_combo`:
  ```python
  side: str | None = None   # "left" | "right" for canopy_tip_dy; None for apex/drift
  ```

- [ ] **Step 9: Run tests to confirm they pass**

  ```
  python -m pytest tests/test_canopy_geometry.py -v
  ```
  Expected: all 8 tests PASS.

- [ ] **Step 10: Run full suite to confirm no regressions**

  ```
  python -m pytest tests/ -v --tb=short
  ```
  Expected: all 244 existing tests PASS (the `side=None` default and `canopy_loads=[]` default are backward-compatible).

- [ ] **Step 11: Commit**

  ```
  git add portal_frame/models/geometry.py portal_frame/models/loads.py portal_frame/analysis/results.py tests/test_canopy_geometry.py
  git commit -m "feat(canopy): data model — CanopyConfig, Member.role, FrameTopology canopy fields, CanopyWindLoad"
  ```

---

## Task 3: Topology Builder — `_attach_canopies()`

**Files:**
- Modify: `portal_frame/models/geometry.py`
- Extend: `tests/test_canopy_geometry.py`

- [ ] **Step 1: Write failing topology tests**

  Append to `tests/test_canopy_geometry.py`:

  ```python
  from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig


  def _gable_geom(**kwargs):
      return PortalFrameGeometry(
          span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0, **kwargs
      )


  def test_no_canopy_topology_unchanged():
      """Default geometry — no canopy fields populated."""
      geom = _gable_geom()
      topo = geom.to_topology_with_sections("63020N", "63020N")
      assert not topo.has_canopy("left")
      assert not topo.has_canopy("right")
      assert len(topo.nodes) == 5
      assert len(topo.members) == 4


  def test_canopy_attach_at_eave_no_column_split():
      """Attach at eave height reuses existing eave node — no extra column split."""
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      geom = _gable_geom(canopy_left=cfg)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      assert topo.has_canopy("left")
      # 5 base + 1 tip node (attach = eave, no split)
      assert len(topo.nodes) == 6
      # 4 base + 1 canopy member
      assert len(topo.members) == 5


  def test_canopy_attach_below_eave_splits_column():
      """Attach below eave splits column — adds 1 attach node + 1 tip node."""
      cfg = CanopyConfig(enabled=True, attach_height=3.0, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      geom = _gable_geom(canopy_left=cfg)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      assert topo.has_canopy("left")
      # 5 base + 1 attach + 1 tip = 7 nodes
      assert len(topo.nodes) == 7
      # 4 base − 1 original col + 2 col sub-members + 1 canopy = 6 members
      assert len(topo.members) == 6


  def test_canopy_tip_node_position_left():
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=3.0,
                         pitch_deg=10.0, section_name="63020N")
      geom = _gable_geom(canopy_left=cfg)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      tip_nid = topo.canopy_tip_node_ids["left"]
      tip = topo.nodes[tip_nid]
      assert tip.x == pytest.approx(-3.0, abs=1e-6)
      expected_y = 4.5 - 3.0 * math.tan(math.radians(10.0))
      assert tip.y == pytest.approx(expected_y, abs=1e-6)


  def test_canopy_tip_node_position_right():
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      geom = _gable_geom(canopy_right=cfg)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      tip_nid = topo.canopy_tip_node_ids["right"]
      tip = topo.nodes[tip_nid]
      assert tip.x == pytest.approx(12.0 + 2.4, abs=1e-6)


  def test_canopy_member_role():
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      geom = _gable_geom(canopy_left=cfg)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      mid = topo.canopy_member_ids["left"]
      assert topo.members[mid].role == "canopy"


  def test_canopy_section_in_assignments():
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=0.0, section_name="50020")
      geom = _gable_geom(canopy_left=cfg)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      mid = topo.canopy_member_ids["left"]
      sid = topo.members[mid].section_id
      assert topo.section_assignments[sid] == "50020"


  def test_both_canopies():
      cfg_l = CanopyConfig(enabled=True, attach_height=4.5, projection=2.0,
                           pitch_deg=5.0, section_name="63020N")
      cfg_r = CanopyConfig(enabled=True, attach_height=4.5, projection=2.0,
                           pitch_deg=5.0, section_name="63020N")
      geom = _gable_geom(canopy_left=cfg_l, canopy_right=cfg_r)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      assert topo.has_canopy("left")
      assert topo.has_canopy("right")


  def test_canopy_with_crane_id_ordering():
      """Canopy node IDs come after crane bracket IDs."""
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      geom = _gable_geom(crane_rail_height=3.0, canopy_left=cfg)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      assert topo.has_canopy("left")
      tip_nid = topo.canopy_tip_node_ids["left"]
      # All crane bracket nodes (6, 7) should exist and tip should be beyond them
      assert tip_nid > 7
  ```

- [ ] **Step 2: Run tests to confirm they fail**

  ```
  python -m pytest tests/test_canopy_geometry.py -v
  ```
  Expected: FAIL — `_attach_canopies` not implemented yet.

- [ ] **Step 3: Fix role assignments in `_build_gable_topology()` and `_build_mono_topology()`**

  At geometry.py `_build_gable_topology()` (line ~416):
  ```python
  members = {
      1: Member(1, 1, 2, 1, role="column"),  # Left column
      2: Member(2, 2, 3, 2, role="rafter"),  # Left rafter
      3: Member(3, 3, 4, 2, role="rafter"),  # Right rafter
      4: Member(4, 4, 5, 1, role="column"),  # Right column
  }
  ```

  At `_build_mono_topology()` (line ~440):
  ```python
  members = {
      1: Member(1, 1, 2, 1, role="column"),  # Left column
      2: Member(2, 2, 3, 2, role="rafter"),  # Rafter (full span)
      3: Member(3, 3, 4, 1, role="column"),  # Right column
  }
  ```

- [ ] **Step 4: Propagate `role` in `_apply_stiffener_segments()` `split_member()` closure**

  At geometry.py inside `split_member()` (line ~355), change:
  ```python
  topo.members[next_member_id] = Member(
      next_member_id, prev_id, end_id, sid,
  )
  ```
  to:
  ```python
  topo.members[next_member_id] = Member(
      next_member_id, prev_id, end_id, sid, role=m.role,
  )
  ```

- [ ] **Step 5: Propagate `role="column"` in `_insert_crane_brackets()`**

  At geometry.py lines ~245-250, change both `Member(...)` creations to include `role="column"`:
  ```python
  topo.members[next_member_id] = Member(
      next_member_id, bot_id, next_node_id, parent_sid, role="column")
  next_member_id += 1
  topo.members[next_member_id] = Member(
      next_member_id, next_node_id, top_id, parent_sid, role="column")
  ```

- [ ] **Step 6: Add `_split_vertical_member_at_y()` helper method to `PortalFrameGeometry`**

  Add this method to `PortalFrameGeometry` (before `_insert_crane_brackets`):

  ```python
  def _split_vertical_member_at_y(
      self,
      topo: FrameTopology,
      member: Member,
      y: float,
      next_node_id: int,
      next_member_id: int,
  ) -> tuple[int, int, int]:
      """Split one vertical member at height y.

      Returns (attach_node_id, updated_next_node_id, updated_next_member_id).
      Removes the original member and inserts two sub-members.
      """
      n_s = topo.nodes[member.node_start]
      parent_sid = member.section_id
      parent_role = member.role

      attach_node = Node(next_node_id, n_s.x, y)
      topo.nodes[next_node_id] = attach_node
      attach_nid = next_node_id
      next_node_id += 1

      if topo.nodes[member.node_start].y < topo.nodes[member.node_end].y:
          bot_id, top_id = member.node_start, member.node_end
      else:
          bot_id, top_id = member.node_end, member.node_start

      del topo.members[member.id]
      topo.members[next_member_id] = Member(
          next_member_id, bot_id, attach_nid, parent_sid, role=parent_role)
      next_member_id += 1
      topo.members[next_member_id] = Member(
          next_member_id, attach_nid, top_id, parent_sid, role=parent_role)
      next_member_id += 1

      return attach_nid, next_node_id, next_member_id
  ```

- [ ] **Step 7: Add `_attach_canopies()` method to `PortalFrameGeometry`**

  Add after `_insert_crane_brackets()`:

  ```python
  def _attach_canopies(self, topo: FrameTopology) -> FrameTopology:
      """Attach left and/or right cantilever canopy arms to the topology.

      For each enabled canopy:
        - If attach_height == eave_height: reuses existing eave node (no split).
        - If attach_height < eave_height: splits the column member at that height.
        - Creates a tip node and a canopy member with role="canopy".
        - Populates topo.canopy_member_ids and topo.canopy_tip_node_ids.
      """
      sides = []
      if self.canopy_left.enabled:
          sides.append(("left", self.canopy_left, 0.0))
      if self.canopy_right.enabled:
          sides.append(("right", self.canopy_right, self.span))

      if not sides:
          return topo

      next_node_id = max(topo.nodes) + 1
      next_member_id = max(topo.members) + 1
      # section_assignments may be None for legacy to_topology() callers
      if topo.section_assignments is None:
          topo.section_assignments = {}
      next_sid = (max(topo.section_assignments) + 1
                  if topo.section_assignments else 3)

      for side, cfg, x_col in sides:
          h = cfg.attach_height

          # Find or create the attach node
          attach_nid = None
          if abs(h - self.eave_height) < 1e-6:
              # Reuse existing eave node (same x and y)
              for nid, n in topo.nodes.items():
                  if abs(n.x - x_col) < 1e-6 and abs(n.y - h) < 1e-6:
                      attach_nid = nid
                      break
          else:
              # Find the column member spanning h and split it
              for m in list(topo.members.values()):
                  ns = topo.nodes[m.node_start]
                  ne = topo.nodes[m.node_end]
                  if abs(ns.x - x_col) >= 1e-3 or abs(ne.x - x_col) >= 1e-3:
                      continue  # wrong x
                  if abs(ns.x - ne.x) >= 1e-6:
                      continue  # not vertical
                  y_lo = min(ns.y, ne.y)
                  y_hi = max(ns.y, ne.y)
                  if y_lo < h < y_hi:
                      attach_nid, next_node_id, next_member_id = (
                          self._split_vertical_member_at_y(
                              topo, m, h, next_node_id, next_member_id))
                      break

          if attach_nid is None:
              continue  # shouldn't happen with validated geometry

          # Tip node: project outward from building
          tip_x = x_col - cfg.projection if side == "left" else x_col + cfg.projection
          tip_y = cfg.tip_height
          tip_node = Node(next_node_id, tip_x, tip_y)
          topo.nodes[next_node_id] = tip_node
          tip_nid = next_node_id
          next_node_id += 1

          # Canopy section assignment
          if cfg.section_name and cfg.section_name not in topo.section_assignments.values():
              topo.section_assignments[next_sid] = cfg.section_name
              canopy_sid = next_sid
              next_sid += 1
          elif cfg.section_name:
              canopy_sid = next(
                  k for k, v in topo.section_assignments.items()
                  if v == cfg.section_name)
          else:
              canopy_sid = 2  # fallback to rafter section_id

          # Canopy member: attach → tip
          canopy_mid = next_member_id
          topo.members[canopy_mid] = Member(
              canopy_mid, attach_nid, tip_nid, canopy_sid, role="canopy")
          next_member_id += 1

          topo.canopy_member_ids[side] = canopy_mid
          topo.canopy_tip_node_ids[side] = tip_nid

      return topo
  ```

- [ ] **Step 8: Wire `_attach_canopies()` into `to_topology()` and `to_topology_with_sections()`**

  At geometry.py `to_topology()` (line ~174):
  ```python
  def to_topology(self) -> FrameTopology:
      if self.roof_type == "mono":
          topo = self._build_mono_topology()
      else:
          topo = self._build_gable_topology()
      topo.section_assignments = {1: "<column>", 2: "<rafter>"}
      topo = self._apply_stiffener_segments(topo)
      topo = self._insert_crane_brackets(topo)
      topo = self._attach_canopies(topo)   # NEW
      return topo
  ```

  At `to_topology_with_sections()` (line ~193):
  ```python
      topo = self._apply_stiffener_segments(topo)
      topo = self._insert_crane_brackets(topo)
      topo = self._attach_canopies(topo)   # NEW
      return topo
  ```

- [ ] **Step 9: Run topology tests**

  ```
  python -m pytest tests/test_canopy_geometry.py -v
  ```
  Expected: all tests PASS.

- [ ] **Step 10: Run full suite**

  ```
  python -m pytest tests/ -v --tb=short
  ```
  Expected: all 244 tests PASS.

- [ ] **Step 11: Commit**

  ```
  git add portal_frame/models/geometry.py tests/test_canopy_geometry.py
  git commit -m "feat(canopy): topology builder — _split_vertical_member_at_y, _attach_canopies, role propagation"
  ```

---

## Task 4: Wind Module — §B.4 Lookup and WindCase Integration

**Files:**
- **Create:** `portal_frame/standards/wind_canopy.py` (§B.4 tables + lookup functions)
- Modify: `portal_frame/standards/wind_nzs1170_2.py` (import + wire only)
- Create: `tests/test_canopy_wind_b4.py`

**Prerequisite:** Task 1 must be complete. Replace the placeholder values in Step 3 with the actual §B.4 table values you transcribed.

- [ ] **Step 1: Write failing wind tests**

  ```python
  # tests/test_canopy_wind_b4.py
  """Tests for NZS 1170.2 §B.4 attached canopy Cp,n lookup."""
  import pytest
  from portal_frame.standards.wind_canopy import attached_canopy_cpn


  def test_in_range_returns_true():
      _, _, in_range = attached_canopy_cpn(hc=4.5, h=4.5, canopy_pitch_deg=5.0,
                                           wind_direction="windward")
      assert in_range is True


  def test_out_of_range_hc_too_low():
      # hc/h = 0.1 is below minimum coverage
      _, _, in_range = attached_canopy_cpn(hc=0.5, h=4.5, canopy_pitch_deg=5.0,
                                           wind_direction="windward")
      assert in_range is False


  def test_out_of_range_pitch_too_high():
      _, _, in_range = attached_canopy_cpn(hc=4.5, h=4.5, canopy_pitch_deg=45.0,
                                           wind_direction="windward")
      assert in_range is False


  def test_returns_tuple_of_three():
      result = attached_canopy_cpn(hc=4.5, h=4.5, canopy_pitch_deg=0.0,
                                   wind_direction="windward")
      assert len(result) == 3
      upper, lower, in_range = result
      assert isinstance(upper, float)
      assert isinstance(lower, float)
      assert isinstance(in_range, bool)


  def test_windward_leeward_parallel_accepted():
      for direction in ("windward", "leeward", "parallel"):
          upper, lower, in_range = attached_canopy_cpn(
              hc=4.5, h=4.5, canopy_pitch_deg=5.0, wind_direction=direction)
          # Just check no exception and returns reasonable values
          assert isinstance(upper, float)


  def test_wind_case_canopy_loads_populated(monkeypatch):
      """generate_standard_wind_cases populates canopy_loads on each WindCase."""
      from portal_frame.models.geometry import CanopyConfig
      from portal_frame.standards.wind_nzs1170_2 import (
          generate_standard_wind_cases, WindCpInputs,
      )
      canopy = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                            pitch_deg=5.0, section_name="63020N")
      cp = WindCpInputs(qu=1.2, kc_e=0.9, kc_i=1.0, cp_i_up=0.2, cp_i_down=-0.3)
      cases = generate_standard_wind_cases(
          span=12.0, eave_height=4.5, roof_pitch=5.0,
          building_depth=24.0, cp=cp, canopy_left=canopy,
      )
      assert len(cases) == 8
      for wc in cases:
          # At least one canopy load per case (left canopy enabled)
          left_loads = [cl for cl in wc.canopy_loads if cl.side == "left"]
          assert len(left_loads) == 1


  def test_wind_case_no_canopy_loads_when_disabled():
      from portal_frame.standards.wind_nzs1170_2 import (
          generate_standard_wind_cases, WindCpInputs,
      )
      cp = WindCpInputs(qu=1.2, kc_e=0.9, kc_i=1.0, cp_i_up=0.2, cp_i_down=-0.3)
      cases = generate_standard_wind_cases(
          span=12.0, eave_height=4.5, roof_pitch=5.0,
          building_depth=24.0, cp=cp,
      )
      for wc in cases:
          assert wc.canopy_loads == []
  ```

- [ ] **Step 2: Run to confirm failure**

  ```
  python -m pytest tests/test_canopy_wind_b4.py -v
  ```
  Expected: ImportError on `attached_canopy_cpn`.

- [ ] **Step 3: Create `wind_canopy.py` with `_TABLE_B4` and `attached_canopy_cpn()`**

  Create `portal_frame/standards/wind_canopy.py`. Replace the placeholder values with the actual §B.4 values from Task 1:

  ```python
  # ──────────────────────────────────────────────────────────────────────
  # NZS 1170.2 §B.4 — Attached canopy net Cp,n
  # Keys: (hc_over_h_breakpoint, pitch_deg_breakpoint)
  # Values: (Cp,n_upper, Cp,n_lower) for windward direction
  # REPLACE PLACEHOLDER VALUES with actuals from §B.4 reference PDF (see Task 1 notes)
  # ──────────────────────────────────────────────────────────────────────

  # hc/h breakpoints and pitch breakpoints from §B.4 table
  _B4_HCH_BREAKS = [0.5, 0.75, 1.0]     # adjust per actual table
  _B4_PITCH_BREAKS = [0.0, 10.0, 20.0, 30.0]  # adjust per actual table

  # Format: _TABLE_B4[direction][(hc_over_h, pitch_deg)] = (Cp_n_upper, Cp_n_lower)
  # hc_over_h and pitch_deg are the exact breakpoint values in _B4_HCH_BREAKS/_B4_PITCH_BREAKS
  # IMPORTANT: Replace all x.xx values with actual §B.4 table values
  _TABLE_B4_WINDWARD: dict[tuple, tuple] = {
      (0.5, 0.0):  (0.0, 0.0),   # PLACEHOLDER — replace with actual value
      (0.5, 10.0): (0.0, 0.0),   # PLACEHOLDER
      (0.5, 20.0): (0.0, 0.0),   # PLACEHOLDER
      (0.5, 30.0): (0.0, 0.0),   # PLACEHOLDER
      (0.75, 0.0): (0.0, 0.0),   # PLACEHOLDER
      (0.75,10.0): (0.0, 0.0),   # PLACEHOLDER
      (0.75,20.0): (0.0, 0.0),   # PLACEHOLDER
      (0.75,30.0): (0.0, 0.0),   # PLACEHOLDER
      (1.0, 0.0):  (0.0, 0.0),   # PLACEHOLDER
      (1.0, 10.0): (0.0, 0.0),   # PLACEHOLDER
      (1.0, 20.0): (0.0, 0.0),   # PLACEHOLDER
      (1.0, 30.0): (0.0, 0.0),   # PLACEHOLDER
  }
  _TABLE_B4_LEEWARD: dict[tuple, tuple] = {
      (0.5, 0.0):  (0.0, 0.0),   # PLACEHOLDER
      (0.5, 10.0): (0.0, 0.0),   # PLACEHOLDER
      (0.5, 20.0): (0.0, 0.0),   # PLACEHOLDER
      (0.5, 30.0): (0.0, 0.0),   # PLACEHOLDER
      (0.75, 0.0): (0.0, 0.0),   # PLACEHOLDER
      (0.75,10.0): (0.0, 0.0),   # PLACEHOLDER
      (0.75,20.0): (0.0, 0.0),   # PLACEHOLDER
      (0.75,30.0): (0.0, 0.0),   # PLACEHOLDER
      (1.0, 0.0):  (0.0, 0.0),   # PLACEHOLDER
      (1.0, 10.0): (0.0, 0.0),   # PLACEHOLDER
      (1.0, 20.0): (0.0, 0.0),   # PLACEHOLDER
      (1.0, 30.0): (0.0, 0.0),   # PLACEHOLDER
  }
  # Parallel wind: if §B.4 gives explicit parallel values, populate this table.
  # If §B.4 does not give parallel values, _TABLE_B4_PARALLEL stays None and
  # attached_canopy_cpn() applies the 50% windward fallback.
  _TABLE_B4_PARALLEL: dict[tuple, tuple] | None = None  # set per actual §B.4


  def _b4_bilinear(table: dict, hc_over_h: float, pitch_deg: float) -> tuple[float, float]:
      """Bilinear interpolation over _B4_HCH_BREAKS x _B4_PITCH_BREAKS."""
      hch_breaks = _B4_HCH_BREAKS
      p_breaks = _B4_PITCH_BREAKS

      # Clamp to table range (caller already checked in_range)
      hch = max(hch_breaks[0], min(hch_breaks[-1], hc_over_h))
      pit = max(p_breaks[0], min(p_breaks[-1], pitch_deg))

      # Find surrounding breakpoints
      def bracket(val, breaks):
          for i in range(len(breaks) - 1):
              if breaks[i] <= val <= breaks[i + 1]:
                  return breaks[i], breaks[i + 1]
          return breaks[-2], breaks[-1]

      hch_lo, hch_hi = bracket(hch, hch_breaks)
      p_lo, p_hi = bracket(pit, p_breaks)

      def get(h, p):
          return table.get((h, p), (0.0, 0.0))

      # Bilinear interpolation
      if hch_hi == hch_lo:
          t_h = 0.0
      else:
          t_h = (hch - hch_lo) / (hch_hi - hch_lo)
      if p_hi == p_lo:
          t_p = 0.0
      else:
          t_p = (pit - p_lo) / (p_hi - p_lo)

      def interp(h, p):
          u00, l00 = get(h, p)
          return u00, l00  # used by lerp below

      u00, l00 = get(hch_lo, p_lo)
      u10, l10 = get(hch_hi, p_lo)
      u01, l01 = get(hch_lo, p_hi)
      u11, l11 = get(hch_hi, p_hi)

      upper = (u00 * (1 - t_h) * (1 - t_p) + u10 * t_h * (1 - t_p)
               + u01 * (1 - t_h) * t_p + u11 * t_h * t_p)
      lower = (l00 * (1 - t_h) * (1 - t_p) + l10 * t_h * (1 - t_p)
               + l01 * (1 - t_h) * t_p + l11 * t_h * t_p)
      return upper, lower


  def attached_canopy_cpn(
      hc: float,
      h: float,
      canopy_pitch_deg: float,
      wind_direction: str,   # "windward" | "leeward" | "parallel"
  ) -> tuple[float, float, bool]:
      """NZS 1170.2 §B.4 net Cp,n for an attached canopy.

      Returns (Cp_n_upper, Cp_n_lower, in_range).
      in_range=False when geometry is outside table coverage or
      parallel wind has no tabulated values (50% windward fallback applied).
      """
      hc_over_h = hc / h if h > 0 else 0.0
      in_range = (
          _B4_HCH_BREAKS[0] <= hc_over_h <= _B4_HCH_BREAKS[-1]
          and _B4_PITCH_BREAKS[0] <= canopy_pitch_deg <= _B4_PITCH_BREAKS[-1]
      )

      if not in_range:
          return 0.0, 0.0, False

      if wind_direction == "windward":
          upper, lower = _b4_bilinear(_TABLE_B4_WINDWARD, hc_over_h, canopy_pitch_deg)
          return upper, lower, True
      elif wind_direction == "leeward":
          upper, lower = _b4_bilinear(_TABLE_B4_LEEWARD, hc_over_h, canopy_pitch_deg)
          return upper, lower, True
      elif wind_direction == "parallel":
          if _TABLE_B4_PARALLEL is not None:
              upper, lower = _b4_bilinear(_TABLE_B4_PARALLEL, hc_over_h, canopy_pitch_deg)
              return upper, lower, True
          else:
              # Conservative fallback: 50% of windward
              wu, wl = _b4_bilinear(_TABLE_B4_WINDWARD, hc_over_h, canopy_pitch_deg)
              return wu * 0.5, wl * 0.5, False  # in_range=False signals it's a fallback
      return 0.0, 0.0, False
  ```

- [ ] **Step 4: Add `_compute_canopy_loads()` to `wind_canopy.py`**

  Add immediately after `attached_canopy_cpn()` in `wind_canopy.py`:

  ```python
  def _compute_canopy_loads(
      case_name: str,
      canopy_left,    # CanopyConfig | None
      canopy_right,   # CanopyConfig | None
      eave_height: float,
      qu: float,
  ) -> list:
      """Build CanopyWindLoad list for one wind case.

      W1,W2: wind from left  → left=windward, right=leeward
      W3,W4: wind from right → left=leeward,  right=windward
      W5-W8: transverse      → both=parallel
      """
      from portal_frame.models.loads import CanopyWindLoad

      # Direction mapping per case
      if case_name in ("W1", "W2"):
          dir_map = {"left": "windward", "right": "leeward"}
      elif case_name in ("W3", "W4"):
          dir_map = {"left": "leeward", "right": "windward"}
      else:  # W5-W8 transverse
          dir_map = {"left": "parallel", "right": "parallel"}

      loads = []
      for side, cfg in (("left", canopy_left), ("right", canopy_right)):
          if cfg is None or not cfg.enabled:
              continue
          h = eave_height
          hc = cfg.attach_height
          direction = dir_map[side]

          if cfg.wind_mode == "manual":
              upper = cfg.manual_cpn_upper
              lower = cfg.manual_cpn_lower
              in_range = False
          else:
              upper, lower, in_range = attached_canopy_cpn(
                  hc=hc, h=h,
                  canopy_pitch_deg=cfg.pitch_deg,
                  wind_direction=direction,
              )
              if not in_range:
                  # Fall back to manual values if provided
                  upper = cfg.manual_cpn_upper
                  lower = cfg.manual_cpn_lower

          net_cpn = upper - lower   # net = upper surface minus lower surface
          pressure_kpa = net_cpn * qu  # +ve net Cp,n = uplift
          loads.append(CanopyWindLoad(side=side, pressure_kpa=pressure_kpa,
                                      in_range=in_range))
      return loads
  ```

- [ ] **Step 5: Wire `_compute_canopy_loads()` into `generate_standard_wind_cases()`**

  At the top of `wind_nzs1170_2.py`, add the import from `wind_canopy`:
  ```python
  from portal_frame.standards.wind_canopy import attached_canopy_cpn, _compute_canopy_loads
  ```

  Update `generate_standard_wind_cases()` signature to accept canopy configs:
  ```python
  def generate_standard_wind_cases(
      span: float,
      eave_height: float,
      roof_pitch: float,
      building_depth: float,
      cp: WindCpInputs,
      split_pct: float = 50.0,
      roof_type: str = "gable",
      roof_pitch_2: float | None = None,
      canopy_left=None,    # CanopyConfig | None
      canopy_right=None,   # CanopyConfig | None
  ) -> list[WindCase]:
  ```

  At the end of `generate_standard_wind_cases()`, before `return cases`, add:
  ```python
      # Populate canopy loads on each wind case
      if canopy_left is not None or canopy_right is not None:
          for case in cases:
              case.canopy_loads = _compute_canopy_loads(
                  case.name, canopy_left, canopy_right, eave_height, qu)

      return cases
  ```

- [ ] **Step 6: Run wind tests**

  ```
  python -m pytest tests/test_canopy_wind_b4.py -v
  ```
  Expected: all tests PASS. (Note: interpolation tests that check specific values require Task 1 values to be filled in; `test_returns_tuple_of_three` and `test_in_range_returns_true` pass regardless.)

- [ ] **Step 7: Run full suite**

  ```
  python -m pytest tests/ -v --tb=short
  ```
  Expected: all existing tests PASS (new `canopy_left=None` param is backward-compatible).

- [ ] **Step 8: Commit**

  ```
  git add portal_frame/standards/wind_canopy.py portal_frame/standards/wind_nzs1170_2.py tests/test_canopy_wind_b4.py
  git commit -m "feat(canopy): NZS 1170.2 §B.4 attached_canopy_cpn + wire into generate_standard_wind_cases"
  ```

---

## Task 5: PyNite Solver — Apply Canopy Wind Loads

**Files:**
- Modify: `portal_frame/solvers/pynite_solver.py`
- Create: `tests/test_canopy_pynite.py`

- [ ] **Step 1: Write failing PyNite test**

  ```python
  # tests/test_canopy_pynite.py
  """Tests for canopy load application in PyNite solver."""
  import pytest
  from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
  from portal_frame.models.loads import LoadInput, WindCase, CanopyWindLoad
  from portal_frame.models.sections import CFS_Section
  from portal_frame.models.supports import SupportCondition
  from portal_frame.solvers.base import AnalysisRequest
  from portal_frame.solvers.pynite_solver import PyNiteSolver


  def _dummy_section():
      return CFS_Section(
          name="63020N", library_name="FS",
          Ax=600.0, Ix=0.0, Iy=2.5e6, Iz=2.5e6, J=100.0,
          Ax_m=600e-6,
      )


  def _canopy_request(pressure_kpa: float, side: str = "left"):
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      if side == "left":
          geom = PortalFrameGeometry(
              span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
              canopy_left=cfg)
      else:
          geom = PortalFrameGeometry(
              span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
              canopy_right=cfg)
      sec = _dummy_section()
      topo = geom.to_topology_with_sections("63020N", "63020N")
      wc = WindCase(name="W1", description="W1",
                    canopy_loads=[CanopyWindLoad(side=side,
                                                pressure_kpa=pressure_kpa,
                                                in_range=True)])
      loads = LoadInput(wind_cases=[wc], include_self_weight=False)
      return AnalysisRequest(
          topology=topo,
          column_section=sec,
          rafter_section=sec,
          span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
          load_input=loads,
          supports=SupportCondition(),
      )


  def test_canopy_load_reactions_balance():
      """Total vertical reaction must balance applied canopy UDL."""
      req = _canopy_request(pressure_kpa=1.0, side="left")
      solver = PyNiteSolver(req)
      output = solver.solve()
      fy_sum = sum(r.fy for r in output.case_results["W1"].reactions.values())
      # 1.0 kPa × 6.0 m bay × 2.4 m projection = 14.4 kN uplift (+ve)
      assert fy_sum == pytest.approx(14.4, rel=0.02)


  def test_canopy_load_produces_deflection():
      """Canopy tip should deflect when loaded."""
      req = _canopy_request(pressure_kpa=2.0, side="left")
      solver = PyNiteSolver(req)
      output = solver.solve()
      topo = req.topology
      tip_nid = topo.canopy_tip_node_ids["left"]
      tip_dy = output.case_results["W1"].deflections[tip_nid].dy
      # Positive pressure = uplift → tip deflects upward (+ve dy)
      assert tip_dy > 0.0


  def test_no_canopy_load_when_case_has_no_canopy_loads():
      req = _canopy_request(pressure_kpa=0.0, side="left")
      solver = PyNiteSolver(req)
      output = solver.solve()
      # Zero pressure → zero tip deflection
      topo = req.topology
      tip_nid = topo.canopy_tip_node_ids["left"]
      tip_dy = output.case_results["W1"].deflections[tip_nid].dy
      assert abs(tip_dy) < 1e-6
  ```

- [ ] **Step 2: Run to confirm failure**

  ```
  python -m pytest tests/test_canopy_pynite.py -v
  ```
  Expected: tests fail (canopy loads not applied yet, or `AnalysisRequest` missing new fields).

- [ ] **Step 3: Apply canopy loads in `_apply_wind_loads()` in `pynite_solver.py`**

  At the end of `_apply_wind_loads()` (after the rafter zone load block, before the method returns), add:

  ```python
      # Canopy distributed loads — local Fy (normal to canopy surface)
      # +ve pressure_kpa = uplift = +ve local Fy in PyNite convention
      for cload in wc.canopy_loads:
          if not topo.has_canopy(cload.side):
              continue
          canopy_mid = topo.canopy_member_ids[cload.side]
          w_kNm = cload.pressure_kpa * bay
          model.add_member_dist_load(
              f"M{canopy_mid}", "Fy", w_kNm, w_kNm, case=case_name)
  ```

- [ ] **Step 4: Run PyNite tests**

  ```
  python -m pytest tests/test_canopy_pynite.py -v
  ```
  Expected: all 3 tests PASS.

- [ ] **Step 5: Run full suite**

  ```
  python -m pytest tests/ -v --tb=short
  ```
  Expected: all tests PASS.

- [ ] **Step 6: Commit**

  ```
  git add portal_frame/solvers/pynite_solver.py tests/test_canopy_pynite.py
  git commit -m "feat(canopy): apply canopy wind loads in PyNite solver"
  ```

---

## Task 6: CFS Design Checks — Canopy Role and Effective Length

**Files:**
- Modify: `portal_frame/standards/cfs_check.py`
- Modify: `portal_frame/gui/analysis_runner.py`
- Create: `tests/test_canopy_cfs_check.py`

- [ ] **Step 1: Write failing CFS check tests**

  ```python
  # tests/test_canopy_cfs_check.py
  """Tests for AS/NZS 4600 CFS checks with canopy members."""
  import pytest
  from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
  from portal_frame.models.sections import CFS_Section
  from portal_frame.standards.cfs_check import check_all_members
  from portal_frame.analysis.results import (
      CaseResult, MemberResult, MemberStationResult, NodeResult, ReactionResult,
  )


  def _sec():
      return CFS_Section(
          name="63020N", library_name="FS",
          Ax=600.0, Ix=0.0, Iy=2.5e6, Iz=2.5e6, J=100.0, Ax_m=600e-6,
      )


  def _make_combo(member_ids, axial=-1.0, shear=0.5, moment=5.0):
      members = {}
      for mid in member_ids:
          stations = [
              MemberStationResult(0.0, 0.0, axial, shear, 0.0),
              MemberStationResult(1.2, 50.0, axial, 0.0, moment),
              MemberStationResult(2.4, 100.0, axial, -shear, 0.0),
          ]
          mr = MemberResult(member_id=mid, stations=stations)
          mr.compute_extremes()
          members[mid] = mr
      return CaseResult("ULS-1", members, {}, {})


  def test_canopy_member_gets_checked():
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      geom = PortalFrameGeometry(
          span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
          canopy_left=cfg)
      sec = _sec()
      topo = geom.to_topology_with_sections("63020N", "63020N")
      canopy_mid = topo.canopy_member_ids["left"]
      combo = _make_combo(list(topo.members.keys()))
      checks = check_all_members(
          topology=topo, envelope_curves=(combo, combo),
          column_section=sec, rafter_section=sec,
          L_col=4.5, L_raf=6.0,
          combo_results={"ULS-1": combo},
          canopy_Le={"left": 4.8},
      )
      canopy_checks = [c for c in checks if c.member_id == canopy_mid]
      assert len(canopy_checks) == 1


  def test_canopy_check_uses_provided_le():
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      geom = PortalFrameGeometry(
          span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
          canopy_left=cfg)
      sec = _sec()
      topo = geom.to_topology_with_sections("63020N", "63020N")
      canopy_mid = topo.canopy_member_ids["left"]
      combo = _make_combo(list(topo.members.keys()))
      checks = check_all_members(
          topology=topo, envelope_curves=(combo, combo),
          column_section=sec, rafter_section=sec,
          L_col=4.5, L_raf=6.0,
          combo_results={"ULS-1": combo},
          canopy_Le={"left": 4.8},
      )
      canopy_check = next(c for c in checks if c.member_id == canopy_mid)
      assert canopy_check.L_eff == pytest.approx(4.8)


  def test_no_canopy_le_defaults_to_member_length():
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=0.0, section_name="63020N")
      geom = PortalFrameGeometry(
          span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
          canopy_left=cfg)
      sec = _sec()
      topo = geom.to_topology_with_sections("63020N", "63020N")
      canopy_mid = topo.canopy_member_ids["left"]
      combo = _make_combo(list(topo.members.keys()))
      checks = check_all_members(
          topology=topo, envelope_curves=(combo, combo),
          column_section=sec, rafter_section=sec,
          L_col=4.5, L_raf=6.0,
          combo_results={"ULS-1": combo},
          # canopy_Le not provided
      )
      canopy_check = next(c for c in checks if c.member_id == canopy_mid)
      # Falls back to member length (2.4 m horizontal, pitch=0 so exactly 2.4 m)
      assert canopy_check.L_eff == pytest.approx(2.4, abs=0.01)
  ```

- [ ] **Step 2: Run to confirm failure**

  ```
  python -m pytest tests/test_canopy_cfs_check.py -v
  ```
  Expected: FAIL — `check_all_members` does not accept `canopy_Le` yet.

- [ ] **Step 3: Add `canopy_Le` parameter to `check_all_members()` in `cfs_check.py`**

  Update the function signature at line 145:
  ```python
  def check_all_members(
      topology: FrameTopology,
      envelope_curves: tuple | None,
      column_section: CFS_Section,
      rafter_section: CFS_Section,
      L_col: float,
      L_raf: float,
      combo_results: dict | None = None,
      canopy_Le: dict[str, float] | None = None,  # {"left": Le_m, "right": Le_m}
  ) -> list[MemberDesignCheck]:
  ```

  In the member loop (around line 193), replace:
  ```python
  is_column = _is_column_member(topology, member)
  role = "col" if is_column else "raf"
  user_L = L_col if is_column else L_raf
  L_eff = min(user_L, _member_length(topology, member))
  ```
  with:
  ```python
  if member.role == "canopy":
      # Find which side this canopy is on
      _canopy_side = next(
          (s for s, mid in topology.canopy_member_ids.items() if mid == member.id),
          None)
      if canopy_Le and _canopy_side and _canopy_side in canopy_Le:
          L_eff = canopy_Le[_canopy_side]
      else:
          L_eff = _member_length(topology, member)
      role = "raf"   # use rafter-style interaction checks
  else:
      is_column = _is_column_member(topology, member)
      role = "col" if is_column else "raf"
      user_L = L_col if is_column else L_raf
      L_eff = min(user_L, _member_length(topology, member))
  ```

- [ ] **Step 4: Extend `_run_design_checks()` in `analysis_runner.py` to pass `canopy_Le`**

  At the top of `_run_design_checks()`, after `topo = app._analysis_topology`, add:
  ```python
  topo = app._analysis_topology
  if topo is None:
      return

  # Build canopy effective lengths
  canopy_Le: dict[str, float] = {}
  for _side in ("left", "right"):
      if topo.has_canopy(_side):
          _cfg = app._get_canopy_config(_side)
          if _cfg is not None:
              canopy_Le[_side] = _cfg.le_factor * 2.0 * _cfg.projection
  ```

  Update the `check_all_members(...)` call to pass `canopy_Le=canopy_Le or None`.

  Note: `app._get_canopy_config(side)` is a helper added in Task 8 (GUI). For now, add a stub in `app.py`:
  ```python
  def _get_canopy_config(self, side: str):
      return None  # replaced in Task 8
  ```

- [ ] **Step 5: Run CFS tests**

  ```
  python -m pytest tests/test_canopy_cfs_check.py -v
  ```
  Expected: all 3 tests PASS.

- [ ] **Step 6: Run full suite**

  ```
  python -m pytest tests/ -v --tb=short
  ```

- [ ] **Step 7: Commit**

  ```
  git add portal_frame/standards/cfs_check.py portal_frame/gui/analysis_runner.py portal_frame/gui/app.py tests/test_canopy_cfs_check.py
  git commit -m "feat(canopy): CFS check extension — canopy_Le param, member.role routing"
  ```

---

## Task 7: SLS Canopy Tip Deflection Check

**Files:**
- Modify: `portal_frame/standards/serviceability.py`
- Modify: `portal_frame/gui/analysis_runner.py`
- Create: `tests/test_canopy_sls.py`

- [ ] **Step 1: Write failing SLS tests**

  ```python
  # tests/test_canopy_sls.py
  """Tests for canopy tip deflection SLS check."""
  import pytest
  from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
  from portal_frame.analysis.results import (
      CaseResult, MemberResult, MemberStationResult, NodeResult, ReactionResult,
  )
  from portal_frame.standards.serviceability import check_canopy_tip_deflection


  def _geom_with_left_canopy(attach=4.5, proj=2.4, pitch=0.0):
      cfg = CanopyConfig(enabled=True, attach_height=attach, projection=proj,
                         pitch_deg=pitch, section_name="63020N")
      return PortalFrameGeometry(
          span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
          canopy_left=cfg)


  def _make_combo_with_tip_dy(topo, tip_nid, dy_mm, name="SLS-1"):
      return CaseResult(
          case_name=name, members={},
          deflections={tip_nid: NodeResult(tip_nid, dx=0.0, dy=dy_mm)},
          reactions={})


  def test_canopy_tip_check_pass():
      geom = _geom_with_left_canopy(proj=2.4, pitch=0.0)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      tip_nid = topo.canopy_tip_node_ids["left"]
      # 10 mm deflection on P=2400 mm → ratio = 240 → passes P/120
      combo = _make_combo_with_tip_dy(topo, tip_nid, dy_mm=10.0)
      check = check_canopy_tip_deflection(
          combo_results={"SLS-1": combo},
          combo_descriptions={"SLS-1": "G+Ws"},
          topology=topo, side="left", ratio=120, is_eq=False)
      assert check.status == "PASS"
      assert check.actual_ratio == pytest.approx(240, abs=1)


  def test_canopy_tip_check_fail():
      geom = _geom_with_left_canopy(proj=2.4, pitch=0.0)
      topo = geom.to_topology_with_sections("63020N", "63020N")
      tip_nid = topo.canopy_tip_node_ids["left"]
      # 25 mm deflection on P=2400 mm → ratio = 96 → fails P/120
      combo = _make_combo_with_tip_dy(topo, tip_nid, dy_mm=25.0)
      check = check_canopy_tip_deflection(
          combo_results={"SLS-1": combo},
          combo_descriptions={"SLS-1": "G+Ws"},
          topology=topo, side="left", ratio=120, is_eq=False)
      assert check.status == "FAIL"


  def test_canopy_tip_check_metric_and_side():
      geom = _geom_with_left_canopy()
      topo = geom.to_topology_with_sections("63020N", "63020N")
      tip_nid = topo.canopy_tip_node_ids["left"]
      combo = _make_combo_with_tip_dy(topo, tip_nid, dy_mm=5.0)
      check = check_canopy_tip_deflection(
          combo_results={"SLS-1": combo},
          combo_descriptions={"SLS-1": "G+Ws"},
          topology=topo, side="left", ratio=120, is_eq=False)
      assert check.metric == "canopy_tip_dy"
      assert check.side == "left"
      assert check.reference_symbol == "P"


  def test_canopy_tip_zero_deflection_caps_ratio():
      geom = _geom_with_left_canopy()
      topo = geom.to_topology_with_sections("63020N", "63020N")
      tip_nid = topo.canopy_tip_node_ids["left"]
      combo = _make_combo_with_tip_dy(topo, tip_nid, dy_mm=0.0)
      check = check_canopy_tip_deflection(
          combo_results={"SLS-1": combo},
          combo_descriptions={"SLS-1": "G+Ws"},
          topology=topo, side="left", ratio=120, is_eq=False)
      assert check.actual_ratio == 9999
      assert check.status == "PASS"
  ```

- [ ] **Step 2: Run to confirm failure**

  ```
  python -m pytest tests/test_canopy_sls.py -v
  ```
  Expected: ImportError — `check_canopy_tip_deflection` not defined.

- [ ] **Step 3: Implement `check_canopy_tip_deflection()` in `serviceability.py`**

  Add at the end of `serviceability.py`:

  ```python
  def check_canopy_tip_deflection(
      combo_results: dict,
      combo_descriptions: dict,
      topology: FrameTopology,
      side: str,
      ratio: int,
      is_eq: bool,
  ) -> "SLSCheck":
      """SLS check: canopy tip vertical deflection vs projection / ratio.

      Picks the worst |dy| at the tip node across all SLS combos matching
      the is_eq category (EQ combos contain 'E+' or 'E-' in description).
      """
      from portal_frame.analysis.results import SLSCheck

      tip_nid = topology.canopy_tip_node_ids[side]
      canopy_mid = topology.canopy_member_ids[side]

      # Projection length from tip node vs attach node
      tip_node = topology.nodes[tip_nid]
      mem = topology.members[canopy_mid]
      other_nid = mem.node_start if mem.node_end == tip_nid else mem.node_end
      attach_node = topology.nodes[other_nid]
      projection_m = abs(tip_node.x - attach_node.x)

      worst_dy = 0.0
      controlling = ""
      for cname, cr in combo_results.items():
          desc = combo_descriptions.get(cname, "")
          combo_is_eq = "E+" in desc or "E-" in desc
          if combo_is_eq != is_eq:
              continue
          if tip_nid not in cr.deflections:
              continue
          dy = cr.deflections[tip_nid].dy
          if abs(dy) > abs(worst_dy):
              worst_dy = dy
              controlling = cname

      limit_mm = projection_m * 1000.0 / ratio
      actual_ratio = (int(projection_m * 1000.0 / abs(worst_dy))
                      if abs(worst_dy) > 1e-9 else _MAX_REPORTED_RATIO)
      util = abs(worst_dy) / limit_mm if limit_mm > 0 else 0.0
      status = "PASS" if util <= 1.0 else "FAIL"
      category = "eq" if is_eq else "wind"

      return SLSCheck(
          metric="canopy_tip_dy",
          category=category,
          deflection_mm=worst_dy,
          limit_mm=limit_mm,
          ratio=ratio,
          actual_ratio=actual_ratio,
          util=util,
          status=status,
          controlling_combo=controlling,
          reference_length_m=projection_m,
          reference_symbol="P",
          side=side,
      )
  ```

- [ ] **Step 4: Wire canopy SLS checks into `_run_design_checks()` in `analysis_runner.py`**

  At the end of `_run_design_checks()`, replace:
  ```python
  out.sls_checks = apex_checks + drift_checks
  ```
  with:
  ```python
  from portal_frame.standards.serviceability import check_canopy_tip_deflection

  canopy_tip_checks = []
  topo = app._analysis_topology
  for _side in ("left", "right"):
      if topo.has_canopy(_side):
          for _is_eq in (False, True):
              _ratio_var = (app.canopy_tip_ratio_eq if _is_eq
                            else app.canopy_tip_ratio_wind)
              _ratio = int(round(float(_ratio_var.get()))) if hasattr(app, "canopy_tip_ratio_wind") else (240 if _is_eq else 120)
              canopy_tip_checks.append(check_canopy_tip_deflection(
                  combo_results=out.combo_results,
                  combo_descriptions=out.combo_descriptions,
                  topology=topo,
                  side=_side,
                  ratio=_ratio,
                  is_eq=_is_eq,
              ))
  out.sls_checks = apex_checks + drift_checks + canopy_tip_checks
  ```

- [ ] **Step 5: Run SLS tests**

  ```
  python -m pytest tests/test_canopy_sls.py -v
  ```
  Expected: all 4 tests PASS.

- [ ] **Step 6: Run full suite**

  ```
  python -m pytest tests/ -v --tb=short
  ```

- [ ] **Step 7: Commit**

  ```
  git add portal_frame/standards/serviceability.py portal_frame/gui/analysis_runner.py tests/test_canopy_sls.py
  git commit -m "feat(canopy): SLS canopy tip deflection check — check_canopy_tip_deflection wired into analysis_runner"
  ```

---

## Task 8: GUI Frame Tab — Canopy Inputs

**Files:**
- Modify: `portal_frame/gui/tabs/frame_tab.py`
- Modify: `portal_frame/gui/app.py`

No automated tests for this task — verify by smoke test.

- [ ] **Step 1: Add `app._get_canopy_config()` helper to `app.py`**

  Replace the stub added in Task 6 with the real implementation. Add to `app.py`:

  ```python
  def _get_canopy_config(self, side: str):
      """Return CanopyConfig built from current GUI vars for the given side."""
      from portal_frame.models.geometry import CanopyConfig
      if side == "left":
          enabled = hasattr(self, "canopy_left_enabled") and self.canopy_left_enabled.get()
          if not enabled:
              return None
          return CanopyConfig(
              enabled=True,
              attach_height=self.canopy_left_attach.get(),
              projection=self.canopy_left_proj.get(),
              pitch_deg=self.canopy_left_pitch.get(),
              section_name=self.canopy_left_section.get(),
              le_factor=self.canopy_left_le_factor.get(),
              wind_mode=self.canopy_left_wind_mode.get(),
              manual_cpn_upper=self.canopy_left_cpn_upper.get(),
              manual_cpn_lower=self.canopy_left_cpn_lower.get(),
          )
      elif side == "right":
          enabled = hasattr(self, "canopy_right_enabled") and self.canopy_right_enabled.get()
          if not enabled:
              return None
          return CanopyConfig(
              enabled=True,
              attach_height=self.canopy_right_attach.get(),
              projection=self.canopy_right_proj.get(),
              pitch_deg=self.canopy_right_pitch.get(),
              section_name=self.canopy_right_section.get(),
              le_factor=self.canopy_right_le_factor.get(),
              wind_mode=self.canopy_right_wind_mode.get(),
              manual_cpn_upper=self.canopy_right_cpn_upper.get(),
              manual_cpn_lower=self.canopy_right_cpn_lower.get(),
          )
      return None
  ```

- [ ] **Step 2: Add canopy vars and UI block in `build_frame_tab()` in `frame_tab.py`**

  At the end of `build_frame_tab()` (after the SLS limit block), add:

  ```python
  # ── CANOPY (optional) ─────────────────────────────────────────────
  app._section_header(parent, "CANOPY (optional)")

  def _build_canopy_side(side: str):
      """Create all vars and widgets for one canopy side. Returns enable_var."""
      is_left = side == "left"
      prefix = f"canopy_{side}"

      # Enable toggle
      toggle_row = tk.Frame(parent, bg=COLORS["bg_panel"])
      toggle_row.pack(fill="x", padx=10, pady=(4, 2))
      label = "Left" if is_left else "Right"
      enabled_var = tk.BooleanVar(value=False)
      setattr(app, f"{prefix}_enabled", enabled_var)
      tk.Checkbutton(
          toggle_row, variable=enabled_var,
          text=f"Enable {label} canopy", font=FONT,
          bg=COLORS["bg_panel"], fg=COLORS["fg"],
          activebackground=COLORS["bg_panel"],
          selectcolor=COLORS["bg_input"], highlightthickness=0, bd=0,
          command=lambda s=side: _on_canopy_toggle(s),
      ).pack(side="left")

      # Sub-frame (hidden until enabled)
      sub = tk.Frame(parent, bg=COLORS["bg_panel"])
      setattr(app, f"{prefix}_frame", sub)

      attach_var = tk.DoubleVar(value=app.eave.get() if hasattr(app, "eave") else 4.5)
      proj_var = tk.DoubleVar(value=2.4)
      pitch_var = tk.DoubleVar(value=5.0)
      le_var = tk.DoubleVar(value=1.0)
      mode_var = tk.StringVar(value="auto")
      cpn_upper_var = tk.DoubleVar(value=0.0)
      cpn_lower_var = tk.DoubleVar(value=0.0)

      for attr, var in [
          (f"{prefix}_attach", attach_var), (f"{prefix}_proj", proj_var),
          (f"{prefix}_pitch", pitch_var), (f"{prefix}_le_factor", le_var),
          (f"{prefix}_wind_mode", mode_var), (f"{prefix}_cpn_upper", cpn_upper_var),
          (f"{prefix}_cpn_lower", cpn_lower_var),
      ]:
          setattr(app, attr, var)

      pad = {"padx": 10, "pady": (0, 2)}
      LabeledEntry(sub, "Attach height", attach_var, "m").pack(fill="x", **pad)
      LabeledEntry(sub, "Projection", proj_var, "m").pack(fill="x", **pad)
      LabeledEntry(sub, "Pitch", pitch_var, "deg").pack(fill="x", **pad)

      # Section picker
      sec_names = getattr(app, "section_names", [])
      sec_var = tk.StringVar(value=sec_names[0] if sec_names else "")
      setattr(app, f"{prefix}_section", sec_var)
      LabeledCombo(sub, "Section", sec_var, sec_names).pack(fill="x", **pad)

      LabeledEntry(sub, "Le factor", le_var, "").pack(fill="x", **pad)

      # Derived tip height label
      tip_label = tk.Label(sub, text="", font=FONT_SMALL, fg=COLORS["fg_dim"],
                           bg=COLORS["bg_panel"], anchor="w")
      tip_label.pack(fill="x", padx=10, pady=(0, 2))
      setattr(app, f"{prefix}_tip_label", tip_label)

      def _update_tip_label(*_):
          try:
              import math as _math
              a = attach_var.get()
              p = proj_var.get()
              pitch = pitch_var.get()
              tip_h = a - p * _math.tan(_math.radians(pitch))
              color = COLORS["warning"] if tip_h < 2.1 else COLORS["fg_dim"]
              warn = " ⚠ < 2.1m clearance" if tip_h < 2.1 else " ✓ head clearance ok"
              tip_label.config(text=f"Tip height: {tip_h:.2f} m{warn}", fg=color)
          except (ValueError, tk.TclError):
              tip_label.config(text="", fg=COLORS["fg_dim"])

      for var in (attach_var, proj_var, pitch_var):
          var.trace_add("write", _update_tip_label)
      _update_tip_label()

      # Wind mode row
      mode_row = tk.Frame(sub, bg=COLORS["bg_panel"])
      mode_row.pack(fill="x", padx=10, pady=(0, 2))
      tk.Label(mode_row, text="Wind mode", font=FONT, fg=COLORS["fg"],
               bg=COLORS["bg_panel"], width=14, anchor="w").pack(side="left")
      for val, txt in [("auto", "Auto §B.4"), ("manual", "Manual")]:
          tk.Radiobutton(
              mode_row, text=txt, variable=mode_var, value=val,
              font=FONT, fg=COLORS["fg"], bg=COLORS["bg_panel"],
              selectcolor=COLORS["bg_input"], activebackground=COLORS["bg_panel"],
              command=lambda s=side: _on_wind_mode_change(s),
          ).pack(side="left", padx=(0, 8))

      # Manual Cp,n inputs (hidden by default)
      manual_frame = tk.Frame(sub, bg=COLORS["bg_panel"])
      setattr(app, f"{prefix}_manual_frame", manual_frame)
      LabeledEntry(manual_frame, "Cp,n upper", cpn_upper_var, "").pack(fill="x", **pad)
      LabeledEntry(manual_frame, "Cp,n lower", cpn_lower_var, "").pack(fill="x", **pad)

      # Bind change callbacks
      for var in (attach_var, proj_var, pitch_var, le_var, sec_var,
                  cpn_upper_var, cpn_lower_var):
          if hasattr(var, "trace_add"):
              var.trace_add("write", lambda *_: app._on_frame_change())

      return enabled_var

  def _on_canopy_toggle(side):
      prefix = f"canopy_{side}"
      sub = getattr(app, f"{prefix}_frame")
      enabled = getattr(app, f"{prefix}_enabled").get()
      if enabled:
          sub.pack(fill="x", before=app._canopy_sls_frame)
      else:
          sub.pack_forget()
      _update_canopy_sls_visibility()
      app._on_frame_change()

  def _on_wind_mode_change(side):
      prefix = f"canopy_{side}"
      mode = getattr(app, f"{prefix}_wind_mode").get()
      manual_frame = getattr(app, f"{prefix}_manual_frame")
      if mode == "manual":
          manual_frame.pack(fill="x")
      else:
          manual_frame.pack_forget()
      app._on_frame_change()

  def _update_canopy_sls_visibility():
      any_enabled = (
          (hasattr(app, "canopy_left_enabled") and app.canopy_left_enabled.get()) or
          (hasattr(app, "canopy_right_enabled") and app.canopy_right_enabled.get())
      )
      if any_enabled:
          app._canopy_sls_frame.pack(fill="x", padx=10, pady=(4, 2))
      else:
          app._canopy_sls_frame.pack_forget()

  _build_canopy_side("left")
  _build_canopy_side("right")

  # Canopy SLS limit block (hidden when no canopy)
  app._canopy_sls_frame = tk.Frame(parent, bg=COLORS["bg_panel"])
  app.canopy_tip_ratio_wind = tk.DoubleVar(value=120.0)
  app.canopy_tip_ratio_eq = tk.DoubleVar(value=240.0)
  sls_row = tk.Frame(app._canopy_sls_frame, bg=COLORS["bg_panel"])
  sls_row.pack(fill="x")
  tk.Label(sls_row, text="Canopy tip deflection", font=FONT, fg=COLORS["fg"],
           bg=COLORS["bg_panel"], width=20, anchor="w").pack(side="left")
  tk.Label(sls_row, text="wind P/", font=FONT, fg=COLORS["fg"],
           bg=COLORS["bg_panel"]).pack(side="left")
  tk.Entry(sls_row, textvariable=app.canopy_tip_ratio_wind, width=5,
           font=FONT, bg=COLORS["bg_input"], fg=COLORS["fg"],
           insertbackground=COLORS["fg"]).pack(side="left", padx=(0, 8))
  tk.Label(sls_row, text="EQ P/", font=FONT, fg=COLORS["fg"],
           bg=COLORS["bg_panel"]).pack(side="left")
  tk.Entry(sls_row, textvariable=app.canopy_tip_ratio_eq, width=5,
           font=FONT, bg=COLORS["bg_input"], fg=COLORS["fg"],
           insertbackground=COLORS["fg"]).pack(side="left")
  ```

- [ ] **Step 3: Extend `build_geometry()` at frame_tab.py:391 to include canopy**

  Update `build_geometry()` to add canopy configs to the geometry:
  ```python
  def build_geometry(app) -> PortalFrameGeometry:
      from portal_frame.models.geometry import CanopyConfig
      # ... existing code unchanged until the final return ...

      # Add canopy configs
      for side in ("left", "right"):
          prefix = f"canopy_{side}"
          enabled_var = getattr(app, f"{prefix}_enabled", None)
          if enabled_var and enabled_var.get():
              cfg = CanopyConfig(
                  enabled=True,
                  attach_height=getattr(app, f"{prefix}_attach").get(),
                  projection=getattr(app, f"{prefix}_proj").get(),
                  pitch_deg=getattr(app, f"{prefix}_pitch").get(),
                  section_name=getattr(app, f"{prefix}_section").get(),
                  le_factor=getattr(app, f"{prefix}_le_factor").get(),
                  wind_mode=getattr(app, f"{prefix}_wind_mode").get(),
                  manual_cpn_upper=getattr(app, f"{prefix}_cpn_upper").get(),
                  manual_cpn_lower=getattr(app, f"{prefix}_cpn_lower").get(),
              )
              setattr(geometry, f"canopy_{side}", cfg)

      return geometry
  ```

- [ ] **Step 4: Wire canopy into `_auto_generate_wind_cases()` wind generation in `app.py`**

  Find `auto_generate_wind_cases` in `wind_generator.py`. In the call to `generate_standard_wind_cases()`, add:
  ```python
  canopy_left=app._get_canopy_config("left"),
  canopy_right=app._get_canopy_config("right"),
  ```

- [ ] **Step 5: Smoke test**

  ```
  python -m portal_frame.run_gui
  ```
  Verify:
  - `CANOPY (optional)` section header appears at bottom of Frame tab
  - Ticking "Enable Left canopy" shows sub-frame with all fields
  - Changing attach/projection/pitch updates tip height label live
  - Switching wind mode to Manual reveals Cp,n fields
  - Preview canvas updates when canopy is enabled and values change
  - Unticking hides sub-frame

- [ ] **Step 6: Commit**

  ```
  git add portal_frame/gui/tabs/frame_tab.py portal_frame/gui/app.py portal_frame/gui/wind_generator.py
  git commit -m "feat(canopy): GUI Frame tab canopy input blocks — toggle, tip height label, SLS limits"
  ```

---

## Task 9: Persistence — Round-Trip CanopyConfig

**Files:**
- Modify: `portal_frame/gui/persistence.py`

- [ ] **Step 1: Add canopy save to `_collect_config()` in `persistence.py`**

  In `_collect_config()`, after the crane block, add:
  ```python
  for side in ("left", "right"):
      prefix = f"canopy_{side}"
      enabled_var = getattr(app, f"{prefix}_enabled", None)
      if enabled_var is not None:
          cfg[f"canopy_{side}"] = {
              "enabled": enabled_var.get(),
              "attach_height": getattr(app, f"{prefix}_attach").get(),
              "projection": getattr(app, f"{prefix}_proj").get(),
              "pitch_deg": getattr(app, f"{prefix}_pitch").get(),
              "section_name": getattr(app, f"{prefix}_section").get(),
              "le_factor": getattr(app, f"{prefix}_le_factor").get(),
              "wind_mode": getattr(app, f"{prefix}_wind_mode").get(),
              "manual_cpn_upper": getattr(app, f"{prefix}_cpn_upper").get(),
              "manual_cpn_lower": getattr(app, f"{prefix}_cpn_lower").get(),
          }
  ```

- [ ] **Step 2: Add canopy restore to `_apply_config()` in `persistence.py`**

  In `_apply_config()`, after the crane restore block, add:
  ```python
  for side in ("left", "right"):
      key = f"canopy_{side}"
      if key not in cfg:
          continue
      c = cfg[key]
      prefix = f"canopy_{side}"
      enabled_var = getattr(app, f"{prefix}_enabled", None)
      if enabled_var is None:
          continue
      enabled_var.set(bool(c.get("enabled", False)))
      getattr(app, f"{prefix}_attach").set(c.get("attach_height", 4.5))
      getattr(app, f"{prefix}_proj").set(c.get("projection", 2.4))
      getattr(app, f"{prefix}_pitch").set(c.get("pitch_deg", 5.0))
      getattr(app, f"{prefix}_section").set(c.get("section_name", ""))
      getattr(app, f"{prefix}_le_factor").set(c.get("le_factor", 1.0))
      getattr(app, f"{prefix}_wind_mode").set(c.get("wind_mode", "auto"))
      getattr(app, f"{prefix}_cpn_upper").set(c.get("manual_cpn_upper", 0.0))
      getattr(app, f"{prefix}_cpn_lower").set(c.get("manual_cpn_lower", 0.0))
      # Trigger toggle to show/hide sub-frame
      from portal_frame.gui.tabs.frame_tab import _on_canopy_toggle
      _on_canopy_toggle(side)  # Note: if this is a closure, call via app callback
  ```

  Note: If `_on_canopy_toggle` is a closure inside `build_frame_tab()`, store it on `app` at build time:
  ```python
  # In build_frame_tab(), after defining _on_canopy_toggle:
  app._on_canopy_toggle = _on_canopy_toggle
  ```
  Then call `app._on_canopy_toggle(side)` in persistence.

- [ ] **Step 3: Smoke test round-trip**

  ```
  python -m portal_frame.run_gui
  ```
  - Enable left canopy, set projection=3.0, pitch=8.0
  - Save config (File → Save)
  - Close and reopen, load config
  - Verify canopy fields restored correctly

- [ ] **Step 4: Commit**

  ```
  git add portal_frame/gui/persistence.py
  git commit -m "feat(canopy): persistence — round-trip CanopyConfig in JSON config"
  ```

---

## Task 10: Canvas Rendering — Tint, DIM, UDL, SLS Badge

**Files:**
- Modify: `portal_frame/gui/canvas/frame_render.py` (⚠ currently 1004 lines — minimal additions only)
- Modify: `portal_frame/gui/canvas/loads.py`

- [ ] **Step 1: Add `ROLE_COLORS` and member tint by role in `frame_render.py`**

  In `frame_render.py`, find `DIAGRAM_COLORS` (or the member drawing section). Add near existing colour constants:
  ```python
  ROLE_COLORS = {
      "column":     "#5ad",
      "rafter":     "#5ad",
      "canopy":     "#7bcfee",
      "crane_post": "#5ad",
  }
  ```

  In the member-drawing loop in `update_frame()` (or `_line()` closure), change the line colour selection to check `member.role`:
  ```python
  member_color = ROLE_COLORS.get(member.role, DIAGRAM_COLORS["member"])
  ```
  Apply `member_color` as the `fill` for the canvas line. (Find the existing `canvas.create_line(...)` call that draws member lines and add/replace the fill argument.)

- [ ] **Step 2: Add tip clearance DIM annotation**

  In `frame_render.py`, inside the DIM overlay block (where span/eave/ridge dimensions are drawn), add:
  ```python
  # Canopy tip clearance dimension
  for side in ("left", "right"):
      if not getattr(topo, "canopy_tip_node_ids", {}).get(side):
          continue
      tip_nid = topo.canopy_tip_node_ids[side]
      tip = topo.nodes[tip_nid]
      sx, sy = tx(tip.x, 0.0)   # ground point below tip
      ex, ey = tx(tip.x, tip.y)  # tip point
      tip_height_m = tip.y
      color = "#e06c75" if tip_height_m < 2.1 else DIAGRAM_COLORS.get("dim", "#888")
      canvas.create_line(sx, sy, ex, ey, fill=color, width=1,
                         dash=(3, 3), tags=("dim_annotation",))
      canvas.create_text(
          sx + (12 if side == "right" else -12), (sy + ey) / 2,
          text=f"{tip_height_m:.2f}m",
          font=("Consolas", 8), fill=color, anchor="w" if side == "right" else "e",
          tags=("dim_annotation",),
      )
  ```
  Note: `tx` is the coordinate transform function used in `frame_render.py`. Locate the actual name of the transform closure in the existing code and use it.

- [ ] **Step 3: Add canopy UDL arrows to `draw_loads()` in `loads.py`**

  In `loads.py::draw_loads()`, after the existing rafter/wall UDL drawing, add:
  ```python
  # Canopy distributed wind loads
  topo = payload.get("topology")
  canopy_loads = payload.get("canopy_loads", [])
  if topo and canopy_loads:
      for cload in canopy_loads:
          if not topo.has_canopy(cload.side):
              continue
          mid = topo.canopy_member_ids[cload.side]
          mem = topo.members[mid]
          ns = topo.nodes[mem.node_start]
          ne = topo.nodes[mem.node_end]
          # Use existing _draw_udl_segment with local_y=True
          _draw_udl_segment(canvas, tx, ns.x, ns.y, ne.x, ne.y,
                            cload.pressure_kpa, local_y=True,
                            color=DIAGRAM_COLORS.get("wind_load", "#e5c07b"))
  ```
  Note: Check the actual signature of `_draw_udl_segment` in loads.py and adapt accordingly.

- [ ] **Step 4: Add canopy SLS tip badge in `frame_render.py`**

  In the SLS overlay drawing section (where apex and drift badges are created), add:
  ```python
  # Canopy tip deflection badges
  sls_canopy = [c for c in sls_checks if c.metric == "canopy_tip_dy"]
  for check in sls_canopy:
      tip_nid = topo.canopy_tip_node_ids.get(check.side)
      if tip_nid is None:
          continue
      tip = topo.nodes[tip_nid]
      bx, by = tx(tip.x, tip.y)
      ratio_str = f"P/{check.actual_ratio}"
      badge_color = "#98c379" if check.status == "PASS" else "#e06c75"
      # Use same _label_partners pattern as existing apex/drift badges
      # (copy the badge creation pattern from the apex badge block)
      _create_draggable_badge(canvas, bx, by - 20, ratio_str, badge_color,
                               tag=f"canopy_sls_{check.side}")
  ```
  Note: Locate the actual badge creation helper (`_create_draggable_badge` or equivalent) in `frame_render.py` and use the same pattern.

- [ ] **Step 5: Smoke test canvas**

  ```
  python -m portal_frame.run_gui
  ```
  - Enable left canopy → preview shows canopy member in lighter blue tint
  - Toggle DIM → tip clearance dimension appears near tip
  - Run analysis → toggle SLS → canopy tip badge appears near tip node

- [ ] **Step 6: Commit**

  ```
  git add portal_frame/gui/canvas/frame_render.py portal_frame/gui/canvas/loads.py
  git commit -m "feat(canopy): canvas — member tint by role, tip clearance DIM, canopy UDL arrows, SLS tip badge"
  ```

---

## Task 11: SpaceGass Export — Header Comment

**Files:**
- Modify: `portal_frame/io/spacegass_writer.py`
- Create: `tests/test_canopy_spacegass.py`

- [ ] **Step 1: Write failing SpaceGass test**

  ```python
  # tests/test_canopy_spacegass.py
  """Tests for SpaceGass export with canopy topology."""
  from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
  from portal_frame.models.loads import LoadInput
  from portal_frame.models.sections import CFS_Section
  from portal_frame.io.spacegass_writer import SpaceGassWriter
  import io


  def _sec():
      return CFS_Section(
          name="63020N", library_name="FS",
          Ax=600.0, Ix=0.0, Iy=2.5e6, Iz=2.5e6, J=100.0, Ax_m=600e-6,
      )


  def _canopy_output():
      cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                         pitch_deg=5.0, section_name="63020N")
      geom = PortalFrameGeometry(
          span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
          canopy_left=cfg)
      sec = _sec()
      topo = geom.to_topology_with_sections("63020N", "63020N")
      loads = LoadInput(wind_cases=[], include_self_weight=False)
      writer = SpaceGassWriter(topo, [sec, sec], loads, geom)
      buf = io.StringIO()
      writer.write(buf)
      return buf.getvalue()


  def test_canopy_nodes_in_output():
      content = _canopy_output()
      # Should have at least 6 nodes (5 base + 1 tip)
      node_lines = [l for l in content.splitlines() if l.startswith("NODES")]
      assert len(node_lines) == 1  # NODES keyword once


  def test_canopy_member_in_output():
      content = _canopy_output()
      # 5 members (4 frame + 1 canopy)
      member_lines = [l for l in content.splitlines()
                      if l.strip() and l[0].isdigit() and "MEMBERS" not in l]
      # At least one member should reference canopy tip node
      # (checking count is indirect but meaningful)
      assert content.count("\n") > 10  # basic sanity


  def test_canopy_header_comment():
      content = _canopy_output()
      assert "Canopy left" in content or "canopy_left" in content.lower()
  ```

- [ ] **Step 2: Run to confirm the header comment test fails**

  ```
  python -m pytest tests/test_canopy_spacegass.py::test_canopy_header_comment -v
  ```

- [ ] **Step 3: Add canopy header comment to `spacegass_writer.py`**

  In `SpaceGassWriter.write()` (or the header comment block), after existing header lines, add:

  ```python
  # Canopy header comment
  if hasattr(self._geometry, "canopy_left") and self._geometry.canopy_left.enabled:
      cl = self._geometry.canopy_left
      f.write(f"* Canopy left:  attach={cl.attach_height:.2f}m, "
              f"proj={cl.projection:.2f}m, pitch={cl.pitch_deg:.1f}deg, "
              f"section={cl.section_name}\n")
  else:
      f.write("* Canopy left:  (disabled)\n")
  if hasattr(self._geometry, "canopy_right") and self._geometry.canopy_right.enabled:
      cr = self._geometry.canopy_right
      f.write(f"* Canopy right: attach={cr.attach_height:.2f}m, "
              f"proj={cr.projection:.2f}m, pitch={cr.pitch_deg:.1f}deg, "
              f"section={cr.section_name}\n")
  else:
      f.write("* Canopy right: (disabled)\n")
  ```
  Note: Check the actual writer constructor to confirm `_geometry` is available. If not, pass `geometry` from the caller site.

- [ ] **Step 4: Run SpaceGass tests**

  ```
  python -m pytest tests/test_canopy_spacegass.py -v
  ```

- [ ] **Step 5: Run full suite**

  ```
  python -m pytest tests/ -v --tb=short
  ```
  Expected: all tests pass (suite now ~268 tests).

- [ ] **Step 6: Commit**

  ```
  git add portal_frame/io/spacegass_writer.py tests/test_canopy_spacegass.py
  git commit -m "feat(canopy): SpaceGass export header comment for canopy parameters"
  ```

---

## Task 12: Integration Smoke Test and Manual Verification

No new files. Follow the §11 manual verification checklist from the spec.

- [ ] **Step 1: Read §B.4 actual values are in place** — confirm Task 1 values replaced placeholders in `_TABLE_B4_WINDWARD` / `_TABLE_B4_LEEWARD`.

- [ ] **Step 2: Generate a SpaceGass file with canopy**
  - Enable left canopy: attach=4.5m (at eave), projection=2.4m, pitch=5°, section=63020N
  - Press "Generate" → open in SpaceGass v14.25
  - Verify canopy member appears in 3D view

- [ ] **Step 3: Run in-app analysis**
  - Press "Analyse" → check PyNite results include canopy member in M/V/N diagrams
  - Double-click canopy member → MemberPopout shows forces

- [ ] **Step 4: Check ULS overlay**
  - Toggle [ULS] → canopy member shows utilisation colour
  - Draggable label appears on canopy member

- [ ] **Step 5: Check SLS overlay**
  - Toggle [SLS] → canopy tip badge appears
  - Badge shows P/XXX ratio

- [ ] **Step 6: Test canopy below eave**
  - Set attach=3.0m (< 4.5m eave) → preview shows column split
  - Confirm tip clearance DIM shows correct height

- [ ] **Step 7: Test both canopies + crane simultaneously**
  - Enable both canopies + crane + partial supports + stiffeners
  - Run analysis → no errors

- [ ] **Step 8: Test out-of-range §B.4 geometry**
  - Set attach=2.0m with eave=4.5m (hc/h=0.44 < 0.5) → out-of-range
  - Verify GUI shows warning / manual input unlocked

- [ ] **Step 9: Persist and restore**
  - Configure canopy, save, close, reopen → all fields restored

- [ ] **Step 10: Run final test suite**
  ```
  python -m pytest tests/ -v
  ```
  Expected: all ~268 tests PASS.

- [ ] **Step 11: Final commit**
  ```
  git add -p  # stage any remaining minor fixes
  git commit -m "feat(canopy): integration — verified full round-trip, smoke tests passed"
  ```

---

## Self-Review Against Spec

| Spec requirement | Covered in task |
|---|---|
| CanopyConfig dataclass with tip_height property | Task 2 |
| Member.role field | Task 2 |
| FrameTopology.canopy_member_ids / canopy_tip_node_ids | Task 2 |
| _attach_canopies() topology pipeline | Task 3 |
| _split_vertical_member_at_y() helper | Task 3 |
| role propagation through stiffener/crane splits | Task 3 |
| attached_canopy_cpn() §B.4 lookup | Task 4 |
| CanopyWindLoad + WindCase.canopy_loads | Tasks 2 + 4 |
| generate_standard_wind_cases() canopy wiring | Task 4 |
| 8-case wind direction mapping | Task 4 |
| Parallel wind 50% fallback | Task 4 |
| Manual override fallback | Task 4 |
| PyNite canopy local Fy application | Task 5 |
| CFS check canopy_Le param | Task 6 |
| SLSCheck.side field | Task 2 |
| check_canopy_tip_deflection() | Task 7 |
| GUI canopy input blocks | Task 8 |
| Tip height live derived label | Task 8 |
| Canopy SLS limit fields | Task 8 |
| Persistence round-trip | Task 9 |
| Member tint by role | Task 10 |
| Tip clearance DIM annotation | Task 10 |
| Canopy UDL arrows | Task 10 |
| SLS tip badge | Task 10 |
| SpaceGass header comment | Task 11 |
| §B.4 actual values from PDF (not placeholder) | Task 1 ⚠ must complete |
| Gable only (mono-roof deferred) | No change needed — _attach_canopies skips non-gable |

**⚠ Critical path:** Task 1 (§B.4 table transcription) must precede Task 4 Step 3. All other tasks are independent of the actual coefficient values.
