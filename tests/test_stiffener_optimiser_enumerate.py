"""enumerate_candidates: bounded enumeration of stiffener layouts."""

from portal_frame.models.stiffeners import StiffenerLayout
from portal_frame.standards.stiffener_optimiser import enumerate_candidates


def test_one_segment_one_section_yields_single_uniform_layout():
    """1 segment × 1 section over 5.0 m → exactly one candidate."""
    cands = list(enumerate_candidates(
        member_length_m=5.0,
        section_names=["A"],
        max_segments=1,
        snap_m=0.5,
        min_seg_m=0.5,
    ))
    assert len(cands) == 1
    layout = cands[0]
    assert layout.base_section == "A"
    assert len(layout.segments) == 1
    assert abs(layout.segments[0].length_m - 5.0) < 1e-9


def test_one_segment_two_sections_yields_two_candidates():
    """1 segment × {A,B} → two uniform candidates."""
    cands = list(enumerate_candidates(
        member_length_m=5.0,
        section_names=["A", "B"],
        max_segments=1,
        snap_m=0.5,
        min_seg_m=0.5,
    ))
    names = sorted(c.segments[0].section_name for c in cands)
    assert names == ["A", "B"]


def test_two_segments_one_section_collapses_to_one_uniform_candidate():
    """If only one section is available, splitting yields the same uniform
    design no matter where you break it — enumerate must emit only one uniform."""
    cands = list(enumerate_candidates(
        member_length_m=4.0,
        section_names=["A"],
        max_segments=2,
        snap_m=0.5,
        min_seg_m=0.5,
    ))
    assert len(cands) == 1


def test_two_segments_two_sections_enumerates_break_points():
    """2 segments × {A,B} over 4.0 m with 0.5 m snap:
    break points at 0.5,1.0,1.5,2.0,2.5,3.0,3.5 (7 positions).
    Each break can be AB or BA (2 mixed pairs). Plus 2 uniform layouts.
    Expected total: 7*2 + 2 = 16."""
    cands = list(enumerate_candidates(
        member_length_m=4.0,
        section_names=["A", "B"],
        max_segments=2,
        snap_m=0.5,
        min_seg_m=0.5,
    ))
    assert len(cands) == 16


def test_no_segment_smaller_than_min_seg_m():
    """Every emitted segment length must be >= min_seg_m."""
    cands = list(enumerate_candidates(
        member_length_m=3.0,
        section_names=["A", "B"],
        max_segments=2,
        snap_m=0.5,
        min_seg_m=1.0,
    ))
    for c in cands:
        for seg in c.segments:
            assert seg.length_m >= 1.0 - 1e-9
