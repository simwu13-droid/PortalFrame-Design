"""End-to-end smoke: config -> analysis -> SpaceGass with stiffeners."""

import math

from portal_frame.io.config import build_from_config


def test_pipeline_with_stiffeners():
    apex_x = 5.0
    rafter_len = math.sqrt(apex_x**2 + (apex_x * math.tan(math.radians(5)))**2)
    cfg = {
        "geometry": {
            "span": 10.0, "eave_height": 4.0, "roof_pitch": 5.0,
            "bay_spacing": 6.0,
            "column_stiffeners": {
                "base_section": "63020N",
                "segments": [
                    {"length_m": 1.5, "section_name": "63020S2"},
                    {"length_m": 2.5, "section_name": "63020N"},
                ],
            },
            "rafter_stiffeners": {
                "base_section": "63020N",
                "segments": [
                    {"length_m": 2.0, "section_name": "63020S2"},
                    {"length_m": rafter_len - 2.0, "section_name": "63020N"},
                ],
            },
            "mirror_columns": True,
            "mirror_rafters": True,
        },
        "sections": {"column": "63020N", "rafter": "63020N"},
        "supports": {"left_base": "pinned", "right_base": "pinned"},
        "loads": {
            "dead_load_roof": 0.15, "dead_load_wall": 0.10,
            "live_load_roof": 0.25, "wind_cases": [],
        },
    }
    out = build_from_config(cfg)
    # Sanity: SECTIONS block contains both 63020N and 63020S2 entries
    sections_block = out.split("SECTIONS")[1].split("\n\n")[0]
    assert '"63020N"' in sections_block
    assert '"63020S2"' in sections_block
    # MEMBERS block must have all 8 sub-members
    # 2 stiffener segments x 2 columns + 2 stiffener segments x 2 rafters = 8 sub-members
    members_block = out.split("MEMBERS")[1].split("\n\n")[0]
    member_lines = [
        ln for ln in members_block.splitlines() if ln and "," in ln
    ]
    assert len(member_lines) >= 8
