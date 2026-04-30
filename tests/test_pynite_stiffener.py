"""End-to-end PyNite analysis with a stiffened column."""

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.models.loads import LoadInput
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
