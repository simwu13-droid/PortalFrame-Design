"""pytest-qt tests for WorldAnchoredLabel — world→screen projection
of Qt label overlays on the pyvistaqt canvas.
"""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel


def _make_host(qtbot):
    """Build a parent QWidget containing a QtInteractor."""
    host = QWidget()
    host.resize(400, 400)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(0, 0, 0, 0)
    plotter = QtInteractor(host)
    plotter.enable_parallel_projection()
    plotter.view_xy()
    layout.addWidget(plotter)
    qtbot.addWidget(host)
    host.show()
    qtbot.waitExposed(host)
    plotter.render()
    return host, plotter


@pytest.mark.usefixtures("qtbot")
def test_label_positions_at_origin_anchor(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "origin", anchor_xyz=(0.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=False,
    )
    plotter.reset_camera()
    plotter.render()
    label.reposition()
    cx = plotter.width() // 2
    cy = plotter.height() // 2
    lx = label.x() + label.width() // 2
    ly = label.y() + label.height() // 2
    assert abs(lx - cx) < 30, f"label centre x {lx} not near canvas centre {cx}"
    assert abs(ly - cy) < 30, f"label centre y {ly} not near canvas centre {cy}"
    label.cleanup()


@pytest.mark.usefixtures("qtbot")
def test_label_moves_when_camera_zooms(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "off-centre", anchor_xyz=(5.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=False,
    )
    plotter.reset_camera()
    plotter.render()
    label.reposition()
    x_before = label.x()
    plotter.camera.zoom(2.0)
    plotter.render()
    label.reposition()
    x_after = label.x()
    assert x_after != x_before, (
        f"label x unchanged after zoom: before={x_before} after={x_after}"
    )
    label.cleanup()


@pytest.mark.usefixtures("qtbot")
def test_label_cleanup_is_idempotent(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "t", anchor_xyz=(0.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=False,
    )
    label.cleanup()
    label.cleanup()  # second call must not raise


from PySide6.QtCore import QPoint, Qt


@pytest.mark.usefixtures("qtbot")
def test_label_drag_updates_offset(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "drag", anchor_xyz=(0.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=True,
    )
    plotter.reset_camera()
    plotter.render()
    label.reposition()
    x_before = label.x()
    y_before = label.y()
    centre = QPoint(label.width() // 2, label.height() // 2)
    qtbot.mousePress(label, Qt.MouseButton.LeftButton, pos=centre)
    qtbot.mouseMove(label, pos=centre + QPoint(30, 20))
    qtbot.mouseRelease(label, Qt.MouseButton.LeftButton, pos=centre + QPoint(30, 20))
    assert label.x() == x_before + 30
    assert label.y() == y_before + 20
    # Offset persists across re-render
    plotter.render()
    label.reposition()
    assert label.x() == x_before + 30
    assert label.y() == y_before + 20
    label.cleanup()


@pytest.mark.usefixtures("qtbot")
def test_label_non_draggable_ignores_mouse(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "fixed", anchor_xyz=(0.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=False,
    )
    plotter.reset_camera()
    plotter.render()
    label.reposition()
    x_before = label.x()
    centre = QPoint(label.width() // 2, label.height() // 2)
    qtbot.mousePress(label, Qt.MouseButton.LeftButton, pos=centre)
    qtbot.mouseMove(label, pos=centre + QPoint(30, 0))
    qtbot.mouseRelease(label, Qt.MouseButton.LeftButton, pos=centre + QPoint(30, 0))
    assert label.x() == x_before  # position unchanged
    label.cleanup()
