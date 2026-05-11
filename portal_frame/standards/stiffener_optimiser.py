"""Stiffener layout optimiser — scoring + grid search.

Given a frame and a set of acceptable sections, find the lightest layout
that still passes ULS (CFS capacity) and SLS (apex deflection + eave drift).
"""

from __future__ import annotations

import copy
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
