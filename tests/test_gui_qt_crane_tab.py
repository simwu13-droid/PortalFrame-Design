"""Tests for CraneTab (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.crane_tab import CraneTab
from portal_frame.models.crane import CraneInputs


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_disabled_returns_none(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    assert t.get_inputs() is None
    assert t.enabled.isChecked() is False


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_enabled_returns_defaults(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    c = t.get_inputs()
    assert isinstance(c, CraneInputs)
    assert c.rail_height == pytest.approx(3.0)
    assert c.dead_left == pytest.approx(0.0)
    assert c.dead_right == pytest.approx(0.0)
    assert c.live_left == pytest.approx(0.0)
    assert c.live_right == pytest.approx(0.0)
    assert c.transverse_uls == []
    assert c.transverse_sls == []


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_add_uls_row_appends_combo(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    t.add_uls_row()
    rows = t._uls_rows
    assert len(rows) == 1
    name_edit, left_edit, right_edit = rows[0][1], rows[0][2], rows[0][3]
    assert name_edit.text() == "Hc1"
    left_edit.setText("12.5")
    right_edit.setText("-3.2")
    c = t.get_inputs()
    assert len(c.transverse_uls) == 1
    assert c.transverse_uls[0].name == "Hc1"
    assert c.transverse_uls[0].left == pytest.approx(12.5)
    assert c.transverse_uls[0].right == pytest.approx(-3.2)


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_remove_last_row(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    t.add_uls_row()
    t.add_uls_row()
    t.remove_last_uls_row()
    assert len(t._uls_rows) == 1


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_sls_rows_independent(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    t.add_sls_row()
    t._sls_rows[0][1].setText("Hcs1")
    t._sls_rows[0][2].setText("4.0")
    t._sls_rows[0][3].setText("4.0")
    c = t.get_inputs()
    assert len(c.transverse_sls) == 1
    assert c.transverse_sls[0].name == "Hcs1"
    assert c.transverse_sls[0].left == pytest.approx(4.0)


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_inputs_changed_signal_fires_on_toggle(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    sink = []
    t.inputs_changed.connect(lambda: sink.append(1))
    t.enabled.setChecked(True)
    assert sink


@pytest.mark.usefixtures("qtbot")
def test_crane_tab_remove_last_sls_row(qtbot):
    t = CraneTab()
    qtbot.addWidget(t)
    t.enabled.setChecked(True)
    t.add_sls_row()
    t.add_sls_row()
    t.remove_last_sls_row()
    assert len(t._sls_rows) == 1
