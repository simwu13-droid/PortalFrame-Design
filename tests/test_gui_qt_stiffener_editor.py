"""Tests for StiffenerEditor (M6.7a)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.widgets.stiffener_editor import StiffenerEditor
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


@pytest.mark.usefixtures("qtbot")
def test_default_single_segment(qtbot):
    ed = StiffenerEditor(section_names=["A", "B", "C"], base_section="A", total_length_m=6.0)
    qtbot.addWidget(ed)
    layout = ed.get_layout()
    assert layout.base_section == "A"
    assert len(layout.segments) == 1
    assert layout.segments[0].length_m == pytest.approx(6.0)
    assert layout.segments[0].section_name == "A"


@pytest.mark.usefixtures("qtbot")
def test_set_then_get_round_trip(qtbot):
    ed = StiffenerEditor(section_names=["A", "B", "C"], base_section="A", total_length_m=6.0)
    qtbot.addWidget(ed)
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
    assert out.base_section == "A"
    assert len(out.segments) == 3
    assert [s.length_m for s in out.segments] == pytest.approx([1.5, 3.0, 1.5])
    assert [s.section_name for s in out.segments] == ["A", "B", "A"]


@pytest.mark.usefixtures("qtbot")
def test_add_segment_fires_value_changed(qtbot):
    ed = StiffenerEditor(section_names=["A", "B"], base_section="A", total_length_m=6.0)
    qtbot.addWidget(ed)
    with qtbot.waitSignal(ed.value_changed, timeout=1000):
        ed.add_segment()


@pytest.mark.usefixtures("qtbot")
def test_remove_segment_keeps_at_least_one(qtbot):
    ed = StiffenerEditor(section_names=["A"], base_section="A", total_length_m=6.0)
    qtbot.addWidget(ed)
    ed.remove_selected_segment()
    assert len(ed.get_layout().segments) == 1
