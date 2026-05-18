"""Tests for WindTab (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.wind_tab import WindTab


def _provider():
    """Stub geometry provider — 20×30m gable frame, eave 6m, 10° pitch."""
    return {
        "span": 20.0, "eave_height": 6.0,
        "roof_pitch": 10.0, "roof_pitch_2": 10.0,
        "building_depth": 30.0, "roof_type": "gable",
    }


@pytest.mark.usefixtures("qtbot")
def test_wind_tab_constructs_with_defaults(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    p = t.get_params()
    assert p["qu"] == pytest.approx(1.2)
    assert p["qs"] == pytest.approx(0.9)
    assert p["kc_e"] == pytest.approx(0.8)
    assert p["kc_i"] == pytest.approx(1.0)
    assert p["cpi_uplift"] == pytest.approx(0.2)
    assert p["cpi_downward"] == pytest.approx(-0.3)


@pytest.mark.usefixtures("qtbot")
def test_auto_generate_populates_panel(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    t.auto_generate()
    assert t.panel._wall_vars["windward_cpe"].get() == "0.7"


@pytest.mark.usefixtures("qtbot")
def test_get_wind_cases_returns_eight_after_auto(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    t.auto_generate()
    cases = t.get_wind_cases()
    assert len(cases) == 8
    assert [c.name for c in cases] == [f"W{i}" for i in range(1, 9)]


@pytest.mark.usefixtures("qtbot")
def test_cases_changed_fires_on_auto_generate(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    sink = []
    t.cases_changed.connect(lambda: sink.append(1))
    t.auto_generate()
    assert sink


@pytest.mark.usefixtures("qtbot")
def test_case_selection_signal_re_emitted(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    t.auto_generate()
    sink = []
    t.case_selected.connect(lambda name: sink.append(name))
    t.panel._select_case("W2")
    assert sink == ["W2"]


# ----- Task 10: Canopy sub-tab -----


@pytest.mark.usefixtures("qtbot")
def test_canopy_subtab_hidden_by_default(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    # Canopy sub-tab should exist in panel but be hidden
    assert "Canopy" in t.panel._sub_tabs
    assert not t.panel._sub_tab_btns["Canopy"].isVisibleTo(t.panel)


@pytest.mark.usefixtures("qtbot")
def test_enable_canopy_shows_subtab(qtbot):
    from portal_frame.models.geometry import CanopyConfig
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.5, pitch_deg=5.0)
    t.enable_canopy("left", cfg)
    assert t.panel._sub_tab_btns["Canopy"].isVisibleTo(t.panel)


@pytest.mark.usefixtures("qtbot")
def test_canopy_auto_generate_populates_cpn_rows(qtbot):
    from portal_frame.models.geometry import CanopyConfig
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.5, pitch_deg=5.0)
    t.enable_canopy("left", cfg)
    rows = t._canopy_cpn_vars["left"]
    for k in ("normal_up_ka", "normal_up_cpn",
               "normal_dn_ka", "normal_dn_cpn",
               "parallel_ka", "parallel_cpn"):
        assert k in rows
