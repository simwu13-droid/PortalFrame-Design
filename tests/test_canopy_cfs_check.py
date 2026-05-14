"""Tests for AS/NZS 4600 CFS checks with canopy members."""
import pytest
from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
from portal_frame.models.sections import CFS_Section
from portal_frame.standards.cfs_check import check_all_members
from portal_frame.analysis.results import (
    CaseResult, MemberResult, MemberStationResult,
)


def _sec():
    return CFS_Section(
        name="63020N", library="test", library_name="FS", group="G",
        Ax=600.0, Iy=2.5e6, Iz=2.5e6, J=100.0,
    )


def _make_combo(member_ids, axial=-1.0, shear=0.5, moment=5.0):
    members = {}
    for mid in member_ids:
        stations = [
            MemberStationResult(0.0, 0.0, axial, shear, 0.0),
            MemberStationResult(1.2, 50.0, axial, 0.0, moment),
            MemberStationResult(2.4, 100.0, axial, -shear, 0.0),
        ]
        mr = MemberResult(member_id=mid, stations=stations)
        mr.compute_extremes()
        members[mid] = mr
    return CaseResult("ULS-1", members, {}, {})


def test_canopy_member_gets_checked():
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
        canopy_left=cfg)
    sec = _sec()
    topo = geom.to_topology_with_sections("63020N", "63020N")
    canopy_mid = topo.canopy_member_ids["left"]
    combo = _make_combo(list(topo.members.keys()))
    checks = check_all_members(
        topology=topo, envelope_curves=(combo, combo),
        column_section=sec, rafter_section=sec,
        L_col=4.5, L_raf=6.0,
        combo_results={"ULS-1": combo},
        canopy_Le={"left": 4.8},
    )
    canopy_checks = [c for c in checks if c.member_id == canopy_mid]
    assert len(canopy_checks) == 1


def test_canopy_check_uses_provided_le():
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
        canopy_left=cfg)
    sec = _sec()
    topo = geom.to_topology_with_sections("63020N", "63020N")
    canopy_mid = topo.canopy_member_ids["left"]
    combo = _make_combo(list(topo.members.keys()))
    checks = check_all_members(
        topology=topo, envelope_curves=(combo, combo),
        column_section=sec, rafter_section=sec,
        L_col=4.5, L_raf=6.0,
        combo_results={"ULS-1": combo},
        canopy_Le={"left": 4.8},
    )
    canopy_check = next(c for c in checks if c.member_id == canopy_mid)
    assert canopy_check.L_eff == pytest.approx(4.8)


def test_no_canopy_le_defaults_to_member_length():
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=0.0, section_name="63020N")
    geom = PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
        canopy_left=cfg)
    sec = _sec()
    topo = geom.to_topology_with_sections("63020N", "63020N")
    canopy_mid = topo.canopy_member_ids["left"]
    combo = _make_combo(list(topo.members.keys()))
    checks = check_all_members(
        topology=topo, envelope_curves=(combo, combo),
        column_section=sec, rafter_section=sec,
        L_col=4.5, L_raf=6.0,
        combo_results={"ULS-1": combo},
        # canopy_Le not provided
    )
    canopy_check = next(c for c in checks if c.member_id == canopy_mid)
    # Falls back to member length (2.4 m horizontal, pitch=0 so exactly 2.4 m)
    assert canopy_check.L_eff == pytest.approx(2.4, abs=0.01)
