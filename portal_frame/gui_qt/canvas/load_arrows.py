"""Load arrow rendering for the Qt canvas.

Split into pure data-builders (ArrowSpec) and a PyVista renderer.

Sign convention: the CANVAS convention, NOT PyNite.
  positive w_kn  ->  arrow tip DOWN  (gravity loads)
  negative w_kn  ->  arrow tip UP    (uplift)
See CLAUDE.md "Canvas Load Arrow Sign Convention".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pyvista as pv
from pyvistaqt import QtInteractor

from portal_frame.models.geometry import FrameTopology


ARROW_ACTOR_PREFIX = "load_arrow_"
ARROW_LABEL_PREFIX = "load_label_"

_ARROW_SPACING_M = 0.5
_MAX_PER_MEMBER = 20
_ARROW_BBOX_FRACTION = 0.08
_ARROW_MIN_LEN_M = 0.4
_ARROW_MAX_LEN_M = 2.5
_ARROW_VISUAL_LEN_M = 0.8  # fallback for tests


@dataclass(frozen=True)
class ArrowSpec:
    position: tuple[float, float, float]
    vector:   tuple[float, float, float]
    category: Literal["dead", "live", "wind", "earthquake", "crane"]
    label:    str = ""


@dataclass(frozen=True)
class LabelSpec:
    position: tuple[float, float, float]  # world point for the label anchor
    text: str
    category: Literal["dead", "live", "wind", "earthquake", "crane"]


def _resolve_visual_length(topology: FrameTopology) -> float:
    if not topology.nodes:
        return _ARROW_VISUAL_LEN_M
    xs = [n.x for n in topology.nodes.values()]
    ys = [n.y for n in topology.nodes.values()]
    bbox = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    return max(_ARROW_MIN_LEN_M, min(_ARROW_MAX_LEN_M, bbox * _ARROW_BBOX_FRACTION))


def _rafter_member_ids(topology: FrameTopology) -> list[int]:
    return [
        mid for mid, m in topology.members.items()
        if getattr(m, "role", "").startswith("rafter")
    ]


def _column_member_ids(topology: FrameTopology) -> list[int]:
    return [
        mid for mid, m in topology.members.items()
        if getattr(m, "role", "").startswith("column")
    ]


def _sample_member(topology: FrameTopology, mid: int) -> list[tuple[float, float]]:
    m = topology.members[mid]
    a = topology.nodes[m.node_start]
    b = topology.nodes[m.node_end]
    dx, dy = b.x - a.x, b.y - a.y
    L = max((dx * dx + dy * dy) ** 0.5, 1e-9)
    n = max(2, min(_MAX_PER_MEMBER, int(L / _ARROW_SPACING_M) + 1))
    return [
        (a.x + dx * (i + 0.5) / n, a.y + dy * (i + 0.5) / n)
        for i in range(n)
    ]


def _scaled_vector(
    magnitude_kn_per_m: float,
    max_magnitude: float,
    visual_length_m: float = _ARROW_VISUAL_LEN_M,
) -> tuple[float, float, float]:
    """Canvas convention: positive w_kn = downward arrow (negative world-Y)."""
    if max_magnitude <= 0:
        return (0.0, 0.0, 0.0)
    visual = visual_length_m * (abs(magnitude_kn_per_m) / max_magnitude)
    sign_y = -1.0 if magnitude_kn_per_m >= 0 else +1.0
    return (0.0, sign_y * visual, 0.0)


def _perpendicular_member_vector(
    topology: FrameTopology,
    mid: int,
    magnitude_kpa_x_bay: float,   # signed kN/m
    max_magnitude: float,
    visual_length_m: float,
) -> tuple[float, float, float]:
    """Vector perpendicular to a member, scaled by load magnitude.

    Sign convention (matches CLAUDE.md "Canvas Load Arrow Sign Convention"):
    - positive magnitude → vector points INWARD (force pushing into surface)
    - negative magnitude → vector points OUTWARD (force pulling away from surface)
    For rafters, outward always has positive Y component (away from ground).
    """
    if max_magnitude <= 0:
        return (0.0, 0.0, 0.0)
    m = topology.members[mid]
    a = topology.nodes[m.node_start]
    b = topology.nodes[m.node_end]
    dx, dy = b.x - a.x, b.y - a.y
    L = (dx * dx + dy * dy) ** 0.5
    if L < 1e-9:
        return (0.0, 0.0, 0.0)
    # CCW perpendicular to the member direction.
    nx, ny = -dy / L, dx / L
    # Force "outward" to have positive Y so both rafters get the same convention.
    if ny < 0:
        nx, ny = -nx, -ny
    # Outward = (nx, ny); inward = (-nx, -ny).
    # Positive pressure → inward (canvas convention: arrow goes from outside to surface).
    sign = -1.0 if magnitude_kpa_x_bay >= 0 else +1.0
    visual = visual_length_m * (abs(magnitude_kpa_x_bay) / max_magnitude)
    return (sign * nx * visual, sign * ny * visual, 0.0)


def build_gravity_arrows(
    *,
    topology: FrameTopology,
    dead_load_roof: float,
    dead_load_wall: float,
    live_load_roof: float,
    bay_spacing: float,
    case_name: str,
) -> list[ArrowSpec]:
    """Build arrows for case G or Q. Returns [] for any other case name."""
    if case_name not in ("G", "Q"):
        return []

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

    if roof_w != 0.0:
        for mid in _rafter_member_ids(topology):
            for x, y in _sample_member(topology, mid):
                arrows.append(ArrowSpec(
                    position=(x, y, 0.0),
                    vector=_scaled_vector(roof_w, max_w, vlen),
                    category=cat,
                ))
    if wall_w != 0.0:
        for mid in _column_member_ids(topology):
            for x, y in _sample_member(topology, mid):
                arrows.append(ArrowSpec(
                    position=(x, y, 0.0),
                    vector=_scaled_vector(wall_w, max_w, vlen),
                    category=cat,
                ))
    return arrows


def build_gravity_arrows_grouped(
    *,
    topology: FrameTopology,
    dead_load_roof: float,
    dead_load_wall: float,
    live_load_roof: float,
    bay_spacing: float,
    case_name: str,
) -> tuple[list[ArrowSpec], list[list[list[ArrowSpec]]]]:
    """Like build_gravity_arrows but also returns per-member zone groups for baselines.

    Returns (arrows, member_zone_groups) where member_zone_groups is a list with one
    entry per member, each entry being a list of zone groups (gravity has one zone per
    member so inner list always has one element).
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


def _split_rafter_by_pct(
    topology: FrameTopology, mid: int, start_pct: float, end_pct: float,
) -> list[tuple[float, float]]:
    m = topology.members[mid]
    a = topology.nodes[m.node_start]
    b = topology.nodes[m.node_end]
    dx, dy = b.x - a.x, b.y - a.y
    L = max((dx * dx + dy * dy) ** 0.5, 1e-9)
    seg_len = L * (end_pct - start_pct) / 100.0
    n = max(2, min(_MAX_PER_MEMBER, int(seg_len / _ARROW_SPACING_M) + 1))
    pts: list[tuple[float, float]] = []
    for i in range(n):
        t = (start_pct + (end_pct - start_pct) * (i + 0.5) / n) / 100.0
        pts.append((a.x + dx * t, a.y + dy * t))
    return pts


def _rafter_split_by_side(topology: FrameTopology) -> tuple[list[int], list[int]]:
    """Return (left_rafter_ids, right_rafter_ids) by midpoint x vs apex x."""
    apex_node = max(topology.nodes.values(), key=lambda n: n.y)
    apex_x = apex_node.x
    left: list[int] = []
    right: list[int] = []
    for mid in _rafter_member_ids(topology):
        m = topology.members[mid]
        a = topology.nodes[m.node_start]
        b = topology.nodes[m.node_end]
        mid_x = 0.5 * (a.x + b.x)
        (left if mid_x < apex_x else right).append(mid)
    return left, right


def _column_split_by_side(topology: FrameTopology) -> tuple[list[int], list[int]]:
    columns = _column_member_ids(topology)
    if not columns:
        return [], []
    xs = [topology.nodes[topology.members[m].node_start].x for m in columns]
    min_x = min(xs)
    left = [m for m in columns
            if topology.nodes[topology.members[m].node_start].x == min_x]
    right = [m for m in columns if m not in left]
    return left, right


def build_wind_arrows(
    *, topology: FrameTopology, case, bay_spacing: float,
) -> list[ArrowSpec]:
    """Build wind arrows for a single WindCase. Returns [] if case is None."""
    if case is None:
        return []
    arrows: list[ArrowSpec] = []

    pressures = [
        abs(case.left_wall), abs(case.right_wall),
        abs(case.left_rafter), abs(case.right_rafter),
    ]
    for z in case.left_rafter_zones + case.right_rafter_zones:
        pressures.append(abs(z.pressure))
    max_p = max(pressures + [1e-9])
    max_w = max_p * bay_spacing
    vlen = _resolve_visual_length(topology)

    left_rafters, right_rafters = _rafter_split_by_side(topology)
    left_cols, right_cols = _column_split_by_side(topology)

    def _add_rafter_zone_arrows(rafter_ids, zones, side):
        for zone in zones:
            w = zone.pressure * bay_spacing
            for mid in rafter_ids:
                vec = _perpendicular_member_vector(topology, mid, w, max_w, vlen)
                for x, y in _split_rafter_by_pct(topology, mid, zone.start_pct, zone.end_pct):
                    arrows.append(ArrowSpec(
                        position=(x, y, 0.0),
                        vector=vec,
                        category="wind",
                        label=f"{side}_rafter_m{mid}",
                    ))

    def _add_rafter_uniform_arrows(rafter_ids, pressure_kpa, side):
        if pressure_kpa == 0.0:
            return
        w = pressure_kpa * bay_spacing
        for mid in rafter_ids:
            vec = _perpendicular_member_vector(topology, mid, w, max_w, vlen)
            for x, y in _sample_member(topology, mid):
                arrows.append(ArrowSpec(
                    position=(x, y, 0.0),
                    vector=vec,
                    category="wind",
                    label=f"{side}_rafter_m{mid}",
                ))

    def _add_wall_arrows(col_ids, pressure_kpa, side):
        if pressure_kpa == 0.0 or not col_ids:
            return
        w = pressure_kpa * bay_spacing
        sign_x = +1.0 if side == "left" else -1.0
        if w < 0:
            sign_x = -sign_x
        visual = vlen * (abs(w) / max_w) if max_w > 0 else 0.0
        for mid in col_ids:
            for x, y in _sample_member(topology, mid):
                arrows.append(ArrowSpec(
                    position=(x, y, 0.0),
                    vector=(sign_x * visual, 0.0, 0.0),
                    category="wind",
                    label=f"{side}_wall_m{mid}",
                ))

    if case.left_rafter_zones:
        _add_rafter_zone_arrows(left_rafters, case.left_rafter_zones, "left")
    else:
        _add_rafter_uniform_arrows(left_rafters, case.left_rafter, "left")
    if case.right_rafter_zones:
        _add_rafter_zone_arrows(right_rafters, case.right_rafter_zones, "right")
    else:
        _add_rafter_uniform_arrows(right_rafters, case.right_rafter, "right")

    _add_wall_arrows(left_cols, case.left_wall, "left")
    _add_wall_arrows(right_cols, case.right_wall, "right")

    return arrows


def build_wind_arrows_grouped(
    *, topology: FrameTopology, case, bay_spacing: float,
) -> tuple[list[ArrowSpec], list[list[list[ArrowSpec]]]]:
    """Like build_wind_arrows but returns (arrows, member_zone_groups) for baselines.

    member_zone_groups: one entry per member, each entry is a list of zone groups
    ordered along the member (start → end). Multi-zone rafters have multiple zone
    groups per member; uniform rafters and wall columns have one zone per member.
    This structure allows render_baselines to draw a connected staircase per member.
    """
    if case is None:
        return [], []

    pressures = [
        abs(case.left_wall), abs(case.right_wall),
        abs(case.left_rafter), abs(case.right_rafter),
    ]
    for z in case.left_rafter_zones + case.right_rafter_zones:
        pressures.append(abs(z.pressure))
    max_p = max(pressures + [1e-9])
    max_w = max_p * bay_spacing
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


def build_eq_arrows(
    *, topology: FrameTopology, eave_force_kn: float,
) -> list[ArrowSpec]:
    """Horizontal point loads at every eave node (positive = +X direction)."""
    if eave_force_kn == 0.0:
        return []
    eave_nodes = topology.get_eave_nodes()
    vlen = _resolve_visual_length(topology)
    arrows: list[ArrowSpec] = []
    for n in eave_nodes:
        sign_x = +1.0 if eave_force_kn >= 0 else -1.0
        arrows.append(ArrowSpec(
            position=(n.x, n.y, 0.0),
            vector=(sign_x * vlen, 0.0, 0.0),
            category="earthquake",
            label=f"eq_node_{n.id}",
        ))
    return arrows


def _find_crane_bracket_nodes(
    topology: FrameTopology, rail_height: float,
) -> dict[str, int]:
    """Detect bracket node IDs geometrically.

    Brackets are nodes at y==rail_height on a column line (vertical member).
    Returns {} if no nodes match.
    """
    if rail_height <= 0:
        return {}
    col_xs: set[float] = set()
    for m in topology.members.values():
        a = topology.nodes[m.node_start]
        b = topology.nodes[m.node_end]
        if abs(a.x - b.x) < 1e-6 and abs(a.y - b.y) >= 1e-6:
            col_xs.add(round(a.x, 6))
    if not col_xs:
        return {}
    candidates = [
        n for n in topology.nodes.values()
        if abs(n.y - rail_height) < 1e-6 and round(n.x, 6) in col_xs
    ]
    if not candidates:
        return {}
    min_x = min(c.x for c in candidates)
    max_x = max(c.x for c in candidates)
    out: dict[str, int] = {}
    for n in candidates:
        if abs(n.x - min_x) < 1e-6:
            out["left"] = n.id
        elif abs(n.x - max_x) < 1e-6:
            out["right"] = n.id
    return out


def build_crane_arrows(
    *, topology: FrameTopology, crane, case_name: str,
) -> list[ArrowSpec]:
    """Vertical point loads at crane bracket nodes for cases Gc, Qc."""
    if crane is None:
        return []
    brackets = _find_crane_bracket_nodes(topology, crane.rail_height)
    if not brackets:
        return []
    if case_name == "Gc":
        loads = (crane.dead_left, crane.dead_right)
    elif case_name == "Qc":
        loads = (crane.live_left, crane.live_right)
    else:
        return []
    max_l = max(abs(loads[0]), abs(loads[1]), 1e-9)
    vlen = _resolve_visual_length(topology)
    arrows: list[ArrowSpec] = []
    for side, load_kn in zip(("left", "right"), loads):
        if load_kn == 0.0:
            continue
        nid = brackets.get(side)
        if nid is None:
            continue
        n = topology.nodes[nid]
        visual = vlen * (abs(load_kn) / max_l)
        arrows.append(ArrowSpec(
            position=(n.x, n.y, 0.0),
            vector=(0.0, -visual, 0.0),  # gravity load = tip down
            category="crane",
            label=f"crane_{side}",
        ))
    return arrows


# Fixed world dimensions (metres) for all arrows regardless of length.
# These stay constant so short and long arrows have the same visual weight.
_TIP_LEN_ABS = 0.25    # arrowhead length in world-m
_TIP_RAD_ABS = 0.08    # arrowhead radius in world-m
_SHAFT_RAD_ABS = 0.025  # shaft radius in world-m


def render_arrows(
    plotter: QtInteractor,
    arrows: list[ArrowSpec],
    *,
    colors: dict[str, str] | None = None,
) -> list[str]:
    """Add one PyVista arrow actor per ArrowSpec. Returns actor names.

    Tip lands AT a.position; shaft extends in the opposite direction.
    Shaft radius and arrowhead size are absolute world constants so all
    arrows have the same visual weight regardless of their length.
    """
    if not arrows:
        return []
    from portal_frame.gui_qt.theme import LOAD_ARROW_COLORS
    palette = dict(LOAD_ARROW_COLORS)
    if colors:
        palette.update(colors)

    names: list[str] = []
    for i, a in enumerate(arrows):
        vx, vy, vz = a.vector
        mag = (vx * vx + vy * vy + vz * vz) ** 0.5
        if mag < 1e-9:
            continue
        # Place tail so the tip lands exactly at a.position.
        # pv.Arrow: start=tail, tip in +direction * scale.
        start = (a.position[0] - vx, a.position[1] - vy, a.position[2] - vz)
        # Express absolute tip/shaft sizes as fractions of arrow length so
        # they stay constant in world space regardless of how long the arrow is.
        tip_len_frac = min(_TIP_LEN_ABS / mag, 0.5)   # cap at 50% of total length
        tip_rad_frac = _TIP_RAD_ABS / mag
        shaft_rad_frac = _SHAFT_RAD_ABS / mag
        glyph = pv.Arrow(
            start=start,
            direction=(vx, vy, vz),
            tip_length=tip_len_frac,
            tip_radius=tip_rad_frac,
            shaft_radius=shaft_rad_frac,
            scale=mag,
        )
        name = f"{ARROW_ACTOR_PREFIX}{a.category}_{i}"
        plotter.add_mesh(
            glyph,
            color=palette.get(a.category, "#cccccc"),
            lighting=False,
            name=name,
            reset_camera=False,
            render=False,
        )
        names.append(name)
    return names


def clear_arrows(plotter: QtInteractor, names: list[str]) -> None:
    for n in names:
        plotter.remove_actor(n, render=False)


BASELINE_ACTOR_PREFIX = "load_baseline_"


def render_baselines(
    plotter: QtInteractor,
    member_zone_groups: list[list[list[ArrowSpec]]],
) -> list[str]:
    """Render a staircase baseline per member.

    `member_zone_groups` is a list with one entry per member. Each entry is an
    ordered list of zone groups (start → end along the member). Zones within
    the same member are merged into a single continuous staircase polyline:
    at zone transitions a step connector joins the end of one zone's baseline
    to the start of the next zone's baseline, creating the UDL-block outline
    that the Tk canvas shows.
    """
    import numpy as np
    from portal_frame.gui_qt.theme import COLORS
    color = COLORS["frame_load"]
    names: list[str] = []

    for mi, member_zones in enumerate(member_zone_groups):
        # Build one staircase polyline through all zone tails for this member.
        pts: list[tuple[float, float, float]] = []
        for zone_arrows in member_zones:
            zone_tails = [
                (a.position[0] - a.vector[0],
                 a.position[1] - a.vector[1],
                 a.position[2] - a.vector[2])
                for a in zone_arrows
            ]
            if not zone_tails:
                continue
            if pts:
                # Step connector: duplicate the first tail of this zone to
                # bridge from the previous zone's last tail.  This creates the
                # vertical step at zone pressure transitions.
                pts.append(zone_tails[0])
            pts.extend(zone_tails)

        if len(pts) < 2:
            continue

        tails = np.array(pts, dtype=float)
        n = len(tails)
        lines = np.empty((n - 1) * 3, dtype=int)
        for k in range(n - 1):
            lines[k * 3]     = 2
            lines[k * 3 + 1] = k
            lines[k * 3 + 2] = k + 1
        mesh = pv.PolyData(tails)
        mesh.lines = lines
        name = f"{BASELINE_ACTOR_PREFIX}{mi}"
        # Render as a tube so the baseline has the same world-space thickness
        # as the arrow shafts, eliminating node-like caps at arrow tails.
        try:
            tube = mesh.tube(radius=_SHAFT_RAD_ABS)
            plotter.add_mesh(
                tube,
                color=color,
                lighting=False,
                name=name,
                reset_camera=False,
                render=False,
            )
        except Exception:
            # Fallback for degenerate polylines (e.g. only 2 coincident points).
            plotter.add_mesh(
                mesh,
                color=color,
                line_width=1.5,
                lighting=False,
                name=name,
                reset_camera=False,
                render=False,
            )
        names.append(name)

    return names


def clear_baselines(plotter: QtInteractor, names: list[str]) -> None:
    for n in names:
        plotter.remove_actor(n, render=False)


def render_arrow_labels(
    plotter: QtInteractor,
    labels: list[LabelSpec],
    *,
    colors: dict[str, str] | None = None,
) -> list[str]:
    """Add one text label actor per LabelSpec. Returns actor names."""
    if not labels:
        return []
    from portal_frame.gui_qt.theme import LOAD_ARROW_COLORS
    palette = dict(LOAD_ARROW_COLORS)
    if colors:
        palette.update(colors)

    names: list[str] = []
    for i, lb in enumerate(labels):
        pt = pv.PolyData([list(lb.position)])
        name = f"{ARROW_LABEL_PREFIX}{lb.category}_{i}"
        plotter.add_point_labels(
            pt,
            [lb.text],
            font_size=12,
            text_color=palette.get(lb.category, "#cccccc"),
            point_color=palette.get(lb.category, "#cccccc"),
            point_size=1,
            render_points_as_spheres=False,
            name=name,
            reset_camera=False,
            render=False,
            always_visible=True,
        )
        names.append(name)
    return names


def clear_arrow_labels(plotter: QtInteractor, names: list[str]) -> None:
    for n in names:
        plotter.remove_actor(n, render=False)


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

    return labels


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

    pressures = [
        abs(case.left_wall), abs(case.right_wall),
        abs(case.left_rafter), abs(case.right_rafter),
    ]
    for z in case.left_rafter_zones + case.right_rafter_zones:
        pressures.append(abs(z.pressure))
    max_p = max(pressures + [1e-9])
    max_w = max_p * bay_spacing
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
