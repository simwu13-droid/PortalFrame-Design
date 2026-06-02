"""Tests for SegmentEditor (Chunk 7) — widget-level API."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.widgets.stiffener_editor import SegmentEditor


def _make(qtbot, base="A", total=6.0, sections=None, segs=None):
    secs = sections or ["A", "B", "C"]
    if segs is None:
        segs = [{"from": 0.0, "to": total, "sectionId": base}]
    ed = SegmentEditor(
        title="Test",
        subtitle="test subtitle",
        base=base,
        total_length=total,
        segments=segs,
        sections_list=secs,
    )
    qtbot.addWidget(ed)
    return ed


@pytest.mark.usefixtures("qtbot")
def test_default_single_segment(qtbot):
    ed = _make(qtbot, base="A", total=6.0)
    segs = ed.get_segments()
    assert len(segs) == 1
    assert segs[0]["sectionId"] == "A"
    assert segs[0]["from"] == pytest.approx(0.0)
    assert segs[0]["to"] == pytest.approx(6.0)


@pytest.mark.usefixtures("qtbot")
def test_get_layout_bridge(qtbot):
    """get_layout() returns a StiffenerLayout for backward-compat callers."""
    from portal_frame.models.stiffeners import StiffenerLayout
    ed = _make(qtbot, base="A", total=6.0, segs=[
        {"from": 0.0, "to": 3.0, "sectionId": "A"},
        {"from": 3.0, "to": 6.0, "sectionId": "B"},
    ])
    layout = ed.get_layout()
    assert isinstance(layout, StiffenerLayout)
    assert layout.base_section == "A"
    assert len(layout.segments) == 2
    assert layout.segments[0].length_m == pytest.approx(3.0)
    assert layout.segments[1].section_name == "B"


@pytest.mark.usefixtures("qtbot")
def test_set_layout_bridge(qtbot):
    """set_layout() accepts a StiffenerLayout and round-trips via get_layout()."""
    from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
    ed = _make(qtbot, base="A", total=6.0)
    layout = StiffenerLayout(
        base_section="A",
        segments=[
            StiffenerSegment(length_m=1.5, section_name="A"),
            StiffenerSegment(length_m=3.0, section_name="B"),
            StiffenerSegment(length_m=1.5, section_name="A"),
        ],
    )
    ed.set_layout(layout)
    out = ed.get_layout()
    assert len(out.segments) == 3
    assert [s.length_m for s in out.segments] == pytest.approx([1.5, 3.0, 1.5])


@pytest.mark.usefixtures("qtbot")
def test_add_segment_fires_value_changed(qtbot):
    ed = _make(qtbot, base="A", total=6.0, sections=["A", "B"])
    with qtbot.waitSignal(ed.value_changed, timeout=1000):
        ed._on_add()


@pytest.mark.usefixtures("qtbot")
def test_remove_last_keeps_at_least_one(qtbot):
    ed = _make(qtbot, base="A", total=6.0, sections=["A"])
    ed._on_remove_last()   # no-op when 1 segment
    assert len(ed.get_segments()) == 1
