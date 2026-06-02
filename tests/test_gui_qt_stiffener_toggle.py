"""Tests for FrameTab stiffener toggle + wiring (M6.7b)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.frame_tab import FrameTab


@pytest.mark.usefixtures("qtbot")
def test_toggle_off_returns_section_names(qtbot):
    tab = FrameTab(sections=["A", "B"])
    qtbot.addWidget(tab)
    assert not tab.stiffeners_enabled.isChecked()
    inputs = tab.get_inputs()
    assert "column_section" in inputs
    assert "column_layout" not in inputs


@pytest.mark.usefixtures("qtbot")
def test_toggle_on_returns_layouts(qtbot):
    tab = FrameTab(sections=["A", "B"])
    qtbot.addWidget(tab)
    tab.stiffeners_enabled.setChecked(True)
    inputs = tab.get_inputs()
    assert "column_layout" in inputs
    assert "rafter_layout" in inputs
    layout = inputs["column_layout"]
    # default_segs() seeds 2 segments when "varies" first toggles on;
    # verify we get at least one (content not fixed, section list is ["A","B"]).
    assert len(layout.segments) >= 1


@pytest.mark.usefixtures("qtbot")
def test_toggling_swaps_visible_widgets(qtbot):
    tab = FrameTab(sections=["A", "B"])
    qtbot.addWidget(tab)
    tab.show()
    qtbot.waitExposed(tab)
    assert tab.column_section.isVisible() is True
    assert tab.column_editor.isVisible() is False
    tab.stiffeners_enabled.setChecked(True)
    qtbot.wait(50)
    assert tab.column_section.isVisible() is False
    assert tab.column_editor.isVisible() is True
