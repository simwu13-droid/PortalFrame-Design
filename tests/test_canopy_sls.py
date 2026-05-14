"""Tests for canopy tip deflection SLS check."""
import pytest
from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
from portal_frame.analysis.results import CaseResult, NodeResult
from portal_frame.standards.serviceability import check_canopy_tip_deflection


def _geom_with_left_canopy(proj=2.4, pitch=0.0):
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=proj,
                       pitch_deg=pitch, section_name="63020N")
    return PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
        canopy_left=cfg)


def _make_combo_with_tip_dy(tip_nid, dy_mm, name="SLS-1"):
    return CaseResult(
        case_name=name, members={},
        deflections={tip_nid: NodeResult(tip_nid, dx=0.0, dy=dy_mm)},
        reactions={})


def test_canopy_tip_check_pass():
    geom = _geom_with_left_canopy(proj=2.4, pitch=0.0)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    tip_nid = topo.canopy_tip_node_ids["left"]
    # 10 mm deflection on P=2400 mm -> ratio=240 -> passes P/120
    combo = _make_combo_with_tip_dy(tip_nid, dy_mm=10.0)
    check = check_canopy_tip_deflection(
        combo_results={"SLS-1": combo},
        combo_descriptions={"SLS-1": "G+Ws"},
        topology=topo, side="left", ratio=120, is_eq=False)
    assert check.status == "PASS"
    assert check.actual_ratio == pytest.approx(240, abs=1)


def test_canopy_tip_check_fail():
    geom = _geom_with_left_canopy(proj=2.4, pitch=0.0)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    tip_nid = topo.canopy_tip_node_ids["left"]
    # 25 mm deflection on P=2400 mm -> ratio=96 -> fails P/120
    combo = _make_combo_with_tip_dy(tip_nid, dy_mm=25.0)
    check = check_canopy_tip_deflection(
        combo_results={"SLS-1": combo},
        combo_descriptions={"SLS-1": "G+Ws"},
        topology=topo, side="left", ratio=120, is_eq=False)
    assert check.status == "FAIL"


def test_canopy_tip_check_metric_and_side():
    geom = _geom_with_left_canopy()
    topo = geom.to_topology_with_sections("63020N", "63020N")
    tip_nid = topo.canopy_tip_node_ids["left"]
    combo = _make_combo_with_tip_dy(tip_nid, dy_mm=5.0)
    check = check_canopy_tip_deflection(
        combo_results={"SLS-1": combo},
        combo_descriptions={"SLS-1": "G+Ws"},
        topology=topo, side="left", ratio=120, is_eq=False)
    assert check.metric == "canopy_tip_dy"
    assert check.side == "left"
    assert check.reference_symbol == "P"


def test_canopy_tip_zero_deflection_caps_ratio():
    geom = _geom_with_left_canopy()
    topo = geom.to_topology_with_sections("63020N", "63020N")
    tip_nid = topo.canopy_tip_node_ids["left"]
    combo = _make_combo_with_tip_dy(tip_nid, dy_mm=0.0)
    check = check_canopy_tip_deflection(
        combo_results={"SLS-1": combo},
        combo_descriptions={"SLS-1": "G+Ws"},
        topology=topo, side="left", ratio=120, is_eq=False)
    assert check.actual_ratio == 9999
    assert check.status == "PASS"
