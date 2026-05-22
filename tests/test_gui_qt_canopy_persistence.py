"""M7 — canopy config round-trips through Qt persistence."""
from __future__ import annotations

from portal_frame.gui_qt.persistence import _canopy_to_dict, _canopy_from_dict
from portal_frame.models.geometry import CanopyConfig


def test_canopy_dict_round_trip():
    cfg = CanopyConfig(
        enabled=True, attach_height=5.0, projection=2.4,
        pitch_deg=5.0, section_name="63020N", le_factor=0.7,
    )
    d = _canopy_to_dict(cfg)
    back = _canopy_from_dict(d)
    assert back.enabled is True
    assert back.attach_height == 5.0
    assert back.projection == 2.4
    assert back.pitch_deg == 5.0
    assert back.section_name == "63020N"
    assert back.le_factor == 0.7


def test_canopy_from_dict_none():
    assert _canopy_from_dict(None) is None
    assert _canopy_to_dict(None) is None
