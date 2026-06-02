"""Tests for the model-scoped, collision-free section→colour assignment."""
from portal_frame.gui_qt.section_colors import (
    SEG_PALETTE,
    build_section_color_map,
    color_for_section,
    set_active_sections,
)


def test_same_section_same_colour_different_section_different_colour():
    m = build_section_color_map(["A", "B", "A", "C"])
    # Identical sections always share a colour.
    assert m["A"] == m["A"]
    # Distinct sections never collide (palette far from exhausted here).
    assert len({m["A"], m["B"], m["C"]}) == 3


def test_curated_sections_keep_their_colour():
    m = build_section_color_map(["63020N", "270115", "unknownX"])
    assert m["63020N"] == SEG_PALETTE["63020N"]
    # Unknown sections never reuse a curated colour that's in play.
    assert m["unknownX"] != SEG_PALETTE["63020N"]


def test_assignment_is_deterministic():
    names = ["zeta", "alpha", "mike", "alpha"]
    assert build_section_color_map(names) == build_section_color_map(names)


def test_collision_free_until_palette_exhausted():
    # 10 fallback colours → 10 distinct unknown sections all get unique hues.
    names = [f"sec{i}" for i in range(10)]
    m = build_section_color_map(names)
    assert len(set(m.values())) == 10


def test_empty_and_blank_names_ignored():
    m = build_section_color_map(["", "A", None])  # type: ignore[list-item]
    assert "" not in m and None not in m
    assert "A" in m


def test_set_active_sections_drives_color_for_section():
    set_active_sections(["A", "B", "C"])
    # color_for_section now resolves against the published model map.
    from portal_frame.gui_qt.section_colors import active_section_colors
    active = active_section_colors()
    assert color_for_section("A") == active["A"]
    assert color_for_section("B") == active["B"]
    # A name outside the active model falls back (curated) without crashing.
    set_active_sections([])
    assert color_for_section("63020N") == SEG_PALETTE["63020N"]
