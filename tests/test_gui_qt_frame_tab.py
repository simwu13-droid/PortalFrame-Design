"""Tests for gui_qt.tabs.frame_tab — Frame tab inputs widget."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.frame_tab import FrameTab


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_default_geometry_values(qtbot):
    tab = FrameTab(sections=["colA", "rafA", "colB"])
    qtbot.addWidget(tab)
    inputs = tab.get_inputs()
    assert inputs["span"] > 0
    assert inputs["eave_height"] > 0
    assert inputs["roof_pitch"] > 0
    assert inputs["bay_spacing"] > 0
    assert inputs["column_section"] in ("colA", "rafA", "colB")
    assert inputs["rafter_section"] in ("colA", "rafA", "colB")


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_get_inputs_reflects_widget_state(qtbot):
    tab = FrameTab(sections=["S1", "S2"])
    qtbot.addWidget(tab)
    tab.span.set("25.5")
    tab.eave.set("7.0")
    tab.column_section.set("S2")
    inputs = tab.get_inputs()
    assert inputs["span"] == 25.5
    assert inputs["eave_height"] == 7.0
    assert inputs["column_section"] == "S2"


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_render_signal_fires_on_input_change(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    # render_requested fires automatically when geometry changes (debounced).
    with qtbot.waitSignal(tab.render_requested, timeout=1000):
        tab.span.set("25.0")


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_has_no_analyse_button(qtbot):
    """Analyse button lives in app shell, not FrameTab."""
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    assert not hasattr(tab, "analyse_button")
    assert not hasattr(tab, "analyse_requested")


@pytest.mark.usefixtures("qtbot")
def test_gravity_tab_has_load_inputs(qtbot):
    from portal_frame.gui_qt.tabs.gravity_tab import GravityTab
    tab = GravityTab()
    qtbot.addWidget(tab)
    assert hasattr(tab, "dead_roof")
    assert hasattr(tab, "dead_wall")
    assert hasattr(tab, "live_roof")
    inputs = tab.get_inputs()
    assert "dead_load_roof" in inputs
    assert "dead_load_wall" in inputs
    assert "live_load_roof" in inputs
    assert inputs["live_load_roof"] >= 0.0


@pytest.mark.usefixtures("qtbot")
def test_gravity_tab_load_inputs_reflect_state(qtbot):
    from portal_frame.gui_qt.tabs.gravity_tab import GravityTab
    tab = GravityTab()
    qtbot.addWidget(tab)
    tab.dead_roof.set("0.4")
    tab.dead_wall.set("0.2")
    tab.live_roof.set("0.6")
    inputs = tab.get_inputs()
    assert inputs["dead_load_roof"] == 0.4
    assert inputs["dead_load_wall"] == 0.2
    assert inputs["live_load_roof"] == 0.6


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_has_building_depth_and_roof_type(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    assert hasattr(tab, "building_depth")
    assert hasattr(tab, "roof_type")
    inputs = tab.get_inputs()
    assert "building_depth" in inputs
    assert "roof_type" in inputs
    assert inputs["roof_type"] in ("gable", "mono")
