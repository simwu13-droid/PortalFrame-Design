"""Smoke tests for the Qt GUI skeleton.

These tests run under pytest-qt. They MUST stay light — heavier UI
testing is deferred to per-tab tests in later milestones.
"""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.app import PortalFrameQtApp, TAB_NAMES


@pytest.mark.usefixtures("qtbot")
def test_window_constructs_and_has_expected_tabs(qtbot):
    window = PortalFrameQtApp()
    qtbot.addWidget(window)

    assert window.tabs.count() == len(TAB_NAMES)
    for i, expected in enumerate(TAB_NAMES):
        assert window.tabs.tabText(i) == expected

    assert window.statusBar().currentMessage() == "Ready"


@pytest.mark.usefixtures("qtbot")
def test_canvas_is_attached_and_uses_parallel_projection(qtbot):
    window = PortalFrameQtApp()
    qtbot.addWidget(window)

    assert window.plotter is not None
    # parallel projection is the M0 requirement — 2D view of XY plane
    assert window.plotter.camera.GetParallelProjection() == 1
