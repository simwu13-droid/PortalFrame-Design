"""Tests for PortalFrameGeometry._apply_stiffener_segments."""

import math

import pytest

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def _gable_geom_with_rafter_layout(rafter_layout):
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.rafter_stiffeners = rafter_layout
    return g


def test_no_stiffeners_keeps_original_topology():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    topo = g.to_topology()
    # 5 nodes / 4 members (gable, no crane, no stiffeners)
    assert len(topo.nodes) == 5
    assert len(topo.members) == 4
    # section_assignments present with placeholder names
    assert topo.section_assignments == {1: "<column>", 2: "<rafter>"}


def test_rafter_split_produces_extra_members_and_nodes():
    # Rafter length for 10 m span, 5 deg pitch (symmetric), apex at x=5
    apex_x = 5.0
    rafter_len = math.sqrt(apex_x**2 + (apex_x * math.tan(math.radians(5)))**2)
    layout = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(2.0, "63020S2"),
            StiffenerSegment(rafter_len - 2.0, "63020"),
        ],
    )
    g = _gable_geom_with_rafter_layout(layout)
    topo = g.to_topology()

    # Original 5 nodes + 2 split points (one on each rafter due to mirror)
    assert len(topo.nodes) == 5 + 2
    # Original 4 members; 2 rafters each split into 2 -> +2 members net
    assert len(topo.members) == 4 + 2

    # section_assignments should include 63020S2 and 63020
    sec_names = set(topo.section_assignments.values())
    assert "63020S2" in sec_names
    assert "63020" in sec_names


def test_column_split_with_mirror():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(2.5, "63020"),
        ],
    )
    topo = g.to_topology()
    # 5 + 2 (one split per column)
    assert len(topo.nodes) == 7
    # 4 + 2
    assert len(topo.members) == 6


def test_layout_length_mismatch_raises():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(99.0, "63020")],  # wrong length
    )
    with pytest.raises(ValueError, match="does not match member length"):
        g.to_topology()


def test_mirror_off_uses_separate_right_layout():
    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    apex_x = 5.0
    rafter_len = math.sqrt(apex_x**2 + (apex_x * math.tan(math.radians(5)))**2)
    g.mirror_rafters = False
    g.rafter_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(2.0, "63020S2"),
            StiffenerSegment(rafter_len - 2.0, "63020"),
        ],
    )
    g.rafter_stiffeners_right = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(rafter_len, "63020")],  # no split right
    )
    topo = g.to_topology()
    # Left rafter splits into 2; right stays whole.
    # 5 + 1 (one split node) = 6 nodes
    assert len(topo.nodes) == 6
    # 4 + 1 = 5 members
    assert len(topo.members) == 5
