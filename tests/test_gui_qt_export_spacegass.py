"""Tests for SpaceGass export action (M6.4)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.app import PortalFrameQtApp


@pytest.mark.usefixtures("qtbot")
def test_export_action_enabled_before_analyse(qtbot):
    """Fix 11: SpaceGass export is always available (only needs a render, not analysis)."""
    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    # SG export is always enabled — it uses _last_request set on first render.
    assert win._export_spacegass_action.isEnabled() is True


def _make_fake_run():
    """Return a fake run_pynite_analysis function with fully-formed stub output."""
    class _FakeReaction:
        fx = 0.0
        fy = 0.0

    class _FakeCaseResult:
        reactions = {1: _FakeReaction()}
        members = {}
        nodes = {}

    class _Stub:
        case_results = {"G": _FakeCaseResult()}
        combo_results = {}
        combo_descriptions = {}
        uls_envelope_curves = {}
        sls_envelope_curves = {}
        sls_wind_only_envelope_curves = {}
        design_checks = []
        sls_checks = []

    def fake_run(req):
        return _Stub()

    return fake_run


@pytest.mark.usefixtures("qtbot")
def test_export_action_enabled_after_analyse(qtbot, monkeypatch):
    from portal_frame.gui_qt import app as app_mod

    monkeypatch.setattr(app_mod, "run_pynite_analysis", _make_fake_run())

    win = PortalFrameQtApp()
    qtbot.addWidget(win)
    win._on_analyse()
    assert win._export_spacegass_action.isEnabled() is True


@pytest.mark.usefixtures("qtbot")
def test_export_constructs_writer_with_correct_signature(qtbot, tmp_path, monkeypatch):
    """Verify write() returns string; caller writes to disk."""
    from portal_frame.gui_qt import app as app_mod
    from portal_frame.gui_qt.analysis_runner import build_request
    from portal_frame.io.section_library import load_all_sections

    captured: dict = {}

    class _FakeWriter:
        def __init__(self, topology, column_section, rafter_section,
                     supports, loads, span, eave_height, roof_pitch,
                     bay_spacing, geometry=None):
            captured["span"] = span
            captured["eave_height"] = eave_height
            captured["topology"] = topology

        def write(self) -> str:
            captured["wrote"] = True
            return "SPACE GASS Text File - Version 1420\n"

    from portal_frame.gui_qt import file_io as file_io_mod
    monkeypatch.setattr(file_io_mod, "SpaceGassWriter", _FakeWriter)
    target = tmp_path / "out.txt"
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getSaveFileName",
        lambda *a, **k: (str(target), "SpaceGass (*.txt)"),
    )

    win = PortalFrameQtApp()
    qtbot.addWidget(win)

    # Build a real AnalysisRequest and inject it directly — avoids relying on
    # the full _on_analyse event chain (which may reset _last_request via
    # deferred Qt timers between calls in the test environment).
    sections = load_all_sections()
    first_sec = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=first_sec, rafter_section_name=first_sec,
        sections=sections,
    )
    win._last_request = req  # inject directly as _on_analyse would set it

    win._on_export_spacegass()

    status = win.statusBar().currentMessage()
    assert target.exists(), f"target not written; status={status!r}; captured={captured!r}"
    assert target.read_text().startswith("SPACE GASS")
    assert captured.get("wrote") is True
    assert captured.get("span", 0) > 0
