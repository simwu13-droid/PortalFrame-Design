"""Load-arrow data builders for the Qt canvas.

Pure data layer: each ``build_*`` function returns ``ArrowSpec`` /
``LabelSpec`` specs (and, for the ``*_grouped`` builders, per-member zone
groups for baselines). The PyVista rendering lives in
``load_arrows_render`` and the shared geometry maths in
``load_arrows_geometry``; both are re-exported below so existing
``from ...load_arrows import ...`` call sites keep working unchanged.

Sign convention: the CANVAS convention, NOT PyNite.
  positive w_kn  ->  arrow tip DOWN  (gravity loads)
  negative w_kn  ->  arrow tip UP    (uplift)
See CLAUDE.md "Canvas Load Arrow Sign Convention".
"""
from __future__ import annotations

from typing import Literal

from portal_frame.models.geometry import FrameTopology

from portal_frame.gui_qt.canvas.load_arrows_geometry import (
    ArrowSpec,
    LabelSpec,
    set_load_scale,
    _canopy_member_ids,
    _column_member_ids,
    _column_split_by_side,
    _find_transverse_combo,
    _iter_loaded_brackets,
    _perpendicular_member_vector,
    _rafter_member_ids,
    _rafter_split_by_side,
    _resolve_visual_length,
    _sample_member,
    _scaled_vector,
    _split_rafter_by_pct,
    _wind_max_w,
)
from portal_frame.gui_qt.canvas.load_arrows_render import (
    ARROW_ACTOR_PREFIX,
    ARROW_LABEL_PREFIX,
    BASELINE_ACTOR_PREFIX,
    clear_arrow_labels,
    clear_arrows,
    clear_baselines,
    render_arrow_labels,
    render_arrows,
    render_baselines,
)

__all__ = [
    # Data builders (defined in this module).
    "build_gravity_arrows_grouped", "build_gravity_labels",
    "build_wind_arrows_grouped", "build_wind_labels",
    "build_canopy_wind_arrows", "build_canopy_wind_arrows_grouped",
    "build_canopy_wind_labels",
    "build_eq_arrows", "build_eq_labels",
    "build_crane_arrows", "build_crane_labels",
    "build_crane_transverse_arrows", "build_crane_transverse_labels",
    # Re-exported from load_arrows_geometry.
    "ArrowSpec", "LabelSpec", "set_load_scale",
    # Re-exported from load_arrows_render.
    "ARROW_ACTOR_PREFIX", "ARROW_LABEL_PREFIX", "BASELINE_ACTOR_PREFIX",
    "render_arrows", "render_arrow_labels", "render_baselines",
    "clear_arrows", "clear_arrow_labels", "clear_baselines",
]


# --- Gravity (G / Q) -----------------------------------------------------

def build_gravity_arrows_grouped(
    *,
    topology: FrameTopology,
    dead_load_roof: float,
    dead_load_wall: float,
    live_load_roof: float,
    bay_spacing: float,
    case_name: str,
) -> tuple[list[ArrowSpec], list[list[list[ArrowSpec]]]]:
    """Build gravity arrows for case G or Q with per-member zone groups.

    Returns (arrows, member_zone_groups) where member_zone_groups is a list with
    one entry per member, each entry being a list of zone groups (gravity has one
    zone per member so the inner list always has one element). Returns ([], [])
    for any other case name.
    """
    if case_name not in ("G", "Q"):
        return [], []

    if case_name == "G":
        roof_w = dead_load_roof * bay_spacing
        wall_w = dead_load_wall * bay_spacing
        cat = "dead"
    else:
        roof_w = live_load_roof * bay_spacing
        wall_w = 0.0
        cat = "live"

    max_w = max(abs(roof_w), abs(wall_w), 1e-9)
    vlen = _resolve_visual_length(topology)
    arrows: list[ArrowSpec] = []
    member_zone_groups: list[list[list[ArrowSpec]]] = []

    def _member_endpoints(mid: int) -> tuple[tuple[float, float], tuple[float, float]]:
        m = topology.members[mid]
        a = topology.nodes[m.node_start]
        b = topology.nodes[m.node_end]
        return (a.x, a.y), (b.x, b.y)

    if roof_w != 0.0:
        vec = _scaled_vector(roof_w, max_w, vlen)
        for mid in _rafter_member_ids(topology):
            (sx, sy), (ex, ey) = _member_endpoints(mid)
            start_corner = ArrowSpec(position=(sx, sy, 0.0), vector=vec, category=cat)
            end_corner = ArrowSpec(position=(ex, ey, 0.0), vector=vec, category=cat)
            grp: list[ArrowSpec] = [start_corner]
            arrows.append(start_corner)
            for x, y in _sample_member(topology, mid):
                a = ArrowSpec(position=(x, y, 0.0), vector=vec, category=cat)
                grp.append(a)
                arrows.append(a)
            grp.append(end_corner)
            arrows.append(end_corner)
            member_zone_groups.append([grp])

    # Canopy members — carry the same roof dead/live gravity load
    if roof_w != 0.0:
        for mid in _canopy_member_ids(topology):
            m_member = topology.members[mid]
            a_node = topology.nodes[m_member.node_start]
            b_node = topology.nodes[m_member.node_end]
            start_corner = ArrowSpec(position=(a_node.x, a_node.y, 0.0),
                                     vector=vec, category=cat)
            end_corner = ArrowSpec(position=(b_node.x, b_node.y, 0.0),
                                   vector=vec, category=cat)
            grp: list[ArrowSpec] = [start_corner]
            arrows.append(start_corner)
            for x, y in _sample_member(topology, mid):
                a_spec = ArrowSpec(position=(x, y, 0.0), vector=vec,
                                   category=cat)
                grp.append(a_spec)
                arrows.append(a_spec)
            grp.append(end_corner)
            arrows.append(end_corner)
            member_zone_groups.append([grp])

    if wall_w != 0.0:
        vec = _scaled_vector(wall_w, max_w, vlen)
        for mid in _column_member_ids(topology):
            (sx, sy), (ex, ey) = _member_endpoints(mid)
            start_corner = ArrowSpec(position=(sx, sy, 0.0), vector=vec, category=cat)
            end_corner = ArrowSpec(position=(ex, ey, 0.0), vector=vec, category=cat)
            grp = [start_corner]
            arrows.append(start_corner)
            for x, y in _sample_member(topology, mid):
                a = ArrowSpec(position=(x, y, 0.0), vector=vec, category=cat)
                grp.append(a)
                arrows.append(a)
            grp.append(end_corner)
            arrows.append(end_corner)
            member_zone_groups.append([grp])

    return arrows, member_zone_groups


def build_gravity_labels(
    *,
    topology: FrameTopology,
    dead_load_roof: float,
    dead_load_wall: float,
    live_load_roof: float,
    bay_spacing: float,
    case_name: str,
) -> list[LabelSpec]:
    """Build one label per loaded member for case G or Q."""
    if case_name not in ("G", "Q"):
        return []
    if case_name == "G":
        roof_w = dead_load_roof * bay_spacing
        wall_w = dead_load_wall * bay_spacing
        cat: Literal["dead", "live", "wind", "earthquake", "crane"] = "dead"
    else:
        roof_w = live_load_roof * bay_spacing
        wall_w = 0.0
        cat = "live"

    vlen = _resolve_visual_length(topology)
    labels: list[LabelSpec] = []

    if roof_w != 0.0:
        txt = f"{abs(roof_w):.2f} kN/m"
        for mid in _rafter_member_ids(topology):
            pts = _sample_member(topology, mid)
            if not pts:
                continue
            cx, cy = pts[len(pts) // 2]
            # Place label above the rafter (shaft extends away from member)
            offset_y = vlen * 1.2
            # For uplift (roof_w < 0) the shaft goes downward, label goes below
            label_y = cy + (offset_y if roof_w > 0 else -offset_y)
            labels.append(LabelSpec(
                position=(cx, label_y, 0.0),
                text=txt,
                category=cat,
            ))

    if wall_w != 0.0:
        txt = f"{abs(wall_w):.2f} kN/m"
        for mid in _column_member_ids(topology):
            pts = _sample_member(topology, mid)
            if not pts:
                continue
            cx, cy = pts[len(pts) // 2]
            offset_x = vlen * 1.2
            # Wall arrows are horizontal; label sits to the interior side
            label_x = cx + (offset_x if wall_w > 0 else -offset_x)
            labels.append(LabelSpec(
                position=(label_x, cy, 0.0),
                text=txt,
                category=cat,
            ))

    # Canopy members — same roof dead/live load as rafters.
    if roof_w != 0.0:
        txt = f"{abs(roof_w):.2f} kN/m"
        for mid in _canopy_member_ids(topology):
            pts = _sample_member(topology, mid)
            if not pts:
                continue
            cx, cy = pts[len(pts) // 2]
            offset_y = vlen * 1.2
            label_y = cy + (offset_y if roof_w > 0 else -offset_y)
            labels.append(LabelSpec(
                position=(cx, label_y, 0.0),
                text=txt,
                category=cat,
            ))

    return labels


# --- Wind ----------------------------------------------------------------

def build_wind_arrows_grouped(
    *, topology: FrameTopology, case, bay_spacing: float,
) -> tuple[list[ArrowSpec], list[list[list[ArrowSpec]]]]:
    """Build wind arrows for a WindCase with per-member zone groups.

    member_zone_groups: one entry per member, each entry is a list of zone groups
    ordered along the member (start → end). Multi-zone rafters have multiple zone
    groups per member; uniform rafters and wall columns have one zone per member.
    This structure allows render_baselines to draw a connected staircase per
    member. Returns ([], []) if case is None.
    """
    if case is None:
        return [], []

    max_w = _wind_max_w(case, bay_spacing)
    vlen = _resolve_visual_length(topology)

    left_rafters, right_rafters = _rafter_split_by_side(topology)
    left_cols, right_cols = _column_split_by_side(topology)

    arrows: list[ArrowSpec] = []
    member_zone_groups: list[list[list[ArrowSpec]]] = []

    def _member_point(mid: int, pct: float) -> tuple[float, float]:
        """Exact world position at pct (0-100) along a member."""
        m = topology.members[mid]
        a = topology.nodes[m.node_start]
        b = topology.nodes[m.node_end]
        t = pct / 100.0
        return (a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t)

    def _zone_arrows(rafter_ids, zones, side):
        for mid in rafter_ids:
            member_zones: list[list[ArrowSpec]] = []
            for zone in zones:
                w = zone.pressure * bay_spacing
                vec = _perpendicular_member_vector(topology, mid, w, max_w, vlen)
                grp: list[ArrowSpec] = []

                # Exact zone-start corner — anchors baseline AND is rendered as an arrow.
                sx, sy = _member_point(mid, zone.start_pct)
                start_corner = ArrowSpec(position=(sx, sy, 0.0), vector=vec,
                                         category="wind", label=f"{side}_rafter_m{mid}")
                grp.append(start_corner)
                arrows.append(start_corner)

                # Interior sampled arrows.
                for x, y in _split_rafter_by_pct(topology, mid, zone.start_pct, zone.end_pct):
                    a = ArrowSpec(position=(x, y, 0.0), vector=vec,
                                  category="wind", label=f"{side}_rafter_m{mid}")
                    grp.append(a)
                    arrows.append(a)

                # Exact zone-end corner.
                ex, ey = _member_point(mid, zone.end_pct)
                end_corner = ArrowSpec(position=(ex, ey, 0.0), vector=vec,
                                       category="wind", label=f"{side}_rafter_m{mid}")
                grp.append(end_corner)
                arrows.append(end_corner)

                if grp:
                    member_zones.append(grp)
            if member_zones:
                member_zone_groups.append(member_zones)

    def _uniform_arrows(rafter_ids, pressure_kpa, side):
        if pressure_kpa == 0.0:
            return
        w = pressure_kpa * bay_spacing
        for mid in rafter_ids:
            vec = _perpendicular_member_vector(topology, mid, w, max_w, vlen)
            m = topology.members[mid]
            a_node = topology.nodes[m.node_start]
            b_node = topology.nodes[m.node_end]
            start_corner = ArrowSpec(position=(a_node.x, a_node.y, 0.0), vector=vec,
                                     category="wind", label=f"{side}_rafter_m{mid}")
            end_corner = ArrowSpec(position=(b_node.x, b_node.y, 0.0), vector=vec,
                                   category="wind", label=f"{side}_rafter_m{mid}")
            grp: list[ArrowSpec] = [start_corner]
            arrows.append(start_corner)
            for x, y in _sample_member(topology, mid):
                aspec = ArrowSpec(
                    position=(x, y, 0.0),
                    vector=vec,
                    category="wind",
                    label=f"{side}_rafter_m{mid}",
                )
                grp.append(aspec)
                arrows.append(aspec)
            grp.append(end_corner)
            arrows.append(end_corner)
            if grp:
                member_zone_groups.append([grp])  # one zone per member

    if case.left_rafter_zones:
        _zone_arrows(left_rafters, case.left_rafter_zones, "left")
    else:
        _uniform_arrows(left_rafters, case.left_rafter, "left")

    if case.right_rafter_zones:
        _zone_arrows(right_rafters, case.right_rafter_zones, "right")
    else:
        _uniform_arrows(right_rafters, case.right_rafter, "right")

    # Wall arrows (horizontal) — one zone per column member
    for col_ids, pressure_kpa, side in (
        (left_cols, case.left_wall, "left"),
        (right_cols, case.right_wall, "right"),
    ):
        if pressure_kpa == 0.0 or not col_ids:
            continue
        w = pressure_kpa * bay_spacing
        sign_x = +1.0 if side == "left" else -1.0
        if w < 0:
            sign_x = -sign_x
        visual = vlen * (abs(w) / max_w) if max_w > 0 else 0.0
        vec = (sign_x * visual, 0.0, 0.0)
        for mid in col_ids:
            m = topology.members[mid]
            a_node = topology.nodes[m.node_start]
            b_node = topology.nodes[m.node_end]
            start_corner = ArrowSpec(position=(a_node.x, a_node.y, 0.0), vector=vec,
                                     category="wind", label=f"{side}_wall_m{mid}")
            end_corner = ArrowSpec(position=(b_node.x, b_node.y, 0.0), vector=vec,
                                   category="wind", label=f"{side}_wall_m{mid}")
            grp = [start_corner]
            arrows.append(start_corner)
            for x, y in _sample_member(topology, mid):
                aspec = ArrowSpec(
                    position=(x, y, 0.0),
                    vector=vec,
                    category="wind",
                    label=f"{side}_wall_m{mid}",
                )
                grp.append(aspec)
                arrows.append(aspec)
            grp.append(end_corner)
            arrows.append(end_corner)
            if grp:
                member_zone_groups.append([grp])  # one zone per member

    return arrows, member_zone_groups


def build_wind_labels(
    *,
    topology: FrameTopology,
    case,
    bay_spacing: float,
) -> list[LabelSpec]:
    """Build labels for a wind case (one per zone per rafter side + one per wall).

    Position each label at the midpoint of the zone, offset further outward
    from the member by ~1.5x the arrow length so it sits clear of the arrows.
    """
    if case is None:
        return []

    max_w = _wind_max_w(case, bay_spacing)
    vlen = _resolve_visual_length(topology)

    left_rafters, right_rafters = _rafter_split_by_side(topology)
    left_cols, right_cols = _column_split_by_side(topology)

    labels: list[LabelSpec] = []
    OFFSET_FACTOR = 1.6  # how far from the member to place the label

    def _midpoint_of_pct_range(mid, start_pct, end_pct):
        m = topology.members[mid]
        a = topology.nodes[m.node_start]
        b = topology.nodes[m.node_end]
        t = (start_pct + end_pct) / 200.0  # midpoint pct/100
        return a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t

    def _zone_label(rafter_ids, zones, side):
        for mid in rafter_ids:
            for zone in zones:
                w = zone.pressure * bay_spacing
                if abs(w) < 1e-9:
                    continue
                cx, cy = _midpoint_of_pct_range(mid, zone.start_pct, zone.end_pct)
                vec = _perpendicular_member_vector(topology, mid, w, max_w, vlen)
                # Place label OUTSIDE the arrows (in the tail direction).
                lx = cx - vec[0] * OFFSET_FACTOR
                ly = cy - vec[1] * OFFSET_FACTOR
                labels.append(LabelSpec(
                    position=(lx, ly, 0.0),
                    text=f"{abs(w):.2f} kN/m",
                    category="wind",
                ))

    def _uniform_label(rafter_ids, pressure_kpa, side):
        if pressure_kpa == 0.0:
            return
        w = pressure_kpa * bay_spacing
        for mid in rafter_ids:
            cx, cy = _midpoint_of_pct_range(mid, 0.0, 100.0)
            vec = _perpendicular_member_vector(topology, mid, w, max_w, vlen)
            lx = cx - vec[0] * OFFSET_FACTOR
            ly = cy - vec[1] * OFFSET_FACTOR
            labels.append(LabelSpec(
                position=(lx, ly, 0.0),
                text=f"{abs(w):.2f} kN/m",
                category="wind",
            ))

    if case.left_rafter_zones:
        _zone_label(left_rafters, case.left_rafter_zones, "left")
    else:
        _uniform_label(left_rafters, case.left_rafter, "left")
    if case.right_rafter_zones:
        _zone_label(right_rafters, case.right_rafter_zones, "right")
    else:
        _uniform_label(right_rafters, case.right_rafter, "right")

    # Wall labels (horizontal arrows; offset to outside in world X)
    for col_ids, pressure_kpa, side in (
        (left_cols, case.left_wall, "left"),
        (right_cols, case.right_wall, "right"),
    ):
        if pressure_kpa == 0.0 or not col_ids:
            continue
        w = pressure_kpa * bay_spacing
        sign_x = +1.0 if side == "left" else -1.0
        if w < 0:
            sign_x = -sign_x
        visual = vlen * (abs(w) / max_w) if max_w > 0 else 0.0
        for mid in col_ids:
            cx, cy = _midpoint_of_pct_range(mid, 0.0, 100.0)
            lx = cx - sign_x * visual * OFFSET_FACTOR
            labels.append(LabelSpec(
                position=(lx, cy, 0.0),
                text=f"{abs(w):.2f} kN/m",
                category="wind",
            ))

    return labels


# --- Canopy wind ---------------------------------------------------------

def build_canopy_wind_labels(
    *, topology: FrameTopology, case, bay_spacing: float,
) -> list[LabelSpec]:
    """One "X.XX kN/m" label per active canopy wind load, offset outside the arrows."""
    if case is None:
        return []
    canopy_loads = getattr(case, "canopy_loads", []) or []
    if not canopy_loads:
        return []
    max_w = _wind_max_w(case, bay_spacing)
    if max_w < 1e-9:
        pressures = [abs(cl.pressure_kpa) * bay_spacing for cl in canopy_loads]
        max_w = max(pressures + [1e-9])
    vlen = _resolve_visual_length(topology)
    _LABEL_OFFSET = 1.6
    labels: list[LabelSpec] = []
    for cl in canopy_loads:
        if not topology.has_canopy(cl.side):
            continue
        mid = topology.canopy_member_ids[cl.side]
        w = cl.pressure_kpa * bay_spacing
        if abs(w) < 1e-9:
            continue
        m_member = topology.members[mid]
        a_node = topology.nodes[m_member.node_start]
        b_node = topology.nodes[m_member.node_end]
        cx = (a_node.x + b_node.x) / 2
        cy = (a_node.y + b_node.y) / 2
        vec = _perpendicular_member_vector(topology, mid, w, max_w, vlen)
        lx = cx - vec[0] * _LABEL_OFFSET
        ly = cy - vec[1] * _LABEL_OFFSET
        labels.append(LabelSpec(
            position=(lx, ly, 0.0),
            text=f"{abs(w):.2f} kN/m",
            category="wind",
        ))
    return labels


def build_canopy_wind_arrows(
    *, topology: FrameTopology, case, bay_spacing: float,
) -> list[ArrowSpec]:
    """Flat arrow list for canopy wind loads. Convenience wrapper."""
    arrows, _ = build_canopy_wind_arrows_grouped(
        topology=topology, case=case, bay_spacing=bay_spacing)
    return arrows


def build_canopy_wind_arrows_grouped(
    *, topology: FrameTopology, case, bay_spacing: float,
) -> tuple[list[ArrowSpec], list[list[list[ArrowSpec]]]]:
    """Build canopy wind arrows + per-member zone groups for baseline rendering.

    Normalises against the FULL wind-case maximum so canopy and main-frame
    arrow lengths are visually comparable.
    """
    if case is None:
        return [], []
    canopy_loads = getattr(case, "canopy_loads", []) or []
    if not canopy_loads:
        return [], []

    max_w = _wind_max_w(case, bay_spacing)
    if max_w < 1e-9:
        canopy_pressures = [abs(cl.pressure_kpa) * bay_spacing for cl in canopy_loads]
        max_w = max(canopy_pressures + [1e-9])
    vlen = _resolve_visual_length(topology)

    arrows: list[ArrowSpec] = []
    member_zone_groups: list[list[list[ArrowSpec]]] = []
    for cl in canopy_loads:
        if not topology.has_canopy(cl.side):
            continue
        mid = topology.canopy_member_ids[cl.side]
        w = cl.pressure_kpa * bay_spacing
        vec = _perpendicular_member_vector(topology, mid, w, max_w, vlen)

        m_member = topology.members[mid]
        a_node = topology.nodes[m_member.node_start]
        b_node = topology.nodes[m_member.node_end]
        start_corner = ArrowSpec(
            position=(a_node.x, a_node.y, 0.0), vector=vec,
            category="wind", label=f"canopy_wind_{cl.side}")
        end_corner = ArrowSpec(
            position=(b_node.x, b_node.y, 0.0), vector=vec,
            category="wind", label=f"canopy_wind_{cl.side}")

        grp: list[ArrowSpec] = [start_corner]
        arrows.append(start_corner)
        for x, y in _sample_member(topology, mid):
            a_spec = ArrowSpec(
                position=(x, y, 0.0), vector=vec,
                category="wind", label=f"canopy_wind_{cl.side}")
            grp.append(a_spec)
            arrows.append(a_spec)
        grp.append(end_corner)
        arrows.append(end_corner)
        member_zone_groups.append([grp])

    return arrows, member_zone_groups


# --- Earthquake ----------------------------------------------------------

def build_eq_arrows(
    *, topology: FrameTopology, eave_force_kn: float,
) -> list[ArrowSpec]:
    """Horizontal point loads at every eave node (positive = +X direction)."""
    if eave_force_kn == 0.0:
        return []
    vlen = _resolve_visual_length(topology)
    sign_x = +1.0 if eave_force_kn >= 0 else -1.0
    return [
        ArrowSpec(
            position=(n.x, n.y, 0.0),
            vector=(sign_x * vlen, 0.0, 0.0),
            category="earthquake",
            label=f"eq_node_{n.id}",
        )
        for n in topology.get_eave_nodes()
    ]


def build_eq_labels(
    *, topology: FrameTopology, eave_force_kn: float,
) -> list[LabelSpec]:
    """One "X.X kN" label per eave node for the earthquake point loads."""
    if eave_force_kn == 0.0:
        return []
    vlen = _resolve_visual_length(topology)
    sign_x = +1.0 if eave_force_kn >= 0 else -1.0
    txt = f"{abs(eave_force_kn):.1f} kN"
    return [
        LabelSpec(
            position=(n.x - sign_x * vlen * 1.35, n.y, 0.0),
            text=txt,
            category="earthquake",
        )
        for n in topology.get_eave_nodes()
    ]


# --- Crane ---------------------------------------------------------------

def build_crane_arrows(
    *, topology: FrameTopology, crane, case_name: str,
) -> list[ArrowSpec]:
    """Vertical point loads at crane bracket nodes for cases Gc, Qc."""
    if crane is None:
        return []
    if case_name == "Gc":
        loads = (crane.dead_left, crane.dead_right)
    elif case_name == "Qc":
        loads = (crane.live_left, crane.live_right)
    else:
        return []
    return [
        ArrowSpec(
            position=(node.x, node.y, 0.0),
            vector=(0.0, -visual, 0.0),  # gravity load = tip down
            category="crane",
            label=f"crane_{side}",
        )
        for side, _load, node, visual in _iter_loaded_brackets(topology, crane, loads)
    ]


def build_crane_labels(
    *, topology: FrameTopology, crane, case_name: str,
) -> list[LabelSpec]:
    """One "X.X kN" label per crane bracket node for cases Gc, Qc."""
    if crane is None:
        return []
    if case_name == "Gc":
        loads = (crane.dead_left, crane.dead_right)
    elif case_name == "Qc":
        loads = (crane.live_left, crane.live_right)
    else:
        return []
    return [
        LabelSpec(
            position=(node.x, node.y + visual * 1.3, 0.0),
            text=f"{abs(load_kn):.1f} kN",
            category="crane",
        )
        for _side, load_kn, node, visual in _iter_loaded_brackets(topology, crane, loads)
    ]


def build_crane_transverse_arrows(
    *, topology: FrameTopology, crane, case_name: str,
) -> list[ArrowSpec]:
    """Horizontal point loads at crane bracket nodes for a transverse (Hc) case."""
    combo = _find_transverse_combo(crane, case_name)
    if combo is None:
        return []
    arrows: list[ArrowSpec] = []
    for side, load_kn, node, visual in _iter_loaded_brackets(
        topology, crane, (combo.left, combo.right)
    ):
        sign_x = +1.0 if load_kn >= 0 else -1.0
        arrows.append(ArrowSpec(
            position=(node.x, node.y, 0.0),
            vector=(sign_x * visual, 0.0, 0.0),
            category="crane",
            label=f"crane_h_{side}",
        ))
    return arrows


def build_crane_transverse_labels(
    *, topology: FrameTopology, crane, case_name: str,
) -> list[LabelSpec]:
    """One "X.X kN" label per loaded crane bracket for a transverse (Hc) case."""
    combo = _find_transverse_combo(crane, case_name)
    if combo is None:
        return []
    labels: list[LabelSpec] = []
    for _side, load_kn, node, visual in _iter_loaded_brackets(
        topology, crane, (combo.left, combo.right)
    ):
        sign_x = +1.0 if load_kn >= 0 else -1.0
        labels.append(LabelSpec(
            position=(node.x - sign_x * visual * 1.35, node.y, 0.0),
            text=f"{abs(load_kn):.1f} kN",
            category="crane",
        ))
    return labels
