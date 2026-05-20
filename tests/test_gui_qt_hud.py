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
    # Fix 4: load arrows default OFF
    assert hud.load_arrows_visible is False
    # Fix 5: no diagram type active by default
    assert hud.active_diagram_types == set()
    assert hud.current_diagram_type == ""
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
def test_hud_amplitude_buttons_scale_active_types(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    # With no active types, scale buttons do nothing.
    hud.plus_button.click()
    for t in DIAGRAM_TYPES:
        assert hud.amplitudes[t] == 1.0
    # Activate a type and verify scaling.
    hud._diagram_buttons["M"].click()
    assert "M" in hud.active_diagram_types
    hud.plus_button.click()
    assert hud.amplitudes["M"] > 1.0
    hud.minus_button.click()
    hud.minus_button.click()
    assert hud.amplitudes["M"] < 1.0


@pytest.mark.usefixtures("qtbot")
def test_hud_diagram_type_buttons_independent(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    # All four diagram keys must have buttons.
    for key in DIAGRAM_TYPES:
        assert key in hud._diagram_buttons, f"Missing diagram button for key '{key}'"
    # Fix 5: default: all unchecked, empty active set.
    for key in DIAGRAM_TYPES:
        assert not hud._diagram_buttons[key].isChecked()
    assert hud.active_diagram_types == set()

    # Click M — only M becomes active.
    hud._diagram_buttons["M"].click()
    assert hud.current_diagram_type in ("M",) or "M" in hud.active_diagram_types
    assert hud._diagram_buttons["M"].isChecked()
    assert not hud._diagram_buttons["V"].isChecked()

    # Click V — both M and V are active simultaneously.
    hud._diagram_buttons["V"].click()
    assert "M" in hud.active_diagram_types
    assert "V" in hud.active_diagram_types
    assert hud._diagram_buttons["M"].isChecked()
    assert hud._diagram_buttons["V"].isChecked()

    # Click M again — M deactivates, V remains.
    hud._diagram_buttons["M"].click()
    assert "M" not in hud.active_diagram_types
    assert "V" in hud.active_diagram_types
    assert not hud._diagram_buttons["M"].isChecked()
    assert hud._diagram_buttons["V"].isChecked()


@pytest.mark.usefixtures("qtbot")
def test_hud_normalize_resets_amplitudes(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    # Activate M, scale it up.
    hud._diagram_buttons["M"].click()
    hud.plus_button.click()
    hud.plus_button.click()
    assert hud.amplitudes["M"] > 1.0
    with qtbot.waitSignal(hud.normalize_requested, timeout=500):
        hud.normalize_button.click()
    for t in DIAGRAM_TYPES:
        assert hud.amplitudes[t] == 1.0


@pytest.mark.usefixtures("qtbot")
def test_hud_load_arrows_default_off(qtbot):
    """Fix 4: [L] button starts unchecked."""
    hud = Hud()
    qtbot.addWidget(hud)
    assert hud.load_arrows_visible is False
    assert not hud.load_arrows_button.isChecked()


@pytest.mark.usefixtures("qtbot")
def test_hud_scale_type_scales_specific_type(qtbot):
    """scale_type() should update the specified amplitude regardless of active set."""
    hud = Hud()
    qtbot.addWidget(hud)
    hud.scale_type("V", 2.0)
    assert hud.amplitudes["V"] == pytest.approx(2.0)
    # Other types unchanged.
    assert hud.amplitudes["M"] == pytest.approx(1.0)
