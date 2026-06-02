"""Tests for Qt auto-restore (M6.3c)."""
from __future__ import annotations

import json

import pytest

from portal_frame.gui_qt.app import PortalFrameQtApp
from portal_frame.gui_qt.persistence import (
    LAST_SESSION_QT_FILENAME,
    write_last_session_qt,
    try_restore_qt,
)


@pytest.mark.usefixtures("qtbot")
def test_close_writes_last_session(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_FRAME_DIR", str(tmp_path))
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    win.frame_tab.span.set("19.0")
    win.close()
    target = tmp_path / LAST_SESSION_QT_FILENAME
    assert target.exists()
    data = json.loads(target.read_text())
    assert data["geometry"]["span"] == 19.0


@pytest.mark.usefixtures("qtbot")
def test_startup_restores_last_session(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_FRAME_DIR", str(tmp_path))
    (tmp_path / LAST_SESSION_QT_FILENAME).write_text(json.dumps({
        "version": 1,
        "geometry": {
            "span": 26.0, "eave_height": 5.0, "roof_pitch": 10.0,
            "roof_pitch_2": 10.0, "bay_spacing": 6.0,
            "roof_type": "gable", "building_depth": 30.0,
        },
        "sections": {}, "supports": {}, "loads": {},
    }))
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    # QTimer.singleShot(0) fires after event loop — need to process events.
    qtbot.wait(50)
    assert win.frame_tab.get_inputs()["span"] == 26.0


@pytest.mark.usefixtures("qtbot")
def test_startup_tolerates_missing_session(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_FRAME_DIR", str(tmp_path))
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    qtbot.wait(50)
    # No file exists — default span is 20.0.
    assert win.frame_tab.get_inputs()["span"] == 20.0


@pytest.mark.usefixtures("qtbot")
def test_startup_tolerates_corrupt_session(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_FRAME_DIR", str(tmp_path))
    (tmp_path / LAST_SESSION_QT_FILENAME).write_text("not json {{{")
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    qtbot.wait(50)
    # Corrupt JSON — default span preserved.
    assert win.frame_tab.get_inputs()["span"] == 20.0
