"""Tests for gui_qt persistence — config collect/apply + recent files (M6.3a)."""
from __future__ import annotations

import json
import os

import pytest

from portal_frame.gui_qt.app import PortalFrameQtApp
from portal_frame.gui_qt.persistence import (
    apply_config_qt,
    collect_config_qt,
    load_recent_qt,
    save_recent_qt,
    add_recent_qt,
    RECENT_QT_FILENAME,
    LAST_SESSION_QT_FILENAME,
)


@pytest.mark.usefixtures("qtbot")
def test_collect_then_apply_roundtrip(qtbot):
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    win.frame_tab.span.set("18.5")
    win.frame_tab.eave.set("6.5")
    win.frame_tab.left_base_fixed.setChecked(True)

    cfg = collect_config_qt(win)

    win2 = PortalFrameQtApp()
    qtbot.addWidget(win2)
    apply_config_qt(win2, cfg)

    inputs = win2.frame_tab.get_inputs()
    assert inputs["span"] == 18.5
    assert inputs["eave_height"] == 6.5
    assert inputs["left_base"] == "fixed"


def test_recent_files_capped_at_10(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_FRAME_DIR", str(tmp_path))
    for i in range(12):
        p = tmp_path / f"frame_{i}.json"
        p.write_text("{}")
        add_recent_qt(str(p))
    recent = load_recent_qt()
    assert len(recent) == 10
    assert recent[0].endswith("frame_11.json")
    assert recent[-1].endswith("frame_2.json")


def test_recent_files_dedupe(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_FRAME_DIR", str(tmp_path))
    p = tmp_path / "frame.json"
    p.write_text("{}")
    add_recent_qt(str(p))
    add_recent_qt(str(p))
    add_recent_qt(str(p))
    assert load_recent_qt() == [str(p)]


def test_recent_files_filters_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_FRAME_DIR", str(tmp_path))
    existing = tmp_path / "real.json"
    existing.write_text("{}")
    missing = tmp_path / "gone.json"
    save_recent_qt([str(missing), str(existing)])
    recent = load_recent_qt()
    assert recent == [str(existing)]


@pytest.mark.usefixtures("qtbot")
def test_canopy_keys_ignored_on_apply(qtbot):
    """apply_config_qt must tolerate canopy_left / canopy_right silently."""
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    apply_config_qt(win, {
        "version": 1,
        "geometry": {
            "span": 14.0, "eave_height": 5.5, "roof_pitch": 7.0,
            "roof_pitch_2": 7.0, "bay_spacing": 6.0, "roof_type": "gable",
            "building_depth": 30.0,
        },
        "canopy_left":  {"enabled": True, "attach_height": 4.0},
        "canopy_right": {"enabled": False},
    })
    assert win.frame_tab.get_inputs()["span"] == 14.0
