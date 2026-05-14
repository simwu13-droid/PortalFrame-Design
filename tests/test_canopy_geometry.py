# tests/test_canopy_geometry.py
"""Tests for CanopyConfig dataclass and FrameTopology canopy fields."""
import math
import pytest
from portal_frame.models.geometry import CanopyConfig, FrameTopology, Member, Node


def test_canopy_config_defaults():
    cfg = CanopyConfig()
    assert cfg.enabled is False
    assert cfg.attach_height == 0.0
    assert cfg.projection == 2.4
    assert cfg.pitch_deg == 5.0
    assert cfg.section_name == ""
    assert cfg.le_factor == 1.0
    assert cfg.wind_mode == "auto"


def test_canopy_tip_height_horizontal():
    cfg = CanopyConfig(attach_height=6.0, projection=3.0, pitch_deg=0.0)
    assert cfg.tip_height == pytest.approx(6.0)


def test_canopy_tip_height_falling():
    cfg = CanopyConfig(attach_height=6.0, projection=3.0, pitch_deg=10.0)
    expected = 6.0 - 3.0 * math.tan(math.radians(10.0))
    assert cfg.tip_height == pytest.approx(expected)


def test_member_role_default():
    m = Member(id=1, node_start=1, node_end=2, section_id=1)
    assert m.role == "rafter"


def test_member_role_explicit():
    m = Member(id=1, node_start=1, node_end=2, section_id=1, role="column")
    assert m.role == "column"


def test_frametopology_has_canopy_empty():
    topo = FrameTopology(nodes={}, members={})
    assert topo.has_canopy("left") is False
    assert topo.has_canopy("right") is False


def test_frametopology_has_canopy_populated():
    topo = FrameTopology(nodes={}, members={},
                         canopy_member_ids={"left": 10})
    assert topo.has_canopy("left") is True
    assert topo.has_canopy("right") is False


from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig


def _gable_geom(**kwargs):
    return PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0, **kwargs
    )


def test_no_canopy_topology_unchanged():
    """Default geometry — no canopy fields populated."""
    geom = _gable_geom()
    topo = geom.to_topology_with_sections("63020N", "63020N")
    assert not topo.has_canopy("left")
    assert not topo.has_canopy("right")
    assert len(topo.nodes) == 5
    assert len(topo.members) == 4


def test_canopy_attach_at_eave_no_column_split():
    """Attach at eave height reuses existing eave node — no extra column split."""
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = _gable_geom(canopy_left=cfg)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    assert topo.has_canopy("left")
    # 5 base + 1 tip node (attach = eave, no split)
    assert len(topo.nodes) == 6
    # 4 base + 1 canopy member
    assert len(topo.members) == 5


def test_canopy_attach_below_eave_splits_column():
    """Attach below eave splits column — adds 1 attach node + 1 tip node."""
    cfg = CanopyConfig(enabled=True, attach_height=3.0, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = _gable_geom(canopy_left=cfg)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    assert topo.has_canopy("left")
    # 5 base + 1 attach + 1 tip = 7 nodes
    assert len(topo.nodes) == 7
    # 4 base − 1 original col + 2 col sub-members + 1 canopy = 6 members
    assert len(topo.members) == 6


def test_canopy_tip_node_position_left():
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=3.0,
                       pitch_deg=10.0, section_name="63020N")
    geom = _gable_geom(canopy_left=cfg)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    tip_nid = topo.canopy_tip_node_ids["left"]
    tip = topo.nodes[tip_nid]
    assert tip.x == pytest.approx(-3.0, abs=1e-6)
    expected_y = 4.5 - 3.0 * math.tan(math.radians(10.0))
    assert tip.y == pytest.approx(expected_y, abs=1e-6)


def test_canopy_tip_node_position_right():
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = _gable_geom(canopy_right=cfg)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    tip_nid = topo.canopy_tip_node_ids["right"]
    tip = topo.nodes[tip_nid]
    assert tip.x == pytest.approx(12.0 + 2.4, abs=1e-6)


def test_canopy_member_role():
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = _gable_geom(canopy_left=cfg)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    mid = topo.canopy_member_ids["left"]
    assert topo.members[mid].role == "canopy"


def test_canopy_section_in_assignments():
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=0.0, section_name="50020")
    geom = _gable_geom(canopy_left=cfg)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    mid = topo.canopy_member_ids["left"]
    sid = topo.members[mid].section_id
    assert topo.section_assignments[sid] == "50020"


def test_both_canopies():
    cfg_l = CanopyConfig(enabled=True, attach_height=4.5, projection=2.0,
                         pitch_deg=5.0, section_name="63020N")
    cfg_r = CanopyConfig(enabled=True, attach_height=4.5, projection=2.0,
                         pitch_deg=5.0, section_name="63020N")
    geom = _gable_geom(canopy_left=cfg_l, canopy_right=cfg_r)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    assert topo.has_canopy("left")
    assert topo.has_canopy("right")


def test_canopy_with_crane_id_ordering():
    """Canopy node IDs come after crane bracket IDs."""
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = _gable_geom(crane_rail_height=3.0, canopy_left=cfg)
    topo = geom.to_topology_with_sections("63020N", "63020N")
    assert topo.has_canopy("left")
    tip_nid = topo.canopy_tip_node_ids["left"]
    # All crane bracket nodes (6, 7) should exist and tip should be beyond them
    assert tip_nid > 7
