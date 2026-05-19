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
