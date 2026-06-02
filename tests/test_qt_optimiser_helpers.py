"""Tests for the pure optimiser-dialog helpers (no Qt imports)."""
from __future__ import annotations

from portal_frame.gui_qt.dialogs.optimiser_helpers import (
    _format_layout,
    _related_to_base,
)
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def test_related_to_base_matches_same_stem():
    names = ["63020N", "63020S1", "63020S2", "50020", "270115"]
    out = _related_to_base("63020N", names)
    assert out == {"63020N", "63020S1", "63020S2"}


def test_related_to_base_stem_followed_by_digit_excluded():
    # "50020" should not match "500200" because the stem (50020) is followed
    # by another digit — that means the stem isn't a real stem boundary.
    names = ["50020", "500200"]
    out = _related_to_base("50020", names)
    assert out == {"50020"}


def test_related_to_base_empty_base_returns_empty():
    assert _related_to_base("", ["63020N"]) == set()


def test_related_to_base_base_with_no_digits_falls_back_to_self():
    # Non-numeric base — return just the base if it is in the list.
    assert _related_to_base("ABC", ["ABC", "DEF"]) == {"ABC"}
    assert _related_to_base("ABC", ["DEF"]) == set()


def test_format_layout_none_renders_no_stiffener():
    assert _format_layout(None, "Column") == "Column: (no stiffener)"


def test_format_layout_single_segment_renders_uniform():
    layout = StiffenerLayout(
        base_section="63020N",
        segments=[StiffenerSegment(length_m=6.0, section_name="63020N")],
    )
    text = _format_layout(layout, "Column")
    assert text == "Column: 63020N (uniform 6.00 m)"


def test_format_layout_multi_segment_renders_ranges_joined():
    layout = StiffenerLayout(
        base_section="63020N",
        segments=[
            StiffenerSegment(length_m=2.5, section_name="63020S2"),
            StiffenerSegment(length_m=3.5, section_name="63020N"),
        ],
    )
    text = _format_layout(layout, "Column")
    assert text == "Column: 63020S2 [0.00-2.50 m] + 63020N [2.50-6.00 m]"
