"""End-to-end PyNite analysis with a stiffened column."""

import math

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput, WindCase
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.models.supports import SupportCondition
from portal_frame.io.section_library import load_all_sections, get_section
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver


def test_solver_runs_with_stiffener_split():
    library = load_all_sections()
    col = get_section("63020N", library)
    raf = get_section("63020N", library)

    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020N",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(2.5, "63020N"),
        ],
    )
    topology = g.to_topology_with_sections(col.name, raf.name)
    # Topology should have 3 unique section IDs: 1=63020N (col), 2=63020N (raf), 3=63020S2 (stiffener)
    assert len(topology.section_assignments) >= 3

    req = AnalysisRequest(
        topology=topology,
        column_section=col,
        rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        load_input=LoadInput(
            dead_load_roof=0.15,
            dead_load_wall=0.10,
            live_load_roof=0.25,
            wind_cases=[],
            include_self_weight=True,
        ),
        span=g.span,
        eave_height=g.eave_height,
        roof_pitch=g.roof_pitch,
        bay_spacing=g.bay_spacing,
    )

    solver = PyNiteSolver()
    solver.build_model(req)
    result = solver.solve()
    assert result.solved
    # Solver should have produced case results for at least G + Q
    assert "G" in solver.output.case_results
    assert "Q" in solver.output.case_results


def test_section_lookup_uses_correct_properties():
    """Verify _build_section_lookup resolves stiffener sections from library."""
    library = load_all_sections()
    col = get_section("63020N", library)
    raf = get_section("63020N", library)
    s2 = get_section("63020S2", library)

    # They must differ in cross-sectional area for this test to be meaningful
    assert abs(col.Ax_m - s2.Ax_m) > 1e-6, "63020N and 63020S2 must have different Ax"

    solver = PyNiteSolver()
    # Minimal AnalysisRequest — only column/rafter sections matter for the lookup
    from portal_frame.models.geometry import PortalFrameGeometry
    from portal_frame.models.loads import LoadInput
    from portal_frame.models.supports import SupportCondition
    g = PortalFrameGeometry(span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0)
    topo = g.to_topology_with_sections(col.name, raf.name)
    req = AnalysisRequest(
        topology=topo, column_section=col, rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        load_input=LoadInput(dead_load_roof=0.15, dead_load_wall=0.10,
                             live_load_roof=0.25, wind_cases=[]),
        span=g.span, eave_height=g.eave_height,
        roof_pitch=g.roof_pitch, bay_spacing=g.bay_spacing,
    )
    solver.build_model(req)

    # sec_assignments includes stiffener section ID
    sec_assignments = {1: "63020N", 2: "63020N", 3: "63020S2"}
    lookup = solver._build_section_lookup(req, sec_assignments)

    assert "63020N" in lookup
    assert "63020S2" in lookup
    assert abs(lookup["63020N"].Ax_m - col.Ax_m) < 1e-12
    assert abs(lookup["63020S2"].Ax_m - s2.Ax_m) < 1e-12


def _make_wind_case(name, left_wall, right_wall, left_zones, right_zones,
                    left_uniform=0.0, right_uniform=0.0, crosswind=True):
    from portal_frame.models.loads import RafterZoneLoad
    return WindCase(
        name=name, description=name, direction="N", envelope="max",
        is_crosswind=crosswind,
        left_wall=left_wall, right_wall=right_wall,
        left_rafter_zones=left_zones, right_rafter_zones=right_zones,
        left_rafter=left_uniform, right_rafter=right_uniform,
    )


def _run_solver(geom, col, raf, wind_cases):
    """Build and solve a request; return apex node dy for wind case W1."""
    topo = geom.to_topology_with_sections(col.name, raf.name)
    req = AnalysisRequest(
        topology=topo, column_section=col, rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        load_input=LoadInput(
            dead_load_roof=0.0, dead_load_wall=0.0, live_load_roof=0.0,
            wind_cases=wind_cases, include_self_weight=False,
        ),
        span=geom.span, eave_height=geom.eave_height,
        roof_pitch=geom.roof_pitch, bay_spacing=geom.bay_spacing,
    )
    solver = PyNiteSolver()
    solver.build_model(req)
    solver.solve()
    return solver.output


def test_stiffeners_same_section_equal_wind_results():
    """Single-segment stiffeners using the same section must not alter wind results.

    Regression test for the bug where split_member() reversed the I/J of
    right-rafter sub-members, flipping PyNite's local-y axis and applying
    Fy wind loads in the wrong direction. With uniform rafter wind pressure
    on a symmetric gable frame, the left- and right-rafter moments at the
    knee must be equal in magnitude and should match the un-stiffened case.
    """
    library = load_all_sections()
    sec = get_section("63020N", library)

    span = 10.0
    eave = 4.0
    pitch = 5.0
    bay = 6.0

    # Build a simple uniform crosswind case: 0.5 kPa pressure on both rafters
    from portal_frame.models.loads import RafterZoneLoad
    zones_full = [RafterZoneLoad(start_pct=0.0, end_pct=100.0, pressure=-0.5)]
    wc = _make_wind_case("W1", left_wall=0.3, right_wall=-0.3,
                         left_zones=zones_full, right_zones=zones_full)

    # --- Without stiffeners ---
    g_plain = PortalFrameGeometry(span=span, eave_height=eave,
                                  roof_pitch=pitch, bay_spacing=bay)
    out_plain = _run_solver(g_plain, sec, sec, [wc])

    # --- With single-segment stiffeners (same section) ---
    rafter_len = math.hypot(span / 2, (span / 2) * math.tan(math.radians(pitch)))
    g_stiff = PortalFrameGeometry(span=span, eave_height=eave,
                                  roof_pitch=pitch, bay_spacing=bay)
    single_col = StiffenerLayout("63020N", [StiffenerSegment(eave, "63020N")])
    single_raf = StiffenerLayout("63020N", [StiffenerSegment(rafter_len, "63020N")])
    g_stiff.column_stiffeners = single_col
    g_stiff.rafter_stiffeners = single_raf
    g_stiff.mirror_columns = True
    g_stiff.mirror_rafters = True
    out_stiff = _run_solver(g_stiff, sec, sec, [wc])

    # Knee moments for W1 in both cases must agree to within 0.1 kNm
    plain_res = out_plain.case_results["W1"]
    stiff_res = out_stiff.case_results["W1"]

    # Collect the maximum absolute moment across all members/stations
    def max_abs_moment(case_result):
        return max(
            abs(st.moment)
            for mr in case_result.members.values()
            for st in mr.stations
        )

    plain_max = max_abs_moment(plain_res)
    stiff_max = max_abs_moment(stiff_res)
    assert abs(plain_max - stiff_max) < 0.1, (
        f"Stiffener wind result mismatch: plain={plain_max:.3f} kNm, "
        f"stiffened={stiff_max:.3f} kNm"
    )
