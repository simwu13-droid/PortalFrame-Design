"""Geometry, scale, and lookup helpers shared by the load-arrow modules.

Pure data layer for ``load_arrows`` — the ``ArrowSpec`` / ``LabelSpec``
dataclasses, the user-controlled length scale, member-sampling and vector
maths, and the crane/wind lookup helpers. No PyVista, no domain builders.

Sign convention: the CANVAS convention, NOT PyNite.
  positive w_kn  ->  arrow tip DOWN  (gravity loads)
  negative w_kn  ->  arrow tip UP    (uplift)
See CLAUDE.md "Canvas Load Arrow Sign Convention".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from portal_frame.models.geometry import FrameTopology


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


# User-controlled load-arrow length multiplier (the `l` + scroll shortcut).
# Applied on top of the auto-fitted base length by _resolve_visual_length, so
# every arrow / label / baseline builder picks it up from one place.
_load_scale: float = 1.0


def set_load_scale(scale: float) -> None:
    """Set the global load-arrow length multiplier (clamped to a sane range)."""
    global _load_scale
    _load_scale = max(0.1, min(10.0, scale))


def _resolve_visual_length(topology: FrameTopology) -> float:
    if not topology.nodes:
        return _ARROW_VISUAL_LEN_M * _load_scale
    xs = [n.x for n in topology.nodes.values()]
    ys = [n.y for n in topology.nodes.values()]
    bbox = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    base = max(_ARROW_MIN_LEN_M, min(_ARROW_MAX_LEN_M, bbox * _ARROW_BBOX_FRACTION))
    return base * _load_scale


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


def _canopy_member_ids(topology: FrameTopology) -> list[int]:
    return [
        mid for mid, m in topology.members.items()
        if getattr(m, "role", "") == "canopy"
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
    magnitude_kn_per_m: float,   # signed kN/m (pressure already x bay)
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
    sign = -1.0 if magnitude_kn_per_m >= 0 else +1.0
    visual = visual_length_m * (abs(magnitude_kn_per_m) / max_magnitude)
    return (sign * nx * visual, sign * ny * visual, 0.0)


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


def _wind_max_w(case, bay_spacing: float) -> float:
    """Largest |pressure| x bay across all wind surfaces — the scale denominator."""
    pressures = [
        abs(case.left_wall), abs(case.right_wall),
        abs(case.left_rafter), abs(case.right_rafter),
    ]
    for z in case.left_rafter_zones + case.right_rafter_zones:
        pressures.append(abs(z.pressure))
    return max(pressures + [1e-9]) * bay_spacing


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


def _find_transverse_combo(crane, case_name: str):
    """Return the CraneTransverseCombo matching case_name, or None."""
    if crane is None:
        return None
    for combo in list(crane.transverse_uls) + list(crane.transverse_sls):
        if combo.name == case_name:
            return combo
    return None


def _iter_loaded_brackets(topology: FrameTopology, crane, loads):
    """Yield ``(side, load_kn, node, visual_len)`` per loaded crane bracket.

    ``loads`` is ``(left_kN, right_kN)``. Zero loads and missing brackets are
    skipped. ``visual_len`` scales the side's load against the larger of the
    pair so the heavier bracket draws at the full auto-fitted arrow length.
    Shared by every crane arrow / label builder.
    """
    if crane is None:
        return
    brackets = _find_crane_bracket_nodes(topology, crane.rail_height)
    if not brackets:
        return
    max_l = max(abs(loads[0]), abs(loads[1]), 1e-9)
    vlen = _resolve_visual_length(topology)
    for side, load_kn in zip(("left", "right"), loads):
        if load_kn == 0.0:
            continue
        nid = brackets.get(side)
        if nid is None:
            continue
        node = topology.nodes[nid]
        yield side, load_kn, node, vlen * (abs(load_kn) / max_l)
