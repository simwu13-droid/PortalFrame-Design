"""Tests for roof_builders (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.dialogs.roof_builders import (
    build_roof_page, rebuild_roof_table,
)
from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel


@pytest.mark.usefixtures("qtbot")
def test_roof_page_builds_with_no_geometry(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_roof_page(p, p._sub_tabs["Roof"])
    keys = list(p._roof_vars.keys())
    assert any(k.startswith("roof_left_") for k in keys)
    assert any(k.startswith("roof_right_") for k in keys)


@pytest.mark.usefixtures("qtbot")
def test_rebuild_transverse_uses_roof_trans_keys(qtbot):
    p = WindSurfacePanel(get_geometry_fn=lambda: {"h": 6.0, "span": 20.0, "length": 30.0})
    qtbot.addWidget(p)
    build_roof_page(p, p._sub_tabs["Roof"])
    rebuild_roof_table(p, "transverse", case_name="W5")
    assert any(k.startswith("roof_trans_") for k in p._roof_vars)


@pytest.mark.usefixtures("qtbot")
def test_rebuild_crosswind_LR_vs_RL_keys_same_shape(qtbot):
    p = WindSurfacePanel(get_geometry_fn=lambda: {"h": 6.0, "span": 20.0, "length": 30.0})
    qtbot.addWidget(p)
    build_roof_page(p, p._sub_tabs["Roof"])
    rebuild_roof_table(p, "crosswind", case_name="W1")
    n_lr = sum(1 for k in p._roof_vars if k.endswith("_ka"))
    rebuild_roof_table(p, "crosswind", case_name="W3")
    n_rl = sum(1 for k in p._roof_vars if k.endswith("_ka"))
    assert n_lr == n_rl


@pytest.mark.usefixtures("qtbot")
def test_roof_change_schedules_recalc(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_roof_page(p, p._sub_tabs["Roof"])
    sink = []
    p.surface_changed.connect(lambda: sink.append(1))
    first_ka = next(k for k in p._roof_vars if k.endswith("_ka"))
    p._roof_vars[first_ka].set("0.7")
    qtbot.wait(20)
    assert sink
