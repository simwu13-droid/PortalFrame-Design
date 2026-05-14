"""Tests for StiffenerLayout / StiffenerSegment data model."""

import pytest

from portal_frame.models.stiffeners import (
    StiffenerLayout, StiffenerSegment, validate_layout_length,
)


def test_segment_stores_length_and_section():
    s = StiffenerSegment(length_m=2.5, section_name="63020S2")
    assert s.length_m == 2.5
    assert s.section_name == "63020S2"


def test_layout_total_length_sums_segments():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(2.0, "63020S2"),
            StiffenerSegment(3.0, "63020S1"),
            StiffenerSegment(5.5, "63020"),
        ],
    )
    assert layout.total_length == pytest.approx(10.5)


def test_validate_layout_length_passes_within_tolerance():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(5.0, "63020")],
    )
    # ±1 mm tolerance
    validate_layout_length(layout, member_length_m=5.0005)
    validate_layout_length(layout, member_length_m=4.9995)


def test_validate_layout_length_rejects_mismatch():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(5.0, "63020")],
    )
    with pytest.raises(ValueError, match="does not match member length"):
        validate_layout_length(layout, member_length_m=6.0)


def test_layout_with_empty_segments_is_invalid():
    layout = StiffenerLayout(base_section="63020", segments=[])
    with pytest.raises(ValueError, match="at least one segment"):
        validate_layout_length(layout, member_length_m=5.0)


def test_section_names_includes_base_and_all_segment_sections():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[
            StiffenerSegment(length_m=2.0, section_name="63020S2"),
            StiffenerSegment(length_m=3.0, section_name="63020S1"),
        ],
    )
    assert layout.section_names() == {"63020", "63020S2", "63020S1"}


def test_section_names_deduplicates_when_segment_matches_base():
    layout = StiffenerLayout(
        base_section="63020",
        segments=[StiffenerSegment(length_m=5.0, section_name="63020")],
    )
    assert layout.section_names() == {"63020"}
