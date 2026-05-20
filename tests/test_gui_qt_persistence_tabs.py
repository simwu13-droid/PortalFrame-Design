"""Round-trip tests for Wind / EQ / Crane tab state via get_state/set_state (M6.3a)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.wind_tab import WindTab
from portal_frame.gui_qt.tabs.earthquake_tab import EarthquakeTab
from portal_frame.gui_qt.tabs.crane_tab import CraneTab


@pytest.mark.usefixtures("qtbot")
def test_wind_tab_state_roundtrip(qtbot):
    a = WindTab()
    qtbot.addWidget(a)
    state_a = a.get_state()
    b = WindTab()
    qtbot.addWidget(b)
    b.set_state(state_a)
    assert b.get_state() == state_a


@pytest.mark.usefixtures("qtbot")
def test_eq_tab_state_roundtrip(qtbot):
    a = EarthquakeTab()
    qtbot.addWidget(a)
    state_a = a.get_state()
    b = EarthquakeTab()
    qtbot.addWidget(b)
    b.set_state(state_a)
    assert b.get_state() == state_a


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_state_roundtrip(qtbot):
    a = CraneTab()
    qtbot.addWidget(a)
    state_a = a.get_state()
    b = CraneTab()
    qtbot.addWidget(b)
    b.set_state(state_a)
    assert b.get_state() == state_a
