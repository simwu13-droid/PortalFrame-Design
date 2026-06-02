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

import math
from dataclasses import dataclass, field
from typing import Callable

from portal_frame.analysis.results import AnalysisOutput, MemberDesignCheck
from portal_frame.models.crane import CraneInputs
from portal_frame.models.geometry import CanopyConfig, PortalFrameGeometry
from portal_frame.models.loads import EarthquakeInputs, LoadInput
from portal_frame.models.sections import CFS_Section
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.standards.stiffener_optimiser import OptimiserInputs


def _scale_layout_to_length(layout: StiffenerLayout, new_total_m: float) -> StiffenerLayout:
    """Return a copy of layout with segment lengths scaled to new_total_m.

    Section names are preserved; only proportions change.  The last segment
    absorbs any rounding residual so the total is exact.
    """
    old_total = layout.total_length
    if old_total <= 1e-9:
        return StiffenerLayout(
            base_section=layout.base_section,
            segments=[StiffenerSegment(length_m=new_total_m,
                                       section_name=layout.base_section)],
        )
    scale = new_total_m / old_total
    segs: list[StiffenerSegment] = []
    accum = 0.0
    for i, s in enumerate(layout.segments):
        if i == len(layout.segments) - 1:
            seg_len = new_total_m - accum
        else:
            seg_len = round(s.length_m * scale, 4)
        segs.append(StiffenerSegment(length_m=max(1e-4, seg_len),
                                     section_name=s.section_name))
        accum += seg_len
    return StiffenerLayout(base_section=layout.base_section, segments=segs)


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
    # Asymmetric gable: the left and right rafters have different lengths when
    # pitch_l != pitch_r.  Mirroring the left-rafter layout to the right rafter
    # causes validate_layout_length to throw (lengths don't match).  Instead,
    # disable mirroring and generate a right-rafter layout scaled to its actual
    # length while preserving the same proportional section break points.
    if (roof_type == "gable" and rafter_layout is not None
            and roof_pitch_2 is not None
            and abs(roof_pitch - roof_pitch_2) > 0.01):
        tan_l = math.tan(math.radians(roof_pitch))
        tan_r = math.tan(math.radians(roof_pitch_2))
        apex_x = (span * tan_r / (tan_l + tan_r)) if (tan_l + tan_r) > 1e-9 else span / 2.0
        right_raf_len = (span - apex_x) / max(math.cos(math.radians(roof_pitch_2)), 1e-9)
        geometry.mirror_rafters = False
        geometry.rafter_stiffeners_right = _scale_layout_to_length(rafter_layout, right_raf_len)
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
    """One entry in the right-rail design check list.

    Three modes (distinguished by is_header / is_sub):

    - Regular (both False): one physical member, full interactive row, canvas badge.
      Used when a role has exactly one physical member (stiffeners OFF).
    - Header (is_header=True): non-interactive group row for a role that has
      multiple physical sub-members. Shows worst-status badge + role label.
      NOT shown on canvas.
    - Sub (is_sub=True): compact indented row for each physical sub-member when
      varies-along-beam is ON. Shown on canvas.

    role_id is "M1" .. "Mn" (sequential, globally across all roles) for regular
    and sub entries. Headers use "HDR_<role_label>" and are skipped by canvas /
    pass-tally logic.
    """
    role_id: str                     # "M1".."Mn" (regular/sub) or "HDR_*" (header)
    role_label: str                  # "Col L", "Raf L", "Raf R", "Col R"
    worst_check: MemberDesignCheck | None
    sub_checks: list = field(default_factory=list)
    worst_util: float = 0.0
    status: str = "NO_DATA"          # "PASS" | "WARN" | "FAIL" | "NO_DATA"
    parent_role_id: str | None = None  # set on sub entries
    is_sub: bool = False               # True → compact indented child row
    is_header: bool = False            # True → non-interactive group header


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
    """Collapse output.design_checks into per-physical-member summaries.

    Numbering is global and sequential (M1, M2, …, Mn) across all roles in
    order Col L → Raf L → Raf R → Col R.  When a role has exactly one
    physical member the entry is a flat interactive row (regular mode).  When
    a role has multiple sub-members, a non-interactive header row is emitted
    first, followed by compact sub-rows for each physical member — all
    carrying sequential M-numbers so canvas badges match the results rail.

    Returns at most 3 or 4 header + N sub entries. NEVER raises — a role with
    no matching sub-members returns one NO_DATA placeholder.
    """
    checks = list(output.design_checks or [])

    def _is_col(c: MemberDesignCheck) -> bool:
        return (c.member_role or "").startswith("col")

    def _is_raf(c: MemberDesignCheck) -> bool:
        return (c.member_role or "").startswith("raf")

    def _side(c: MemberDesignCheck) -> str:
        # Tie at apex (x_mid == apex_x) goes right by convention.
        return "L" if x_mid_by_member.get(c.member_id, 0.0) < apex_x else "R"

    roles_def: list[tuple[str, Callable[[MemberDesignCheck], bool], str]] = [
        ("Col L", _is_col, "L"),
        ("Raf L", _is_raf, "L"),
    ]
    if roof_type != "mono":
        roles_def.append(("Raf R", _is_raf, "R"))
    roles_def.append(("Col R", _is_col, "R"))

    summaries: list[LogicalMemberSummary] = []
    seq = 1  # global M-number counter

    for role_label, pred, side in roles_def:
        subs = sorted(
            [c for c in checks if pred(c) and _side(c) == side],
            key=lambda c: c.member_id,
        )
        hdr_id = f"HDR_{role_label.replace(' ', '_')}"

        if not subs:
            # NO_DATA placeholder — consumes one M-number so rail stays aligned.
            summaries.append(LogicalMemberSummary(
                role_id=f"M{seq}", role_label=role_label,
                worst_check=None, sub_checks=[],
                worst_util=0.0, status="NO_DATA",
            ))
            seq += 1
            continue

        if len(subs) == 1:
            # Single physical member — flat row, no header needed.
            sc = subs[0]
            util, status = _classify_util(sc.util_combined, sc.util_mv, sc.util_shear)
            summaries.append(LogicalMemberSummary(
                role_id=f"M{seq}", role_label=role_label,
                worst_check=sc, sub_checks=subs,
                worst_util=util, status=status,
            ))
            seq += 1
        else:
            # Multiple physical sub-members: header + compact sub-rows.
            ranked = sorted(
                subs,
                key=lambda c: max(c.util_combined or 0.0, c.util_mv or 0.0, c.util_shear or 0.0),
                reverse=True,
            )
            w_util, w_status = _classify_util(
                ranked[0].util_combined, ranked[0].util_mv, ranked[0].util_shear,
            )
            summaries.append(LogicalMemberSummary(
                role_id=hdr_id, role_label=role_label,
                worst_check=ranked[0], sub_checks=subs,
                worst_util=w_util, status=w_status,
                is_header=True,
            ))
            for sc in subs:
                sc_util, sc_status = _classify_util(sc.util_combined, sc.util_mv, sc.util_shear)
                summaries.append(LogicalMemberSummary(
                    role_id=f"M{seq}",
                    role_label=role_label,
                    worst_check=sc, sub_checks=[sc],
                    worst_util=sc_util, status=sc_status,
                    parent_role_id=hdr_id,
                    is_sub=True,
                ))
                seq += 1

    return summaries


def run_design_checks(output: AnalysisOutput, req: AnalysisRequest, inputs: dict) -> None:
    """Run ULS + SLS member checks and attach results to output in-place.

    Imported lazily inside each sub-block so openpyxl (span table) and
    serviceability are kept off the startup path.
    """
    from portal_frame.standards.cfs_check import check_all_members
    from portal_frame.standards.serviceability import (
        check_apex_deflection,
        check_eave_drift,
        check_canopy_tip_deflection,
    )

    try:
        col_Le = inputs.get("col_Le", req.eave_height)
        raf_Le = inputs.get("raf_Le", 1.5)
        output.design_checks = check_all_members(
            req.topology,
            output.uls_envelope_curves,
            req.column_section,
            req.rafter_section,
            L_col=col_Le,
            L_raf=raf_Le,
            combo_results=output.combo_results or None,
        )
    except Exception:
        output.design_checks = []

    try:
        sls_checks = []
        sls_checks.extend(
            check_apex_deflection(
                req.topology,
                output.combo_results,
                output.combo_descriptions,
                limit_ratio_wind=inputs.get("apex_limit_wind", 180),
                limit_ratio_eq=inputs.get("apex_limit_eq", 360),
                limit_ratio_dead=inputs.get("apex_limit_dead", 300),
            )
        )
        sls_checks.extend(
            check_eave_drift(
                req.topology,
                output.combo_results,
                output.combo_descriptions,
                limit_ratio_wind=inputs.get("drift_limit_wind", 150),
                limit_ratio_eq=inputs.get("drift_limit_eq", 300),
            )
        )
        for side in ("left", "right"):
            if req.topology.has_canopy(side):
                for is_eq in (False, True):
                    ratio = (inputs["canopy_tip_ratio_eq"] if is_eq
                             else inputs["canopy_tip_ratio_wind"])
                    try:
                        sls_checks.append(check_canopy_tip_deflection(
                            output.combo_results,
                            output.combo_descriptions,
                            req.topology,
                            side=side,
                            ratio=ratio,
                            is_eq=is_eq,
                        ))
                    except Exception:
                        pass
        output.sls_checks = sls_checks
    except Exception:
        output.sls_checks = []


def build_rail_data(
    output: AnalysisOutput,
    req: AnalysisRequest,
    inputs: dict,
) -> tuple[list, list[dict], list[dict]]:
    """Return (aggs, envelope_pills, sls_rows) ready for ResultsRail.set_output().

    Pure transformer — no Qt widgets, no side effects.
    """
    x_mid_by_member = {
        m_id: 0.5 * (
            req.topology.nodes[m.node_start].x
            + req.topology.nodes[m.node_end].x
        )
        for m_id, m in req.topology.members.items()
    }
    apex_nid = max(req.topology.nodes, key=lambda nid: req.topology.nodes[nid].y)
    apex_x = req.topology.nodes[apex_nid].x
    aggs = compute_member_aggregations(
        output, x_mid_by_member, apex_x,
        roof_type=inputs.get("roof_type", "gable"),
    )

    env = output.uls_envelope or {}
    envelope_pills: list[dict] = []
    for key, label in [
        ("M_max", "Max M+"),
        ("M_min", "Max M−"),
        ("V_max", "Max V"),
        ("N_min", "Max N(c)"),
    ]:
        e = env.get(key)
        if e is None:
            continue
        envelope_pills.append({
            "label": label,
            "value": f"{e.value:+.1f}",
            "unit": "kN" if key.startswith(("V", "N")) else "kNm",
            "combo": (f"{e.combo_name} · M{e.member_id} @ {e.position_pct:.0f}%"),
        })

    sls_rows: list[dict] = []
    for c in output.sls_checks or []:
        if c.metric == "apex_dy":
            row_label = "Apex δy"
        elif c.metric == "drift":
            row_label = "Eave drift"
        else:
            row_label = "Canopy tip"
        sls_rows.append({
            "label": row_label,
            "case": (c.category or "wind").upper(),
            "value_mm": c.deflection_mm,
            "limit_text": f"{c.reference_symbol}/{c.ratio}",
            "ratio": c.util,
        })

    return aggs, envelope_pills, sls_rows
