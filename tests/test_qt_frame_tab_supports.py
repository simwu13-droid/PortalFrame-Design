"""Tests for FrameTab SUPPORTS section — base supports inputs (M6.1)."""
from __future__ import annotations
import pytest
from portal_frame.gui_qt.tabs.frame_tab import FrameTab
from portal_frame.models.supports import SupportCondition


@pytest.mark.usefixtures("qtbot")
def test_default_supports_are_pinned(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    inputs = tab.get_inputs()
    assert inputs["left_base"] == "pinned"
    assert inputs["right_base"] == "pinned"
    assert inputs["fixity_percent"] == 0.0
    assert inputs["sls_partial_only"] is True


@pytest.mark.usefixtures("qtbot")
def test_select_fixed_left(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    tab.left_base_fixed.setChecked(True)
    inputs = tab.get_inputs()
    assert inputs["left_base"] == "fixed"
    assert inputs["right_base"] == "pinned"


@pytest.mark.usefixtures("qtbot")
def test_partial_enables_fixity_entry(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    assert tab.fixity_pct.edit.isEnabled() is False
    tab.left_base_partial.setChecked(True)
    assert tab.fixity_pct.edit.isEnabled() is True
    tab.left_base_pinned.setChecked(True)
    assert tab.fixity_pct.edit.isEnabled() is False


@pytest.mark.usefixtures("qtbot")
def test_fixity_clamped_0_100(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    tab.left_base_partial.setChecked(True)
    tab.fixity_pct.set("150")
    tab.fixity_pct.edit.editingFinished.emit()
    assert tab.fixity_pct.text() == "100"
    assert tab.get_inputs()["fixity_percent"] == 100.0
    tab.fixity_pct.set("-5")
    tab.fixity_pct.edit.editingFinished.emit()
    assert tab.fixity_pct.text() == "0"
    assert tab.get_inputs()["fixity_percent"] == 0.0


@pytest.mark.usefixtures("qtbot")
def test_sls_partial_only_default_and_toggle(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    assert tab.sls_partial_only.isChecked() is True
    assert tab.get_inputs()["sls_partial_only"] is True
    tab.sls_partial_only.setChecked(False)
    assert tab.get_inputs()["sls_partial_only"] is False


@pytest.mark.usefixtures("qtbot")
def test_support_change_emits_render_requested(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    with qtbot.waitSignal(tab.render_requested, timeout=1000):
        tab.left_base_fixed.setChecked(True)


@pytest.mark.usefixtures("qtbot")
def test_analyse_builds_support_condition(qtbot, monkeypatch):
    from portal_frame.gui_qt import app as app_mod

    captured: dict = {}
    real_build = app_mod.build_request

    def spy_build_request(**kwargs):
        captured.update(kwargs)
        return real_build(**kwargs)

    monkeypatch.setattr(app_mod, "build_request", spy_build_request)

    def fake_run(req):
        class _FakeReaction:
            fx = 0.0
            fy = 0.0

        class _FakeCaseResult:
            reactions = {1: _FakeReaction()}

        class _Stub:
            case_results = {"G": _FakeCaseResult()}
            combo_results = {}
            combo_descriptions = {}
            uls_envelope_curves = {}
            sls_envelope_curves = {}
            sls_wind_only_envelope_curves = {}
            design_checks = []
            sls_checks = []
        return _Stub()

    monkeypatch.setattr(app_mod, "run_pynite_analysis", fake_run)

    win = app_mod.PortalFrameQtApp()
    qtbot.addWidget(win)

    win.frame_tab.left_base_fixed.setChecked(True)
    win.frame_tab.right_base_partial.setChecked(True)
    win.frame_tab.fixity_pct.set("60")
    win.frame_tab.fixity_pct.edit.editingFinished.emit()
    win.frame_tab.sls_partial_only.setChecked(False)

    win._on_analyse()

    supports = captured.get("supports")
    assert isinstance(supports, SupportCondition)
    assert supports.left_base == "fixed"
    assert supports.right_base == "partial"
    assert supports.fixity_percent == 60.0
    assert supports.sls_partial_only is False
