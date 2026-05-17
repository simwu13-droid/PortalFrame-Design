"""Smoke tests for the Qt GUI skeleton — updated for M2 vertical slice."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.app import PortalFrameQtApp, TAB_NAMES


@pytest.mark.usefixtures("qtbot")
def test_window_constructs_and_has_expected_tabs(qtbot):
    from portal_frame.gui_qt.tabs.frame_tab import FrameTab

    window = PortalFrameQtApp()
    qtbot.addWidget(window)

    assert window.tabs.count() == len(TAB_NAMES)
    for i, expected in enumerate(TAB_NAMES):
        assert window.tabs.tabText(i) == expected

    # Frame tab is now the M2 FrameTab widget; others are still placeholders.
    assert isinstance(window.tabs.widget(0), FrameTab)
    assert window.statusBar().currentMessage() == "Ready"


@pytest.mark.usefixtures("qtbot")
def test_canvas_is_attached_and_uses_parallel_projection(qtbot):
    from portal_frame.gui_qt.canvas.frame_canvas import FrameCanvas

    window = PortalFrameQtApp()
    qtbot.addWidget(window)

    assert isinstance(window.canvas, FrameCanvas)
    assert window.canvas.plotter is not None
    assert window.canvas.plotter.camera.GetParallelProjection() == 1


@pytest.mark.usefixtures("qtbot")
def test_canvas_uses_themed_background(qtbot):
    from portal_frame.gui_qt.theme import COLORS

    window = PortalFrameQtApp()
    qtbot.addWidget(window)
    actual = window.canvas.plotter.background_color
    hex_str = COLORS["canvas_bg"].lstrip("#")
    expected_rgb = tuple(int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    for a, e in zip(actual, expected_rgb):
        assert abs(a - e) < 0.01
