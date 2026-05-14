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
