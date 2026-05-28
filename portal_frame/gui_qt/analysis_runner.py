"""Minimal Qt-side analysis pipeline for the M2 vertical slice.

Two pure functions, no PySide6 imports:

- ``build_request`` composes an AnalysisRequest from primitive parameters
  (no ``app`` object). Used by the Qt Frame tab.
- ``run_pynite_analysis`` runs PyNiteSolver and returns AnalysisOutput.

The existing ``gui/analysis_runner.py`` takes a Tk ``app`` and reads
StringVars. Until orchestration is lifted (own milestone), M2 reaches
directly into the backend with the smallest possible surface.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from portal_frame.analysis.results import AnalysisOutput, MemberDesignCheck
from portal_frame.models.crane import CraneInputs
from portal_frame.models.geometry import CanopyConfig, PortalFrameGeometry
from portal_frame.models.loads import EarthquakeInputs, LoadInput
from portal_frame.models.sections import CFS_Section
from portal_frame.models.stiffeners import StiffenerLayout
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.standards.stiffener_optimiser import OptimiserInputs


def _compose_geometry(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    roof_pitch_2: float | None,
    bay_spacing: float,
    roof_type: str,
    crane: CraneInputs | None,
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
    canopy_left: CanopyConfig | None,
    canopy_right: CanopyConfig | None,
) -> PortalFrameGeometry:
    """Compose the PortalFrameGeometry shared by build_request and build_optimiser_inputs."""
    geometry = PortalFrameGeometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane_rail_height=crane.rail_height if crane is not None else None,
    )
    geometry.column_stiffeners = column_layout
    geometry.rafter_stiffeners = rafter_layout
    # Mono-pitch: left and right columns have different heights (eave vs ridge),
    # so the left-column layout cannot be mirrored to the right column.
    # Disable mirroring for mono so the right column stays at its base section.
    if roof_type == "mono" and column_layout is not None:
        geometry.mirror_columns = False
    if canopy_left is not None:
        geometry.canopy_left = canopy_left
    if canopy_right is not None:
        geometry.canopy_right = canopy_right
    return geometry


def build_request(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    bay_spacing: float,
    column_section_name: str,
    rafter_section_name: str,
    sections: dict[str, CFS_Section],
    roof_pitch_2: float | None = None,
    roof_type: str = "gable",
    supports: SupportCondition | None = None,
    load_input: LoadInput | None = None,
    dead_load_roof: float = 0.0,
    dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
    wind_cases: list | None = None,
    earthquake: EarthquakeInputs | None = None,
    crane: CraneInputs | None = None,
    column_layout: StiffenerLayout | None = None,
    rafter_layout: StiffenerLayout | None = None,
    canopy_left: CanopyConfig | None = None,
    canopy_right: CanopyConfig | None = None,
) -> AnalysisRequest:
    """Compose an AnalysisRequest from explicit primitive inputs.

    Raises KeyError if either section name is missing from sections dict.
    """
    col_sec = sections[column_section_name]
    raf_sec = sections[rafter_section_name]

    geometry = _compose_geometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
    topology = geometry.to_topology_with_sections(
        column_section_name, rafter_section_name
    )

    if load_input is None:
        load_input = LoadInput(
            dead_load_roof=dead_load_roof,
            dead_load_wall=dead_load_wall,
            live_load_roof=live_load_roof,
            wind_cases=list(wind_cases) if wind_cases else [],
            earthquake=earthquake,
            crane=crane,
        )

    return AnalysisRequest(
        topology=topology,
        column_section=col_sec,
        rafter_section=raf_sec,
        supports=supports or SupportCondition(),
        load_input=load_input,
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        bay_spacing=bay_spacing,
    )


def build_optimiser_inputs(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    bay_spacing: float,
    column_section_name: str,
    rafter_section_name: str,
    sections: dict[str, CFS_Section],
    roof_pitch_2: float | None = None,
    roof_type: str = "gable",
    supports: SupportCondition | None = None,
    dead_load_roof: float = 0.0,
    dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
    wind_cases: list | None = None,
    earthquake: EarthquakeInputs | None = None,
    crane: CraneInputs | None = None,
    column_layout: StiffenerLayout | None = None,
    rafter_layout: StiffenerLayout | None = None,
    canopy_left: CanopyConfig | None = None,
    canopy_right: CanopyConfig | None = None,
    sls_apex_ratio_wind: int = 180,
    sls_apex_ratio_eq: int = 360,
    sls_drift_ratio_wind: int = 150,
    sls_drift_ratio_eq: int = 300,
) -> OptimiserInputs:
    """Compose OptimiserInputs from explicit primitive inputs.

    Reuses build_request for load_input/supports composition and
    _compose_geometry for the geometry, so the optimiser sees exactly the
    same model as the main analysis path.

    Raises KeyError if either section name is missing from `sections`.
    L_col = eave_height, L_raf = 1.5 — mirrors the app.py design-check
    fallback because the Qt UI does not expose effective-length inputs.
    """
    req = build_request(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        bay_spacing=bay_spacing,
        column_section_name=column_section_name,
        rafter_section_name=rafter_section_name,
        sections=sections,
        roof_pitch_2=roof_pitch_2,
        roof_type=roof_type,
        supports=supports,
        dead_load_roof=dead_load_roof,
        dead_load_wall=dead_load_wall,
        live_load_roof=live_load_roof,
        wind_cases=wind_cases,
        earthquake=earthquake,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
    geometry = _compose_geometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
    return OptimiserInputs(
        geometry=geometry,
        loads=req.load_input,
        supports=req.supports,
        column_section_name=column_section_name,
        rafter_section_name=rafter_section_name,
        section_library=sections,
        L_col=eave_height,
        L_raf=1.5,
        sls_apex_ratio_wind=sls_apex_ratio_wind,
        sls_apex_ratio_eq=sls_apex_ratio_eq,
        sls_drift_ratio_wind=sls_drift_ratio_wind,
        sls_drift_ratio_eq=sls_drift_ratio_eq,
    )


def run_pynite_analysis(request: AnalysisRequest) -> AnalysisOutput:
    """Run PyNite on the request and return the populated AnalysisOutput."""
    # Imported lazily — pulling in PyNite (and its matplotlib dependency)
    # costs ~0.5 s, so it is kept off the app-startup path.
    from portal_frame.solvers.pynite_solver import PyNiteSolver

    solver = PyNiteSolver()
    solver.build_model(request)
    solver.solve()
    if solver.output is None:
        raise RuntimeError("PyNiteSolver produced no output after solve()")
    return solver.output


@dataclass
class LogicalMemberSummary:
    """One row in the right-rail design check: a logical role (Col L /
    Raf L / Raf R / Col R) aggregated from one-or-more sub-member checks.

    Drives the right-rail card and the M1..M4 badge on the canvas.
    M5+ sub-entries (is_sub=True) are compact child rows shown after
    their parent, one per physical sub-member when varies-along-beam is ON.
    """
    role_id: str                     # "M1" .. "M4" (parent) or "M5"+ (sub)
    role_label: str                  # "Col L", "Raf L", "Raf R", "Col R" / "seg N"
    worst_check: MemberDesignCheck | None
    sub_checks: list = field(default_factory=list)
    worst_util: float = 0.0
    status: str = "NO_DATA"          # "PASS" | "WARN" | "FAIL" | "NO_DATA"
    parent_role_id: str | None = None  # set on M5+ sub-entries
    is_sub: bool = False               # True for M5+ compact sub-rows


def _classify_util(util_combined: float, util_mv: float,
                   util_shear: float) -> tuple[float, str]:
    """Worst util across the three checks + status string."""
    worst = max(util_combined or 0.0, util_mv or 0.0, util_shear or 0.0)
    if worst > 1.0:
        return worst, "FAIL"
    if worst > 0.9:
        return worst, "WARN"
    return worst, "PASS"


def compute_member_aggregations(
    output: AnalysisOutput,
    x_mid_by_member: dict[int, float],
    apex_x: float,
    roof_type: str = "gable",
) -> list[LogicalMemberSummary]:
    """Collapse `output.design_checks` into 4 (or 3) logical roles.

    Args:
        output: AnalysisOutput from PyNite + cfs_check pipeline.
        x_mid_by_member: caller pre-computes member midpoint x for each
            member_id (the topology is available to the caller, not us).
        apex_x: the apex x-coordinate (used to split left/right).
        roof_type: "gable" or "mono". Mono hides M3 (Raf R has no
            independent right rafter).

    Returns 3 or 4 LogicalMemberSummary records. NEVER raises — a role
    with no matching sub-members returns status="NO_DATA".
    """
    checks = list(output.design_checks or [])

    def _is_col(c: MemberDesignCheck) -> bool:
        return (c.member_role or "").startswith("col")

    def _is_raf(c: MemberDesignCheck) -> bool:
        return (c.member_role or "").startswith("raf")

    def _side(c: MemberDesignCheck) -> str:
        # Tie at apex (x_mid == apex_x) goes right by convention.
        return "L" if x_mid_by_member.get(c.member_id, 0.0) < apex_x else "R"

    roles_def: list[tuple[str, str, Callable[[MemberDesignCheck], bool], str]] = [
        ("M1", "Col L", _is_col, "L"),
        ("M2", "Raf L", _is_raf, "L"),
    ]
    if roof_type != "mono":
        roles_def.append(("M3", "Raf R", _is_raf, "R"))
    roles_def.append(("M4", "Col R", _is_col, "R"))

    summaries: list[LogicalMemberSummary] = []
    next_sub_id = 5  # M5, M6, M7, M8 … for individual segments

    for role_id, role_label, pred, side in roles_def:
        subs = [c for c in checks if pred(c) and _side(c) == side]
        if not subs:
            summaries.append(LogicalMemberSummary(
                role_id=role_id, role_label=role_label,
                worst_check=None, sub_checks=[],
                worst_util=0.0, status="NO_DATA",
            ))
            continue
        ranked = sorted(
            subs,
            key=lambda c: max(
                c.util_combined or 0.0,
                c.util_mv or 0.0,
                c.util_shear or 0.0,
            ),
            reverse=True,
        )
        worst = ranked[0]
        util, status = _classify_util(
            worst.util_combined, worst.util_mv, worst.util_shear,
        )
        summaries.append(LogicalMemberSummary(
            role_id=role_id, role_label=role_label,
            worst_check=worst, sub_checks=subs,
            worst_util=util, status=status,
        ))

        # When multiple physical sub-members exist (varies-along-beam),
        # emit one compact M5+/M6+/… row per sub-member, ordered the same
        # way the segments were defined (ascending by member_id).
        if len(subs) > 1:
            ordered_subs = sorted(subs, key=lambda c: c.member_id)
            for i, sc in enumerate(ordered_subs):
                sc_util, sc_status = _classify_util(
                    sc.util_combined, sc.util_mv, sc.util_shear)
                summaries.append(LogicalMemberSummary(
                    role_id=f"M{next_sub_id}",
                    role_label=f"seg {i + 1}",
                    worst_check=sc,
                    sub_checks=[sc],
                    worst_util=sc_util,
                    status=sc_status,
                    parent_role_id=role_id,
                    is_sub=True,
                ))
                next_sub_id += 1

    return summaries
