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


from portal_frame.gui_qt.dialogs.wall_builders import build_walls_page
from portal_frame.gui_qt.dialogs.roof_builders import build_roof_page


@pytest.mark.usefixtures("qtbot")
def test_populate_sets_windward_and_leeward(qtbot):
    p = WindSurfacePanel(get_wind_params_fn=lambda: {
        "qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
        "cpi_uplift": 0.2, "cpi_downward": -0.3})
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    build_roof_page(p, p._sub_tabs["Roof"])
    p.populate({
        "walls": {"windward_cpe": 0.8, "leeward_cpe": -0.5,
                  "side_zones": []},
        "roof": {"type": "zones", "left_uniform": None, "right_uniform": None},
        "building_depth": 30.0,
    })
    assert p._wall_vars["windward_cpe"].get() == "0.8"
    assert p._wall_vars["leeward_cpe"].get() == "-0.5"


@pytest.mark.usefixtures("qtbot")
def test_recalc_pressures_writes_pnet_labels(qtbot):
    p = WindSurfacePanel(get_wind_params_fn=lambda: {
        "qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
        "cpi_uplift": 0.2, "cpi_downward": -0.3})
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    build_roof_page(p, p._sub_tabs["Roof"])
    p._wall_vars["windward_cpe"].set("0.7")
    qtbot.wait(20)  # let QTimer.singleShot fire
    # Cfig = 0.7*1*0.8 - 0.2*1.0 = 0.36; pnet = 0.36 * 1.2 = 0.432
    lbl = p._pnet_labels["wall_windward_uplift"]
    assert "0.43" in lbl.text() or "+0.43" in lbl.text()


@pytest.mark.usefixtures("qtbot")
def test_get_surface_data_round_trip(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    build_roof_page(p, p._sub_tabs["Roof"])
    p._wall_vars["windward_cpe"].set("0.8")
    sd = p.get_surface_data()
    assert sd["windward_cpe"] == pytest.approx(0.8)


@pytest.mark.usefixtures("qtbot")
def test_editor_state_round_trip(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    build_roof_page(p, p._sub_tabs["Roof"])
    p._wall_vars["windward_cpe"].set("0.9")
    state = p.get_editor_state()
    p._wall_vars["windward_cpe"].set("0.1")
    p.set_editor_state(state)
    assert p._wall_vars["windward_cpe"].get() == "0.9"
