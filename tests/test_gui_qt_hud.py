"""Tests for gui_qt.canvas.hud — overlay toolbar widget."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.canvas.hud import Hud, DIAGRAM_TYPES


@pytest.mark.usefixtures("qtbot")
def test_hud_constructs_with_default_state(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    assert hud.dim_visible is True   # Dimensions on by default
    assert hud.uls_visible is False
    assert hud.sls_visible is False
    # Default diagram type is the first of M/V/N/δ
    assert hud.current_diagram_type == DIAGRAM_TYPES[0]
    # Each diagram type has its own amplitude scale, default 1.0
    for t in DIAGRAM_TYPES:
        assert hud.amplitudes[t] == 1.0


@pytest.mark.usefixtures("qtbot")
def test_hud_dim_button_toggles_state_and_emits(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    with qtbot.waitSignal(hud.dim_toggled, timeout=500):
        hud.dim_button.click()
    assert hud.dim_visible is False


@pytest.mark.usefixtures("qtbot")
def test_hud_uls_and_sls_are_mutually_exclusive(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    hud.uls_button.click()
    assert hud.uls_visible is True
    assert hud.sls_visible is False
    hud.sls_button.click()
    # Activating SLS turns ULS off
    assert hud.uls_visible is False
    assert hud.sls_visible is True


@pytest.mark.usefixtures("qtbot")
def test_hud_amplitude_buttons_scale_current_type(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    t = hud.current_diagram_type
    hud.plus_button.click()
    assert hud.amplitudes[t] > 1.0
    hud.minus_button.click()
    hud.minus_button.click()
    assert hud.amplitudes[t] < 1.0


@pytest.mark.usefixtures("qtbot")
def test_hud_diagram_type_label_button_cycles(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    first = hud.current_diagram_type
    hud.type_button.click()
    second = hud.current_diagram_type
    assert second != first
    # Cycle through all four and back to second (4 more clicks = full cycle from second)
    for _ in range(len(DIAGRAM_TYPES)):
        hud.type_button.click()
    assert hud.current_diagram_type == second  # back around


@pytest.mark.usefixtures("qtbot")
def test_hud_normalize_resets_amplitudes(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    hud.plus_button.click()
    hud.plus_button.click()
    assert hud.amplitudes[hud.current_diagram_type] > 1.0
    with qtbot.waitSignal(hud.normalize_requested, timeout=500):
        hud.normalize_button.click()
    for t in DIAGRAM_TYPES:
        assert hud.amplitudes[t] == 1.0
