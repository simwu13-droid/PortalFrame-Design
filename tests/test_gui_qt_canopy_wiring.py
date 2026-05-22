"""M7 — canopy analysis wiring."""
from __future__ import annotations

from portal_frame.gui_qt.analysis_runner import build_request
from portal_frame.io.section_library import load_all_sections
from portal_frame.models.geometry import CanopyConfig


def _sections():
    return load_all_sections()


def test_build_request_attaches_left_canopy():
    secs = _sections()
    first = sorted(secs)[0]
    canopy = CanopyConfig(
        enabled=True, attach_height=6.0, projection=2.4,
        pitch_deg=5.0, section_name=first,
    )
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=first, rafter_section_name=first, sections=secs,
        canopy_left=canopy,
    )
    canopy_members = [
        m for m in req.topology.members.values() if m.role == "canopy"
    ]
    assert len(canopy_members) == 1
    assert req.topology.has_canopy("left")


def test_build_request_attaches_right_canopy():
    secs = _sections()
    first = sorted(secs)[0]  # any valid section name will do
    canopy = CanopyConfig(
        enabled=True, attach_height=6.0, projection=2.4,
        pitch_deg=5.0, section_name=first,
    )
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=first, rafter_section_name=first, sections=secs,
        canopy_right=canopy,
    )
    canopy_members = [
        m for m in req.topology.members.values() if m.role == "canopy"
    ]
    assert len(canopy_members) == 1
    assert req.topology.has_canopy("right")


def test_build_request_no_canopy_by_default():
    secs = _sections()
    first = sorted(secs)[0]
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=first, rafter_section_name=first, sections=secs,
    )
    assert not any(m.role == "canopy" for m in req.topology.members.values())
