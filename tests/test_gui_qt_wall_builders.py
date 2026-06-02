"""Tests for wall_builders (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.dialogs.wall_builders import build_walls_page
from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel


@pytest.mark.usefixtures("qtbot")
def test_walls_registers_windward_and_leeward_vars(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    walls_page = p._sub_tabs["Walls"]
    build_walls_page(p, walls_page)
    assert "windward_ka" in p._wall_vars
    assert "windward_cpe" in p._wall_vars
    assert "leeward_ka" in p._wall_vars
    assert "leeward_cpe" in p._wall_vars


@pytest.mark.usefixtures("qtbot")
def test_walls_registers_four_side_zones(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    for i in range(4):
        assert f"side_{i}_ka" in p._wall_vars
        assert f"side_{i}_cpe" in p._wall_vars


@pytest.mark.usefixtures("qtbot")
def test_walls_label_dicts_populated(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    for env in ("uplift", "downward"):
        assert f"wall_windward_{env}" in p._cfig_labels
        assert f"wall_windward_{env}" in p._pnet_labels
        assert f"wall_leeward_{env}" in p._cfig_labels


@pytest.mark.usefixtures("qtbot")
def test_walls_var_change_schedules_recalc(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    sink = []
    p.surface_changed.connect(lambda: sink.append(1))
    p._wall_vars["windward_cpe"].set("0.9")
    qtbot.wait(20)
    assert sink, "surface_changed should fire after Ka/Cp,e edit"
