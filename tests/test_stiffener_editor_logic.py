"""Pure-logic tests for stiffener editor segment manipulation."""

import pytest

from portal_frame.models.stiffeners import StiffenerSegment
from portal_frame.gui.stiffener_editor_logic import (
    move_boundary, split_largest, delete_segment,
    snap_value, family_filter,
)


def test_snap_value_default_0p1():
    assert snap_value(2.13, snap_m=0.1) == pytest.approx(2.1)
    assert snap_value(2.17, snap_m=0.1) == pytest.approx(2.2)


def test_snap_value_free_when_zero():
    assert snap_value(2.13, snap_m=0.0) == pytest.approx(2.13)


def test_move_boundary_grows_left_shrinks_right():
    segs = [
        StiffenerSegment(2.0, "63020S2"),
        StiffenerSegment(3.0, "63020"),
    ]
    new = move_boundary(segs, boundary_index=0, new_position_m=2.5,
                        total_length_m=5.0)
    assert new[0].length_m == pytest.approx(2.5)
    assert new[1].length_m == pytest.approx(2.5)


def test_move_boundary_clamps_to_total_length():
    segs = [
        StiffenerSegment(2.0, "63020S2"),
        StiffenerSegment(3.0, "63020"),
    ]
    new = move_boundary(segs, 0, 99.0, total_length_m=5.0)
    # Max position is total_length - min segment width (use a tiny epsilon)
    assert new[0].length_m < 5.0
    assert new[1].length_m > 0.0


def test_split_largest_inserts_new_segment():
    segs = [StiffenerSegment(5.0, "63020")]
    new = split_largest(segs, base_section="63020")
    assert len(new) == 2
    assert sum(s.length_m for s in new) == pytest.approx(5.0)


def test_delete_segment_merges_into_neighbour():
    segs = [
        StiffenerSegment(2.0, "63020S2"),
        StiffenerSegment(3.0, "63020S1"),
        StiffenerSegment(5.0, "63020"),
    ]
    new = delete_segment(segs, index=1)
    assert len(new) == 2
    # The 3.0 m goes to the right neighbour (or left if index was last)
    assert sum(s.length_m for s in new) == pytest.approx(10.0)


def test_family_filter_keeps_same_family():
    sections = ["63020", "63020S1", "63020S2", "50020", "270115"]
    filtered = family_filter(sections, base="63020")
    assert "63020" in filtered
    assert "63020S1" in filtered
    assert "63020S2" in filtered
    assert "50020" not in filtered
