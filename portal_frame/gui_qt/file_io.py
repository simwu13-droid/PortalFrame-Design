"""File menu handlers for PortalFrameQtApp.

Free functions that accept ``app`` as their first argument so the logic
lives outside app.py without a heavyweight controller class. Import with
an alias in app.py:

    from portal_frame.gui_qt import file_io as _file_io
"""
from __future__ import annotations

import json
import os

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFileDialog

from portal_frame.gui_qt.persistence import (
    add_recent_qt,
    apply_config_qt,
    collect_config_qt,
    load_recent_qt,
)
from portal_frame.io.reactions_csv import write_reactions_csv
from portal_frame.io.spacegass_writer import SpaceGassWriter


def on_open(app) -> None:
    path, _ = QFileDialog.getOpenFileName(app, "Open Configuration", "", "JSON (*.json)")
    if path:
        open_recent(app, path)


def on_save_as(app) -> None:
    span_text = app.frame_tab.span.text()
    default_name = f"portal_{span_text}m.json"
    path, _ = QFileDialog.getSaveFileName(
        app, "Save Configuration", default_name, "JSON (*.json)")
    if not path:
        return
    cfg = collect_config_qt(app)
    try:
        with open(path, "w") as f:
            json.dump(cfg, f, indent=2)
        add_recent_qt(path)
        app._current_path = path
        app.statusBar().showMessage(f"Saved: {os.path.basename(path)}")
    except OSError as e:
        app.statusBar().showMessage(f"Save failed: {e}")


def on_save(app) -> None:
    if not getattr(app, "_current_path", None):
        return on_save_as(app)
    cfg = collect_config_qt(app)
    try:
        with open(app._current_path, "w") as f:
            json.dump(cfg, f, indent=2)
        add_recent_qt(app._current_path)
        app.statusBar().showMessage(f"Saved: {os.path.basename(app._current_path)}")
    except OSError as e:
        app.statusBar().showMessage(f"Save failed: {e}")


def open_recent(app, path: str) -> None:
    app._should_auto_restore = False
    try:
        with open(path, "r") as f:
            cfg = json.load(f)
        apply_config_qt(app, cfg)
        add_recent_qt(path)
        app._current_path = path
        app.statusBar().showMessage(f"Loaded: {os.path.basename(path)}")
        app._on_render()
    except Exception as e:  # noqa: BLE001
        app.statusBar().showMessage(f"Open failed: {e}")


def on_export_spacegass(app) -> None:
    if not app._last_request:
        app.statusBar().showMessage("Export failed: render frame first")
        return
    span_text = app.frame_tab.span.text()
    eave_text = app.frame_tab.eave.text()
    default_name = f"portal_{span_text}m_{eave_text}m.txt"
    path, _ = QFileDialog.getSaveFileName(
        app, "Export to SpaceGass", default_name, "SpaceGass v14 (*.txt)")
    if not path:
        return
    try:
        req = app._last_request
        writer = SpaceGassWriter(
            topology=req.topology,
            column_section=req.column_section,
            rafter_section=req.rafter_section,
            supports=req.supports,
            loads=req.load_input,
            span=req.span,
            eave_height=req.eave_height,
            roof_pitch=req.roof_pitch,
            bay_spacing=req.bay_spacing,
            geometry=None,
        )
        with open(path, "w") as f:
            f.write(writer.write())
        app.statusBar().showMessage(f"Exported: {os.path.basename(path)}")
    except Exception as e:  # noqa: BLE001
        app.statusBar().showMessage(f"Export failed: {e}")


def on_export_csv(app) -> None:
    if not app._last_output:
        app.statusBar().showMessage("Export failed: run analysis first")
        return
    span_text = app.frame_tab.span.text()
    eave_text = app.frame_tab.eave.text()
    default_name = f"reactions_{span_text}m_{eave_text}m.csv"
    path, _ = QFileDialog.getSaveFileName(
        app, "Export Reactions CSV", default_name, "CSV (*.csv)")
    if not path:
        return
    try:
        write_reactions_csv(path, app._last_output)
        app.statusBar().showMessage(f"Exported: {os.path.basename(path)}")
    except Exception as e:  # noqa: BLE001
        app.statusBar().showMessage(f"Export failed: {e}")


def refresh_recent_menu(app) -> None:
    app._recent_menu.clear()
    recent = load_recent_qt()
    if not recent:
        act = QAction("(no recent files)", app)
        act.setEnabled(False)
        app._recent_menu.addAction(act)
        return
    for path in recent:
        act = QAction(os.path.basename(path), app)
        act.setToolTip(path)
        act.triggered.connect(lambda _, p=path: open_recent(app, p))
        app._recent_menu.addAction(act)
