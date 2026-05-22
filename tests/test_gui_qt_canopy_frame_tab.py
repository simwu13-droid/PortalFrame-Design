# tests/test_gui_qt_canopy_frame_tab.py
"""M7 — canopy Frame-tab inputs."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.widgets.canopy_inputs import CanopyInputs
from portal_frame.models.geometry import CanopyConfig


def test_canopy_inputs_disabled_by_default(qtbot):
    w = CanopyInputs(side="left", section_names=["63020N"])
    qtbot.addWidget(w)
    cfg = w.get_config()
    assert isinstance(cfg, CanopyConfig)
    assert cfg.enabled is False


def test_canopy_inputs_enable_exposes_fields_and_config(qtbot):
    w = CanopyInputs(side="left", section_names=["63020N", "50020"])
    qtbot.addWidget(w)
    w.enable_check.setChecked(True)
    w.attach_height.set("5.0")
    w.projection.set("2.4")
    w.pitch.set("5.0")
    w.section.set("50020")
    w.le_factor.set("1.0")
    cfg = w.get_config()
    assert cfg.enabled is True
    assert cfg.attach_height == pytest.approx(5.0)
    assert cfg.projection == pytest.approx(2.4)
    assert cfg.pitch_deg == pytest.approx(5.0)
    assert cfg.section_name == "50020"
    assert cfg.le_factor == pytest.approx(1.0)


def test_canopy_inputs_tip_height_label(qtbot):
    w = CanopyInputs(side="left", section_names=["63020N"])
    qtbot.addWidget(w)
    w.enable_check.setChecked(True)
    w.attach_height.set("6.0")
    w.projection.set("2.0")
    w.pitch.set("0.0")            # flat → tip_height == attach_height
    w.refresh_tip_label()
    assert "6.00" in w.tip_label.text()


def test_frame_tab_get_inputs_includes_canopy(qtbot):
    from portal_frame.gui_qt.tabs.frame_tab import FrameTab
    ft = FrameTab(sections=["63020N", "50020"])
    qtbot.addWidget(ft)
    ft.canopy_left.enable_check.setChecked(True)
    ft.canopy_left.attach_height.set("5.0")
    ft.canopy_left.projection.set("2.4")
    ft.canopy_left.section.set("50020")
    inputs = ft.get_inputs()
    cfg = inputs["canopy_left"]
    assert cfg is not None and cfg.enabled is True
    assert cfg.attach_height == 5.0
    assert inputs["canopy_right"] is None or inputs["canopy_right"].enabled is False
