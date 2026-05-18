"""Tests for dialogs helpers."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from portal_frame.gui_qt.dialogs.helpers import TextVar, styled_line_edit


@pytest.mark.usefixtures("qtbot")
def test_textvar_get_set(qtbot):
    v = TextVar("1.0")
    assert v.get() == "1.0"
    v.set("2.5")
    assert v.get() == "2.5"


@pytest.mark.usefixtures("qtbot")
def test_textvar_emits_changed_on_set(qtbot):
    v = TextVar("0.0")
    sink = []
    v.changed.connect(lambda s: sink.append(s))
    v.set("3.14")
    assert sink == ["3.14"]


@pytest.mark.usefixtures("qtbot")
def test_textvar_does_not_emit_when_value_unchanged(qtbot):
    v = TextVar("0.0")
    sink = []
    v.changed.connect(lambda s: sink.append(s))
    v.set("0.0")
    assert sink == []


@pytest.mark.usefixtures("qtbot")
def test_styled_line_edit_bidirectional(qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)
    v = TextVar("1.5")
    le = styled_line_edit(parent, v, width=60)
    qtbot.addWidget(le)
    assert le.text() == "1.5"
    le.setText("9.9")
    assert v.get() == "9.9"
    v.set("4.2")
    assert le.text() == "4.2"
