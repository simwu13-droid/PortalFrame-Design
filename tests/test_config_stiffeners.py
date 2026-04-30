"""JSON config round-trip with stiffener layouts."""

from portal_frame.io.config import FrameConfig, _layout_from_dict, _layout_to_dict
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def test_back_compat_no_stiffeners_field():
    cfg = {
        "geometry": {"span": 10.0, "eave_height": 4.0, "roof_pitch": 5.0},
        "sections": {"column": "63020", "rafter": "63020"},
        "supports": {"left_base": "pinned", "right_base": "pinned"},
        "loads": {"dead_load_roof": 0.15, "dead_load_wall": 0.10,
                  "live_load_roof": 0.25, "wind_cases": []},
    }
    fc = FrameConfig.from_dict(cfg)
    assert fc.geometry.column_stiffeners is None
    assert fc.geometry.rafter_stiffeners is None
    assert fc.geometry.mirror_columns is True
    assert fc.geometry.mirror_rafters is True


def test_layout_round_trip():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(3.0, "63020"),
        ],
    )
    d = _layout_to_dict(layout)
    assert d["base_section"] == "63020"
    assert d["segments"] == [
        {"length_m": 1.5, "section_name": "63020S2"},
        {"length_m": 3.0, "section_name": "63020"},
    ]
    back = _layout_from_dict(d)
    assert back.base_section == layout.base_section
    assert back.segments == layout.segments


def test_from_dict_loads_stiffeners():
    cfg = {
        "geometry": {
            "span": 10.0, "eave_height": 4.0, "roof_pitch": 5.0,
            "column_stiffeners": {
                "base_section": "63020",
                "segments": [
                    {"length_m": 1.5, "section_name": "63020S2"},
                    {"length_m": 2.5, "section_name": "63020"},
                ],
            },
            "mirror_columns": True,
            "rafter_stiffeners": None,
        },
        "sections": {"column": "63020", "rafter": "63020"},
        "supports": {"left_base": "pinned", "right_base": "pinned"},
        "loads": {"dead_load_roof": 0.15, "dead_load_wall": 0.10,
                  "live_load_roof": 0.25, "wind_cases": []},
    }
    fc = FrameConfig.from_dict(cfg)
    cs = fc.geometry.column_stiffeners
    assert cs is not None
    assert cs.base_section == "63020"
    assert len(cs.segments) == 2
    assert cs.segments[0].section_name == "63020S2"
