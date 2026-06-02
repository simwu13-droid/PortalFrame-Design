"""Serviceability Limit State (SLS) deflection checks.

Two metrics are supported:

1. **Apex vertical deflection (`apex_dy`)** — the worst |dy| at the ridge
   node, compared against a user-supplied `span/X` limit (typically
   `L/180` for wind and `L/360` for earthquake per NZ practice).

2. **Eave horizontal drift (`drift`)** — the worst |dx| at an eave node
   (top of a column), compared against an `h/X` limit (typically `h/150`
   for wind and `h/300` for earthquake).

Each metric is split into two categories (`wind` / `eq`) by scanning
the combo description substring — an `E+` or `E-` in the description
classifies the combo as earthquake, anything else is wind (or gravity,
bucketed with wind because that's the stricter daily limit).

Rafter midspan, minor-axis deflections, and relative drift between
columns are intentionally out of scope.
"""

import math

from portal_frame.analysis.results import CaseResult, SLSCheck
from portal_frame.models.geometry import FrameTopology


_MAX_REPORTED_RATIO = 9999   # cap for actual_ratio when deflection ~0


def _apex_node_id(topology: FrameTopology) -> int:
    """Highest-y node in the topology. Works for gable, mono, and crane."""
    return max(topology.nodes.values(), key=lambda n: n.y).id


def _eave_node_ids(topology: FrameTopology) -> list[int]:
    """Node IDs at the top of each column (= eave level).

    Uses the existing `get_eave_nodes()` helper which identifies nodes
    connected to both a column member and a rafter member — the natural
    definition of an eave regardless of crane brackets or other
    sub-members.
    """
    return [n.id for n in topology.get_eave_nodes()]


def _topology_span_m(topology: FrameTopology) -> float:
    """Total node x-extent of the topology (max x − min x).

    Used as the source of truth for SLS span/X ratios so the check can
    never get out of sync with the FEM model. For the current gable,
    mono, and crane topologies this equals the engineering clear span
    because no nodes lie outside the column lines. If that assumption
    is ever broken (e.g. cantilever, offset support), revisit this.
    """
    xs = [n.x for n in topology.nodes.values()]
    return max(xs) - min(xs)


def _classify(description: str) -> str:
    """Classify an SLS combo by description substring.

    'E+' or 'E-' in the description -> 'eq'
    Anything else (G, G+0.7Q, G+W*(s), W*(s) wind only) -> 'wind'
    """
    if "E+" in description or "E-" in description:
        return "eq"
    return "wind"


def _actual_ratio(ref_length_mm: float, deflection_mm: float) -> int:
    """The 'X' such that ref_length / X == |deflection|. Capped at 9999.

    i.e. if a 12m span deflected 40mm, the actual ratio is 300 (L/300).
    """
    abs_def = abs(deflection_mm)
    if abs_def < 1e-6 or ref_length_mm <= 0:
        return _MAX_REPORTED_RATIO
    ratio = ref_length_mm / abs_def
    return int(round(min(ratio, _MAX_REPORTED_RATIO)))


def _build_check(
    metric: str,
    category: str,
    deflection_mm: float,
    ratio: int,
    ref_length_m: float,
    ref_symbol: str,
    combo_name: str,
    node_id: int = 0,
    anchor_xyz: tuple | None = None,
) -> SLSCheck:
    ref_length_mm = ref_length_m * 1000.0
    limit_mm = ref_length_mm / ratio
    util = abs(deflection_mm) / limit_mm if limit_mm > 0 else 0.0
    return SLSCheck(
        metric=metric,
        category=category,
        deflection_mm=deflection_mm,
        limit_mm=limit_mm,
        ratio=ratio,
        actual_ratio=_actual_ratio(ref_length_mm, deflection_mm),
        util=util,
        status="PASS" if util <= 1.0 else "FAIL",
        controlling_combo=combo_name,
        reference_length_m=ref_length_m,
        reference_symbol=ref_symbol,
        node_id=node_id,
        anchor_xyz=anchor_xyz,
    )


def _worst_per_category(
    combo_results: dict[str, CaseResult],
    combo_descriptions: dict[str, str],
    extract: callable,   # takes CaseResult -> float | None (signed deflection)
) -> dict[str, tuple[float, str]]:
    """Walk SLS combos, apply `extract` to each, and return
    `{category: (worst_signed_deflection, combo_name)}`.

    Combos that don't contribute (extract returns None) are skipped.
    """
    worst: dict[str, tuple[float, str]] = {}
    for cname, cr in combo_results.items():
        if not cname.startswith("SLS"):
            continue
        val = extract(cr)
        if val is None:
            continue
        cat = _classify(combo_descriptions.get(cname, cname))
        if cat not in worst or abs(val) > abs(worst[cat][0]):
            worst[cat] = (val, cname)
    return worst


def _dead_only_combo(
    combo_results: dict[str, CaseResult],
    combo_descriptions: dict[str, str],
) -> tuple[str, CaseResult] | None:
    """Find the SLS combo whose description is exactly 'G' (dead only).

    Returns (name, case_result) or None if no such combo exists.
    """
    for name, cr in combo_results.items():
        if not name.startswith("SLS"):
            continue
        if combo_descriptions.get(name, "").strip() == "G":
            return name, cr
    return None


def _rafter_worst_dy(topology: FrameTopology, cr: CaseResult):
    """Find the worst signed global vertical deflection along all rafter members.

    Walks the per-member stations (in member-local coords) and rotates each
    into world coords, taking the worst |Δy_global|. This makes the check
    correct for mono-pitch frames where the highest topology NODE (the right
    column top) has near-zero vertical deflection but the rafter mid-span
    sags significantly.

    Falls back to the apex node's dy when no station data is available
    (older fixtures / tests that only populate `cr.deflections`).

    Rotation matches the convention in gui_qt/canvas/deflection.py:
        ΔworldY = uy * dx_local - ux * dy_local   (Y-up world coords)

    Returns ``(signed_dy_mm, anchor_xyz, node_id)`` or ``None`` when neither
    station data nor a node deflection is available.
    """
    best_dy: float = 0.0
    best_xyz: tuple | None = None

    for mid, member in topology.members.items():
        if member.role != "rafter":
            continue
        mr = cr.members.get(mid)
        if mr is None or not mr.stations:
            continue
        n_start = topology.nodes[member.node_start]
        n_end = topology.nodes[member.node_end]
        dx_m = n_end.x - n_start.x
        dy_m = n_end.y - n_start.y
        L = math.hypot(dx_m, dy_m)
        if L <= 1e-6:
            continue
        ux, uy = dx_m / L, dy_m / L
        for stn in mr.stations:
            global_dy = uy * stn.dx_local - ux * stn.dy_local
            if abs(global_dy) > abs(best_dy):
                best_dy = global_dy
                t = stn.position / L
                best_xyz = (n_start.x + dx_m * t,
                            n_start.y + dy_m * t,
                            0.0)

    if best_xyz is not None:
        return best_dy, best_xyz, 0

    # Fallback to apex node (legacy behaviour — no station data).
    apex_id = _apex_node_id(topology)
    if apex_id not in cr.deflections:
        return None
    apex_node = topology.nodes[apex_id]
    return (cr.deflections[apex_id].dy,
            (apex_node.x, apex_node.y, 0.0),
            apex_id)


def check_apex_deflection(
    topology: FrameTopology,
    combo_results: dict[str, CaseResult],
    combo_descriptions: dict[str, str],
    limit_ratio_wind: int,
    limit_ratio_eq: int,
    limit_ratio_dead: int = 0,
) -> list[SLSCheck]:
    """Maximum rafter vertical deflection check.

    Scans every station on every rafter member and finds the worst signed
    global vertical deflection — the canvas badge then anchors at that
    world location (typically mid-rafter for mono, near the apex for gable).

    Returns up to 3 SLSCheck entries — one per category that has matching combos:

    - wind: worst across SLS combos classified as wind/gravity (includes G, G+0.7Q).
    - eq:   worst across SLS combos with E+/E- in description.
    - dead: dy from the SLS combo whose description is exactly 'G'.
            Skipped if limit_ratio_dead <= 0.
    """
    span_m = _topology_span_m(topology)

    # Per-category: worst (signed_dy, combo_name, anchor_xyz, node_id).
    worst: dict[str, tuple] = {}
    for cname, cr in combo_results.items():
        if not cname.startswith("SLS"):
            continue
        found = _rafter_worst_dy(topology, cr)
        if found is None:
            continue
        dy, xyz, nid = found
        cat = _classify(combo_descriptions.get(cname, cname))
        if cat not in worst or abs(dy) > abs(worst[cat][0]):
            worst[cat] = (dy, cname, xyz, nid)

    checks: list[SLSCheck] = []
    for cat in ("wind", "eq"):
        if cat not in worst:
            continue
        ratio = limit_ratio_wind if cat == "wind" else limit_ratio_eq
        if ratio <= 0:
            continue
        dy, combo_name, xyz, nid = worst[cat]
        checks.append(_build_check(
            metric="apex_dy",
            category=cat,
            deflection_mm=dy,
            ratio=ratio,
            ref_length_m=span_m,
            ref_symbol="L",
            combo_name=combo_name,
            node_id=nid,
            anchor_xyz=xyz,
        ))

    if limit_ratio_dead > 0:
        dead = _dead_only_combo(combo_results, combo_descriptions)
        if dead is not None:
            name, cr = dead
            found = _rafter_worst_dy(topology, cr)
            if found is not None:
                dy, xyz, nid = found
                checks.append(_build_check(
                    metric="apex_dy",
                    category="dead",
                    deflection_mm=dy,
                    ratio=limit_ratio_dead,
                    ref_length_m=span_m,
                    ref_symbol="L",
                    combo_name=name,
                    node_id=nid,
                    anchor_xyz=xyz,
                ))
    return checks


def check_eave_drift(
    topology: FrameTopology,
    combo_results: dict[str, CaseResult],
    combo_descriptions: dict[str, str],
    limit_ratio_wind: int,
    limit_ratio_eq: int,
    limit_ratio_eq_uls: int = 0,
    k_dm: float = 1.2,
) -> list[SLSCheck]:
    """Horizontal drift at every eave node, per category.

    Returns one SLSCheck per (eave_node, category) so the canvas can show
    a badge at each column top. Reference length is each node's own height
    above ground so mono-pitch (different column heights) is handled correctly.

    Categories:
    - wind:   worst |dx| for this node across SLS wind/gravity combos.
    - eq:     worst |dx| for this node across SLS EQ combos.
    - eq_uls: worst |dx| across ALL eave nodes for ULS EQ combos, scaled by
              k_dm (NZS 1170.5 Cl 7.2). Skipped if limit_ratio_eq_uls <= 0.
    """
    eave_ids = _eave_node_ids(topology)
    if not eave_ids:
        return []

    checks: list[SLSCheck] = []

    # Per-node SLS drift — one badge per eave column.
    for nid in eave_ids:
        node = topology.nodes[nid]
        eave_height_m = node.y
        if eave_height_m <= 0:
            continue

        def _extract(cr: CaseResult, _nid: int = nid) -> float | None:
            if _nid not in cr.deflections:
                return None
            return cr.deflections[_nid].dx

        worst_node = _worst_per_category(combo_results, combo_descriptions, _extract)

        for cat in ("wind", "eq"):
            if cat not in worst_node:
                continue
            ratio = limit_ratio_wind if cat == "wind" else limit_ratio_eq
            if ratio <= 0:
                continue
            dx, combo_name = worst_node[cat]
            checks.append(_build_check(
                metric="drift",
                category=cat,
                deflection_mm=dx,
                ratio=ratio,
                ref_length_m=eave_height_m,
                ref_symbol="h",
                combo_name=combo_name,
                node_id=nid,
            ))

    # eq_uls — worst across ALL eave nodes, ULS EQ combos scaled by k_dm.
    if limit_ratio_eq_uls > 0:
        eave_height_m = topology.nodes[eave_ids[0]].y
        worst_uls: tuple[float, str] | None = None
        for cname, cr in combo_results.items():
            if not cname.startswith("ULS"):
                continue
            desc = combo_descriptions.get(cname, "")
            if "E+" not in desc and "E-" not in desc:
                continue
            for nid in eave_ids:
                if nid not in cr.deflections:
                    continue
                dx = cr.deflections[nid].dx
                if worst_uls is None or abs(dx) > abs(worst_uls[0]):
                    worst_uls = (dx, cname)
        if worst_uls is not None:
            dx_uls, combo_uls = worst_uls
            checks.append(_build_check(
                metric="drift",
                category="eq_uls",
                deflection_mm=dx_uls * k_dm,
                ratio=limit_ratio_eq_uls,
                ref_length_m=eave_height_m,
                ref_symbol="h",
                combo_name=combo_uls,
                node_id=eave_ids[0],
            ))

    return checks


def check_canopy_tip_deflection(
    combo_results: dict,
    combo_descriptions: dict,
    topology: FrameTopology,
    side: str,
    ratio: int,
    is_eq: bool,
) -> SLSCheck:
    """SLS check: canopy tip vertical deflection vs projection / ratio.

    Parameters
    ----------
    combo_results:
        Dict of combo name -> CaseResult (all SLS and ULS combos).
    combo_descriptions:
        Dict of combo name -> human-readable description string.
    topology:
        The FrameTopology for this analysis (must have canopy on ``side``).
    side:
        ``"left"`` or ``"right"``.
    ratio:
        The X in P/X (e.g. 120 for P/120).
    is_eq:
        True to scan earthquake SLS combos (E+/E- in description),
        False to scan wind/gravity SLS combos.

    Returns a single SLSCheck with metric ``"canopy_tip_dy"``.
    """
    tip_nid = topology.canopy_tip_node_ids[side]
    canopy_mid = topology.canopy_member_ids[side]

    # Horizontal projection: distance from attach node to tip node
    tip_node = topology.nodes[tip_nid]
    mem = topology.members[canopy_mid]
    other_nid = mem.node_start if mem.node_end == tip_nid else mem.node_end
    attach_node = topology.nodes[other_nid]
    projection_m = abs(tip_node.x - attach_node.x)

    worst_dy = 0.0
    controlling = ""
    for cname, cr in combo_results.items():
        if not cname.startswith("SLS"):
            continue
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

    ref_length_mm = projection_m * 1000.0
    limit_mm = ref_length_mm / ratio if ratio > 0 else 0.0
    actual_ratio_val = _actual_ratio(ref_length_mm, worst_dy)
    util = abs(worst_dy) / limit_mm if limit_mm > 0 else 0.0
    status = "PASS" if util <= 1.0 else "FAIL"
    category = "eq" if is_eq else "wind"

    return SLSCheck(
        metric="canopy_tip_dy",
        category=category,
        deflection_mm=worst_dy,
        limit_mm=limit_mm,
        ratio=ratio,
        actual_ratio=actual_ratio_val,
        util=util,
        status=status,
        controlling_combo=controlling,
        reference_length_m=projection_m,
        reference_symbol="P",
        side=side,
    )
