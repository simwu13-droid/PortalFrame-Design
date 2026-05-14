"""Frame topology abstraction — nodes, members, and geometry builders."""

import math
from dataclasses import dataclass, field

from portal_frame.models.stiffeners import StiffenerLayout


@dataclass
class Node:
    """A point in the structural model."""
    id: int
    x: float
    y: float
    z: float = 0.0  # 3D-ready, defaults to 0 for 2D


@dataclass
class Member:
    """A structural member connecting two nodes."""
    id: int
    node_start: int  # Node ID
    node_end: int    # Node ID
    section_id: int  # Maps to section assignment (1=column, 2=rafter)
    role: str = "rafter"   # "column" | "rafter" | "canopy" | "crane_post"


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
    canopy_member_ids: dict = field(default_factory=dict)    # {"left": member_id, "right": member_id}
    canopy_tip_node_ids: dict = field(default_factory=dict)  # {"left": node_id, "right": node_id}

    def has_canopy(self, side: str) -> bool:
        return side in self.canopy_member_ids

    def get_node(self, node_id: int) -> Node:
        return self.nodes[node_id]

    def get_members_at_node(self, node_id: int) -> list[Member]:
        return [m for m in self.members.values()
                if m.node_start == node_id or m.node_end == node_id]

    def get_base_nodes(self) -> list[Node]:
        """Nodes at y=0 (ground level)."""
        return [n for n in self.nodes.values() if n.y == 0.0]

    def get_eave_nodes(self) -> list[Node]:
        """Nodes at eave height (connected to both a column and a rafter).

        Uses geometry (vertical vs non-vertical members) rather than
        section_id so it works correctly after stiffener splitting
        where column sub-members carry section_ids > 2.
        """
        eave = []
        for n in self.nodes.values():
            if n.y == 0.0:
                continue  # base node
            members = self.get_members_at_node(n.id)
            has_vertical = any(
                abs(self.nodes[m.node_start].x - self.nodes[m.node_end].x) < 1e-6
                for m in members
            )
            has_non_vertical = any(
                abs(self.nodes[m.node_start].x - self.nodes[m.node_end].x) >= 1e-6
                for m in members
            )
            if has_vertical and has_non_vertical:
                eave.append(n)
        return sorted(eave, key=lambda n: n.x)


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


@dataclass
class PortalFrameGeometry:
    """Portal frame parameters — generates a 2D topology.

    Supports two roof types:
      - "gable": symmetric or asymmetric pitched roof. Apex position is
                 derived from roof_pitch (left) and roof_pitch_2 (right).
                 Produces 5 nodes, 4 members.
      - "mono":  monopitch (lean-to) roof sloping from left eave up to right
                 ridge. Produces 4 nodes, 3 members.

    Defaults produce the same 5-node/4-member symmetric gable as the original
    implementation, preserving full backward compatibility.
    """
    span: float           # Clear span (m)
    eave_height: float    # Eave height (m)
    roof_pitch: float     # Roof pitch (degrees) — left rafter (alpha1)
    bay_spacing: float    # Bay spacing / tributary width (m) — for load calc
    roof_type: str = "gable"          # "gable" or "mono"
    roof_pitch_2: float | None = None  # Right rafter pitch (alpha2), None = same as roof_pitch
    # Legacy field — ignored if roof_pitch_2 is set
    apex_position_pct: float = 50.0
    crane_rail_height: float | None = None  # Height of crane bracket nodes (m)

    # ── Canopy arms ──
    canopy_left: CanopyConfig = field(default_factory=CanopyConfig)
    canopy_right: CanopyConfig = field(default_factory=CanopyConfig)

    # ── Stiffener layouts (None = no segmentation, current behaviour) ──
    column_stiffeners: StiffenerLayout | None = None
    rafter_stiffeners: StiffenerLayout | None = None
    mirror_columns: bool = True
    mirror_rafters: bool = True
    column_stiffeners_right: StiffenerLayout | None = None
    rafter_stiffeners_right: StiffenerLayout | None = None

    # ------------------------------------------------------------------
    # Derived geometry properties
    # ------------------------------------------------------------------

    @property
    def _effective_pitch_2(self) -> float:
        """Resolved right-side pitch in degrees."""
        if self.roof_pitch_2 is not None:
            return self.roof_pitch_2
        # Legacy: derive from apex_position_pct if pitch_2 not set
        if self.apex_position_pct == 50.0:
            return self.roof_pitch
        # Backward compat: compute pitch2 from apex_position_pct
        apex_x = self.span * self.apex_position_pct / 100.0
        rise = apex_x * math.tan(math.radians(self.roof_pitch))
        run = self.span - apex_x
        if run <= 0:
            return 90.0
        return math.degrees(math.atan2(rise, run))

    @property
    def apex_x(self) -> float:
        """X coordinate of the apex/ridge node.

        For gable: derived from the two pitches so both slopes meet.
            apex_x = span * tan(pitch2) / (tan(pitch1) + tan(pitch2))
        For mono:  ridge is at the far (right) end = span.
        """
        if self.roof_type == "mono":
            return self.span
        p1 = math.tan(math.radians(self.roof_pitch))
        p2 = math.tan(math.radians(self._effective_pitch_2))
        if p1 + p2 == 0:
            return self.span / 2.0
        return self.span * p2 / (p1 + p2)

    @property
    def ridge_height(self) -> float:
        """Height of the apex/ridge above ground."""
        if self.roof_type == "mono":
            return self.eave_height + self.span * math.tan(math.radians(self.roof_pitch))
        return self.eave_height + self.apex_x * math.tan(math.radians(self.roof_pitch))

    @property
    def left_pitch(self) -> float:
        """Left rafter pitch in degrees (alpha1)."""
        return self.roof_pitch

    @property
    def right_pitch(self) -> float:
        """Right rafter pitch in degrees (alpha2)."""
        if self.roof_type == "mono":
            return self.roof_pitch
        return self._effective_pitch_2

    # ------------------------------------------------------------------
    # Topology builders
    # ------------------------------------------------------------------

    def to_topology(self) -> FrameTopology:
        """Dispatch to the appropriate topology builder."""
        if self.roof_type == "mono":
            topo = self._build_mono_topology()
        else:
            topo = self._build_gable_topology()
        topo.section_assignments = {1: "<column>", 2: "<rafter>"}
        topo = self._apply_stiffener_segments(topo)
        topo = self._insert_crane_brackets(topo)
        topo = self._attach_canopies(topo)
        return topo

    def to_topology_with_sections(self, column_section_name: str,
                                  rafter_section_name: str) -> FrameTopology:
        """Like to_topology() but seeds section_assignments with real names.

        Use this from solver / writer call sites that know which sections
        were chosen. The legacy to_topology() leaves placeholder names.
        """
        if self.roof_type == "mono":
            topo = self._build_mono_topology()
        else:
            topo = self._build_gable_topology()
        topo.section_assignments = {
            1: column_section_name,
            2: rafter_section_name,
        }
        topo = self._apply_stiffener_segments(topo)
        topo = self._insert_crane_brackets(topo)
        topo = self._attach_canopies(topo)
        return topo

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

    def _insert_crane_brackets(self, topo: FrameTopology) -> FrameTopology:
        """Insert crane bracket nodes into columns, splitting each column at the bracket height.

        Returns topo unchanged if crane_rail_height is None, <= 0, or >= eave_height.
        """
        h = self.crane_rail_height
        if h is None or h <= 0 or h >= self.eave_height:
            return topo

        next_node_id = max(topo.nodes) + 1
        next_member_id = max(topo.members) + 1

        # Find column members that span the bracket height
        columns_to_split = []
        for m in list(topo.members.values()):
            # Use geometry to identify column members (vertical: same x both ends)
            # after stiffener splitting, column sub-members may have section_id != 1
            n_s = topo.nodes[m.node_start]
            n_e = topo.nodes[m.node_end]
            if abs(n_s.x - n_e.x) >= 1e-6:
                continue  # not a vertical (column) member
            y_lo = min(n_s.y, n_e.y)
            y_hi = max(n_s.y, n_e.y)
            if y_lo < h < y_hi:
                columns_to_split.append(m)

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
                next_member_id, bot_id, next_node_id, parent_sid, role="column")
            next_member_id += 1
            topo.members[next_member_id] = Member(
                next_member_id, next_node_id, top_id, parent_sid, role="column")
            next_member_id += 1
            next_node_id += 1

        return topo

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
            tip_x = (x_col - cfg.projection if side == "left"
                     else x_col + cfg.projection)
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

    def _apply_stiffener_segments(self, topo: FrameTopology) -> FrameTopology:
        """Split column / rafter members into sub-members per StiffenerLayout.

        - Columns (section_id == 1): start = base node, end = knee node.
            mirror_columns=True applies column_stiffeners to BOTH columns.
        - Rafters (section_id == 2): start = knee node, end = apex node.
            For the right rafter under mirror, segments are reversed so that
            the knee-end stays adjacent to the right knee.
        """
        from portal_frame.models.stiffeners import validate_layout_length

        col_layout = self.column_stiffeners
        col_layout_r = col_layout if self.mirror_columns else self.column_stiffeners_right
        raf_layout = self.rafter_stiffeners
        raf_layout_r = raf_layout if self.mirror_rafters else self.rafter_stiffeners_right

        if all(layout is None for layout in
               (col_layout, col_layout_r, raf_layout, raf_layout_r)):
            return topo

        # Track next available IDs
        next_node_id = max(topo.nodes) + 1
        next_member_id = max(topo.members) + 1
        next_section_id = max(topo.section_assignments) + 1
        # Reuse same section_id for the same name across the topology
        name_to_id: dict[str, int] = {}

        # Group columns by side (left vs right), rafters by side
        apex_x = self.apex_x
        columns_left = []
        columns_right = []
        rafters_left = []
        rafters_right = []
        for m in list(topo.members.values()):
            n_start = topo.nodes[m.node_start]
            n_end = topo.nodes[m.node_end]
            if m.section_id == 1:
                mid_x = 0.5 * (n_start.x + n_end.x)
                if mid_x < apex_x:
                    columns_left.append(m)
                else:
                    columns_right.append(m)
            elif m.section_id == 2:
                mid_x = 0.5 * (n_start.x + n_end.x)
                if mid_x < apex_x:
                    rafters_left.append(m)
                else:
                    rafters_right.append(m)

        def section_id_for(name: str) -> int:
            nonlocal next_section_id
            if name in name_to_id:
                return name_to_id[name]
            sid = next_section_id
            next_section_id += 1
            name_to_id[name] = sid
            topo.section_assignments[sid] = name
            return sid

        def split_member(m, layout, *, reverse: bool,
                         preserve_direction: bool = False):
            nonlocal next_node_id, next_member_id

            n_start = topo.nodes[m.node_start]
            n_end = topo.nodes[m.node_end]

            # For columns walk from lower-y (base→knee) by reordering when needed.
            # preserve_direction=True keeps the original node_start→node_end order
            # — required for rafters so PyNite's local-y axis is not flipped.
            if not preserve_direction and n_start.y > n_end.y:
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
                sid = section_id_for(seg.section_name)
                topo.members[next_member_id] = Member(
                    next_member_id, prev_id, end_id, sid, role=m.role,
                )
                next_member_id += 1
                prev_id = end_id

        # Apply column layouts.
        # Right columns use preserve_direction=True so sub-members inherit the
        # original I→J direction (eave→base).  Reversing the I/J of a column
        # flips PyNite's local-y/-z and therefore the SIGN of Mz at every
        # station — which corrupts asymmetric-wind envelopes.  reverse=True
        # then places layout.segments[0] (the base-end segment) adjacent to
        # the base node despite the eave→base traversal.
        if col_layout is not None:
            for m in columns_left:
                split_member(m, col_layout, reverse=False)
        if self.mirror_columns and col_layout is not None:
            for m in columns_right:
                split_member(m, col_layout, reverse=True,
                             preserve_direction=True)
        elif not self.mirror_columns and col_layout_r is not None:
            for m in columns_right:
                split_member(m, col_layout_r, reverse=True,
                             preserve_direction=True)

        # Apply rafter layouts.
        # Right rafters use preserve_direction=True so sub-members inherit the
        # original I→J direction (apex→eave), keeping PyNite's local-y axis
        # consistent with the original unsplit member.  reverse=True places
        # layout.segments[0] (the knee/eave-end segment) at the eave end.
        if raf_layout is not None:
            for m in rafters_left:
                split_member(m, raf_layout, reverse=False)
        if self.mirror_rafters and raf_layout is not None:
            for m in rafters_right:
                split_member(m, raf_layout, reverse=True,
                             preserve_direction=True)
        elif not self.mirror_rafters and raf_layout_r is not None:
            for m in rafters_right:
                split_member(m, raf_layout_r, reverse=True,
                             preserve_direction=True)

        return topo

    def _build_gable_topology(self) -> FrameTopology:
        """Build a gable (pitched) 2D portal frame.

        Node 1 (0,0) -> Node 2 (0,eave) -> Node 3 (apex_x,ridge)
        -> Node 4 (span,eave) -> Node 5 (span,0)

        Members: 1(col-L), 2(raft-L), 3(raft-R), 4(col-R)
        Section IDs: 1=column, 2=rafter
        """
        ridge = self.ridge_height
        nodes = {
            1: Node(1, 0.0, 0.0),
            2: Node(2, 0.0, self.eave_height),
            3: Node(3, self.apex_x, ridge),
            4: Node(4, self.span, self.eave_height),
            5: Node(5, self.span, 0.0),
        }
        members = {
            1: Member(1, 1, 2, 1, role="column"),  # Left column
            2: Member(2, 2, 3, 2, role="rafter"),  # Left rafter
            3: Member(3, 3, 4, 2, role="rafter"),  # Right rafter
            4: Member(4, 4, 5, 1, role="column"),  # Right column
        }
        return FrameTopology(nodes=nodes, members=members)

    def _build_mono_topology(self) -> FrameTopology:
        """Build a monopitch (lean-to) 2D portal frame.

        Node 1 (0,0) -> Node 2 (0,eave) -> Node 3 (span,ridge) -> Node 4 (span,0)

        Members: 1(col-L), 2(rafter), 3(col-R)
        Section IDs: 1=column, 2=rafter
        """
        ridge = self.ridge_height
        nodes = {
            1: Node(1, 0.0, 0.0),
            2: Node(2, 0.0, self.eave_height),
            3: Node(3, self.span, ridge),
            4: Node(4, self.span, 0.0),
        }
        members = {
            1: Member(1, 1, 2, 1, role="column"),  # Left column
            2: Member(2, 2, 3, 2, role="rafter"),  # Rafter (full span)
            3: Member(3, 3, 4, 1, role="column"),  # Right column
        }
        return FrameTopology(nodes=nodes, members=members)
