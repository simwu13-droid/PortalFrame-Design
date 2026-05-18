"""Tests for WindSurfacePanel (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel


@pytest.mark.usefixtures("qtbot")
def test_panel_constructs(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    assert p._wall_vars == {}
    assert p._roof_vars == {}
    assert p._roof_edits == {}
    assert p._active_case is None


@pytest.mark.usefixtures("qtbot")
def test_panel_has_eight_case_buttons(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    for name in ("W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8"):
        assert name in p._case_btns


@pytest.mark.usefixtures("qtbot")
def test_panel_has_walls_and_roof_sub_tabs(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    assert "Walls" in p._sub_tabs
    assert "Roof" in p._sub_tabs
    assert p._active_sub == "Walls"


@pytest.mark.usefixtures("qtbot")
def test_panel_select_case_toggles_active(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    p._select_case("W1")
    assert p._active_case == "W1"
    p._select_case("W1")  # second click clears
    assert p._active_case is None


@pytest.mark.usefixtures("qtbot")
def test_panel_select_case_emits_signal(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    sink = []
    p.case_selected.connect(lambda n: sink.append(n))
    p._select_case("W3")
    assert sink == ["W3"]
    p._select_case("W3")
    assert sink == ["W3", None]


@pytest.mark.usefixtures("qtbot")
def test_panel_add_and_hide_sub_tab(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    page = p.add_sub_tab("Canopy")
    assert "Canopy" in p._sub_tabs
    assert page is p._sub_tabs["Canopy"]
    p.set_sub_tab_visible("Canopy", False)
    assert not p._sub_tab_btns["Canopy"].isVisible()
    p.set_sub_tab_visible("Canopy", True)
    assert p._sub_tab_btns["Canopy"].isVisibleTo(p)
