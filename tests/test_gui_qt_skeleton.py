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


@pytest.mark.usefixtures("qtbot")
def test_canvas_uses_themed_background(qtbot):
    from portal_frame.gui_qt.theme import COLORS

    window = PortalFrameQtApp()
    qtbot.addWidget(window)
    # PyVista stores background colour as an (r, g, b) tuple of floats [0..1].
    actual = window.plotter.background_color
    # Parse hex "#rrggbb" -> (r/255, g/255, b/255)
    hex_str = COLORS["canvas_bg"].lstrip("#")
    expected_rgb = tuple(int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    for a, e in zip(actual, expected_rgb):
        assert abs(a - e) < 0.01, f"channel mismatch: {actual} vs {expected_rgb}"
