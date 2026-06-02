"""Tests for EarthquakeTab (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.earthquake_tab import EarthquakeTab
from portal_frame.models.loads import EarthquakeInputs


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_disabled_returns_none(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    assert t.get_inputs() is None
    assert t.enabled.isChecked() is False


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_enabled_returns_inputs(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    eq = t.get_inputs()
    assert isinstance(eq, EarthquakeInputs)
    # Wellington is the default location -> Z=0.40
    assert eq.Z == pytest.approx(0.40)
    assert eq.soil_class == "C"
    assert eq.mu == pytest.approx(1.25)
    assert eq.Sp == pytest.approx(0.925)
    assert eq.R_uls == pytest.approx(1.0)
    assert eq.R_sls == pytest.approx(0.25)


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_location_change_updates_Z(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.location.set("Auckland")
    assert t.Z.get() == pytest.approx(0.13)


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_ductility_preset_updates_mu_Sp(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.ductility.set("Limited ductile (mu=2.0, Sp=0.7)")
    assert t.mu.get() == pytest.approx(2.0)
    assert t.Sp.get() == pytest.approx(0.7)


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_inputs_changed_fires_on_enable(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    sink = []
    t.inputs_changed.connect(lambda: sink.append(1))
    t.enabled.setChecked(True)
    assert sink


from portal_frame.models.geometry import PortalFrameGeometry


def _geom():
    return PortalFrameGeometry(
        span=20.0, eave_height=6.0,
        roof_pitch=10.0, roof_pitch_2=10.0,
        bay_spacing=6.0, roof_type="gable",
    )


def _loads():
    return {"dead_load_roof": 0.20, "dead_load_wall": 0.10}


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_results_show_calculated_values(qtbot):
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_geom)
    t.set_loads_provider(_loads)
    t.enabled.setChecked(True)
    text = t.results_label.text()
    assert "T1 =" in text
    assert "Cd(T1) ULS =" in text
    assert "V_uls =" in text
    assert "F_node ULS =" in text


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_results_include_crane_seismic_when_provider_returns_crane(qtbot):
    from portal_frame.models.crane import CraneInputs
    t = EarthquakeTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_geom)
    t.set_loads_provider(_loads)
    t.set_crane_provider(lambda: CraneInputs(
        dead_left=10.0, dead_right=10.0,
        live_left=5.0, live_right=5.0,
    ))
    t.enabled.setChecked(True)
    text = t.results_label.text()
    assert "Crane seismic" in text
    assert "F_crane ULS" in text
