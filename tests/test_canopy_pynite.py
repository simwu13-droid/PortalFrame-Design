"""Tests for canopy load application in PyNite solver."""
import pytest
from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
from portal_frame.models.loads import LoadInput, WindCase, CanopyWindLoad
from portal_frame.models.sections import CFS_Section
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver


def _dummy_section():
    return CFS_Section(
        name="63020N", library="test", library_name="FS", group="G",
        Ax=600.0, Iy=2.5e6, Iz=2.5e6, J=100.0,
    )


def _canopy_request(pressure_kpa: float, side: str = "left"):
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    if side == "left":
        geom = PortalFrameGeometry(
            span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
            canopy_left=cfg)
    else:
        geom = PortalFrameGeometry(
            span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
            canopy_right=cfg)
    sec = _dummy_section()
    topo = geom.to_topology_with_sections("63020N", "63020N")
    wc = WindCase(name="W1", description="W1",
                  canopy_loads=[CanopyWindLoad(side=side,
                                              pressure_kpa=pressure_kpa,
                                              in_range=True)])
    loads = LoadInput(wind_cases=[wc], include_self_weight=False)
    return AnalysisRequest(
        topology=topo,
        column_section=sec,
        rafter_section=sec,
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
        load_input=loads,
        supports=SupportCondition(),
    )


def test_canopy_load_reactions_balance():
    """Total vertical reaction must balance applied canopy UDL."""
    req = _canopy_request(pressure_kpa=1.0, side="left")
    solver = PyNiteSolver()
    solver.build_model(req)
    solver.solve()
    output = solver.output
    fy_sum = sum(r.fy for r in output.case_results["W1"].reactions.values())
    # 1.0 kPa x 6.0 m bay x 2.4 m projection = 14.4 kN
    assert fy_sum == pytest.approx(14.4, rel=0.02)


def test_canopy_load_produces_deflection():
    """Canopy tip should deflect when loaded."""
    req = _canopy_request(pressure_kpa=2.0, side="left")
    solver = PyNiteSolver()
    solver.build_model(req)
    solver.solve()
    output = solver.output
    topo = req.topology
    tip_nid = topo.canopy_tip_node_ids["left"]
    tip_dy = output.case_results["W1"].deflections[tip_nid].dy
    # Positive pressure = downward load -> tip deflects downward (-ve dy)
    assert tip_dy < 0.0


def test_no_canopy_load_when_zero_pressure():
    req = _canopy_request(pressure_kpa=0.0, side="left")
    solver = PyNiteSolver()
    solver.build_model(req)
    solver.solve()
    output = solver.output
    topo = req.topology
    tip_nid = topo.canopy_tip_node_ids["left"]
    tip_dy = output.case_results["W1"].deflections[tip_nid].dy
    assert abs(tip_dy) < 1e-6
