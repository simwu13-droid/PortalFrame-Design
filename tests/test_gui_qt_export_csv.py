"""Tests for reactions CSV export action (M6.6)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.app import PortalFrameQtApp


@pytest.mark.usefixtures("qtbot")
def test_csv_action_disabled_before_analyse(qtbot):
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    assert win._export_csv_action.isEnabled() is False


@pytest.mark.usefixtures("qtbot")
def test_csv_export_invokes_write_reactions_csv(qtbot, tmp_path, monkeypatch):
    from portal_frame.gui_qt import app as app_mod

    captured: dict = {}

    def fake_write(path, output):
        captured["path"] = path
        captured["output"] = output

    from portal_frame.gui_qt import file_io as file_io_mod
    monkeypatch.setattr(file_io_mod, "write_reactions_csv", fake_write)
    target = tmp_path / "r.csv"
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getSaveFileName",
        lambda *a, **k: (str(target), "CSV (*.csv)"),
    )

    sentinel = object()
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    win._export_csv_action.setEnabled(True)
    win._last_output = sentinel
    win._on_export_csv()

    assert captured.get("path") == str(target)
    assert captured.get("output") is sentinel
