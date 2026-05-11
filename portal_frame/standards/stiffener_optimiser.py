"""Stiffener layout optimiser — scoring + grid search.

Given a frame and a set of acceptable sections, find the lightest layout
that still passes ULS (CFS capacity) and SLS (apex deflection + eave drift).
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from typing import Callable, Iterator, Optional

from portal_frame.analysis.section_usage import compute_section_usage
from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver
from portal_frame.standards.cfs_check import check_all_members
from portal_frame.standards.serviceability import (
    check_apex_deflection, check_eave_drift,
)


@dataclass
class OptimiserInputs:
    """Everything `score_layout` needs to evaluate one candidate."""
    geometry: PortalFrameGeometry
    loads: LoadInput               # wind/EQ/crane live INSIDE LoadInput
    supports: SupportCondition
    column_section_name: str
    rafter_section_name: str
    section_library: dict
    L_col: float
    L_raf: float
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
    """Run the full pipeline for one candidate. Returns mass (kg) or None.

    Returns None if:
    - Any member fails ULS capacity check (FAIL or NO_DATA)
    - Any SLS deflection check fails
    - The solver raises an exception

    Returns total steel mass (kg) across all members if the design passes.
    """
    geom = copy.deepcopy(inputs.geometry)
    geom.column_stiffeners = column_layout
    geom.rafter_stiffeners = rafter_layout
    geom.mirror_columns = True
    geom.mirror_rafters = True

    col_sec = inputs.section_library.get(inputs.column_section_name)
    raf_sec = inputs.section_library.get(inputs.rafter_section_name)

    # If the named sections don't exist in the library we cannot proceed.
    if col_sec is None or raf_sec is None:
        return None

    topo = geom.to_topology_with_sections(
        inputs.column_section_name, inputs.rafter_section_name)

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
        return None

    out = solver.output
    if out is None or out.uls_envelope_curves is None:
        return None

    # ULS capacity checks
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

    # SLS deflection checks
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

    # Compute and return total steel mass
    usage = compute_section_usage(topo, inputs.section_library)
    return sum(u.mass_kg for u in usage.values())


def enumerate_candidates(
    *,
    member_length_m: float,
    section_names: list[str],
    max_segments: int,
    snap_m: float = 0.5,
    min_seg_m: float = 0.5,
) -> Iterator[StiffenerLayout]:
    """Yield candidate StiffenerLayouts for one member.

    Uniform 1-segment layout for each section, then mixed layouts up to
    max_segments. Segments shorter than min_seg_m are excluded. All-same-section
    multi-segment layouts are skipped (already emitted as uniform 1-segment).
    """
    if member_length_m <= 0 or not section_names:
        return

    # Uniform 1-segment layouts
    for name in section_names:
        yield StiffenerLayout(
            base_section=name,
            segments=[StiffenerSegment(member_length_m, name)],
        )

    if max_segments < 2:
        return

    def _split_lengths(n_segs: int) -> Iterator[list[float]]:
        def _rec(remaining: float, segs_left: int) -> Iterator[list[float]]:
            if segs_left == 1:
                if remaining + 1e-9 >= min_seg_m:
                    yield [remaining]
                return
            L = min_seg_m
            while L <= remaining - min_seg_m + 1e-9:
                for rest in _rec(remaining - L, segs_left - 1):
                    yield [L, *rest]
                L += snap_m
        yield from _rec(member_length_m, n_segs)

    def _section_tuples(n_segs: int) -> Iterator[tuple[str, ...]]:
        def _rec(prefix: tuple[str, ...]) -> Iterator[tuple[str, ...]]:
            if len(prefix) == n_segs:
                yield prefix
                return
            for n in section_names:
                yield from _rec(prefix + (n,))
        for combo in _rec(()):
            if len(set(combo)) > 1:  # skip all-same → already emitted as uniform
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


@dataclass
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
    """Grid-search column x rafter layouts, return the lightest passing pair.

    `progress(done, total)` is called after each candidate. Return False to cancel.
    Both None layouts (no stiffener) are included in the search.
    """
    geom = inputs.geometry
    L_col = geom.eave_height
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
