"""Tests for CombosTab (M6.5)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.combos_tab import CombosTab


@pytest.mark.usefixtures("qtbot")
def test_default_table_empty(qtbot):
    tab = CombosTab()
    qtbot.addWidget(tab)
    assert tab.table.rowCount() == 0


@pytest.mark.usefixtures("qtbot")
def test_set_combos_populates_rows(qtbot):
    tab = CombosTab()
    qtbot.addWidget(tab)
    tab.set_combos({"ULS-1": "1.35G", "ULS-2": "1.2G + 1.5Q", "SLS-1": "G + 0.7Q"})
    assert tab.table.rowCount() == 3
    assert tab.table.item(0, 0).text() == "ULS-1"
    assert tab.table.item(0, 1).text() == "1.35G"
    assert tab.table.item(0, 2).text() == "ULS-GQ"


@pytest.mark.usefixtures("qtbot")
def test_selecting_row_emits_combo_selected(qtbot):
    tab = CombosTab()
    qtbot.addWidget(tab)
    tab.set_combos({"ULS-1": "1.35G", "SLS-1": "G"})
    with qtbot.waitSignal(tab.combo_selected, timeout=1000) as blocker:
        tab.table.selectRow(1)
    assert blocker.args == ["SLS-1"]


@pytest.mark.usefixtures("qtbot")
def test_clear_combos_empties_table(qtbot):
    tab = CombosTab()
    qtbot.addWidget(tab)
    tab.set_combos({"ULS-1": "1.35G"})
    tab.clear_combos()
    assert tab.table.rowCount() == 0
