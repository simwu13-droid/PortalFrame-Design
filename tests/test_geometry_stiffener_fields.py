"""Tests for stiffener-related fields on PortalFrameGeometry."""

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def _base_geom():
    return PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
    )


def test_defaults_have_no_stiffeners():
    g = _base_geom()
    assert g.column_stiffeners is None
    assert g.rafter_stiffeners is None
    assert g.column_stiffeners_right is None
    assert g.rafter_stiffeners_right is None
    assert g.mirror_columns is True
    assert g.mirror_rafters is True


def test_column_stiffeners_can_be_set():
    g = _base_geom()
    g.column_stiffeners = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(3.0, "63020"),
        ],
    )
    assert g.column_stiffeners.total_length == 4.5


def test_mirror_off_allows_separate_right_layout():
    g = _base_geom()
    g.mirror_rafters = False
    g.rafter_stiffeners = StiffenerLayout(
        base_section="63020", segments=[StiffenerSegment(6.0, "63020")],
    )
    g.rafter_stiffeners_right = StiffenerLayout(
        base_section="63020S1", segments=[StiffenerSegment(6.0, "63020S1")],
    )
    assert g.rafter_stiffeners.base_section == "63020"
    assert g.rafter_stiffeners_right.base_section == "63020S1"
