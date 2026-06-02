"""Tests for the File menu (M6.3b)."""
from __future__ import annotations

import json

import pytest

from portal_frame.gui_qt.app import PortalFrameQtApp


@pytest.mark.usefixtures("qtbot")
def test_file_menu_has_expected_actions(qtbot):
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    file_menu_action = next(
        a for a in win.menuBar().actions() if a.text() == "&File"
    )
    titles = {a.text() for a in file_menu_action.menu().actions() if a.text()}
    assert "&Open..." in titles
    assert "&Save" in titles
    assert "Save &As..." in titles
    assert "&Recent Files" in titles
    assert "&Quit" in titles


@pytest.mark.usefixtures("qtbot")
def test_save_as_writes_config(qtbot, tmp_path, monkeypatch):
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    target = tmp_path / "out.json"
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getSaveFileName",
        lambda *a, **k: (str(target), "JSON (*.json)"),
    )
    win.frame_tab.span.set("17.0")
    win._on_save_as()
    assert target.exists()
    data = json.loads(target.read_text())
    assert data["geometry"]["span"] == 17.0


@pytest.mark.usefixtures("qtbot")
def test_open_reads_config(qtbot, tmp_path, monkeypatch):
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    src = tmp_path / "in.json"
    src.write_text(json.dumps({
        "version": 1,
        "geometry": {
            "span": 22.0, "eave_height": 5.5, "roof_pitch": 8.0,
            "roof_pitch_2": 8.0, "bay_spacing": 6.0,
            "roof_type": "gable", "building_depth": 30.0,
        },
        "sections": {}, "supports": {}, "loads": {},
    }))
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName",
        lambda *a, **k: (str(src), "JSON (*.json)"),
    )
    win._on_open()
    assert win.frame_tab.get_inputs()["span"] == 22.0
