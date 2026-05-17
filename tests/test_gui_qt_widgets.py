"""pytest-qt tests for the Qt LabeledLineEdit + LabeledCombo widgets."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.widgets import LabeledLineEdit


@pytest.mark.usefixtures("qtbot")
def test_labeled_line_edit_default_value(qtbot):
    w = LabeledLineEdit("Span", default="20.0", unit="m")
    qtbot.addWidget(w)
    assert w.text() == "20.0"
    assert w.get() == 20.0


@pytest.mark.usefixtures("qtbot")
def test_labeled_line_edit_set_value(qtbot):
    w = LabeledLineEdit("Span", default="0")
    qtbot.addWidget(w)
    w.set("15.5")
    assert w.text() == "15.5"
    assert w.get() == 15.5


@pytest.mark.usefixtures("qtbot")
def test_labeled_line_edit_invalid_returns_zero(qtbot):
    w = LabeledLineEdit("Span", default="abc")
    qtbot.addWidget(w)
    assert w.get() == 0.0  # parity with Tk LabeledEntry


@pytest.mark.usefixtures("qtbot")
def test_labeled_line_edit_bind_change_fires(qtbot):
    w = LabeledLineEdit("Span", default="0")
    qtbot.addWidget(w)
    calls = []
    w.bind_change(lambda: calls.append(True))
    w.edit.setText("42")
    assert calls == [True]


from portal_frame.gui_qt.widgets import LabeledCombo


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_populates_values(qtbot):
    w = LabeledCombo("Section", values=["C150", "C200", "C250"], default="C200")
    qtbot.addWidget(w)
    assert w.get() == "C200"
    assert w.combo.count() == 3


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_set_value(qtbot):
    w = LabeledCombo("Section", values=["C150", "C200", "C250"])
    qtbot.addWidget(w)
    w.set("C250")
    assert w.get() == "C250"


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_set_values_preserves_current(qtbot):
    w = LabeledCombo("Section", values=["C150", "C200"], default="C200")
    qtbot.addWidget(w)
    w.set_values(["C150", "C200", "C250"])
    assert w.get() == "C200"
    assert w.combo.count() == 3


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_set_values_clears_if_invalid(qtbot):
    w = LabeledCombo("Section", values=["C150", "C200"], default="C200")
    qtbot.addWidget(w)
    w.set_values(["C300", "C400"])  # current "C200" no longer in list
    assert w.get() == "C300"  # first item


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_bind_change_fires(qtbot):
    w = LabeledCombo("Section", values=["A", "B"], default="A")
    qtbot.addWidget(w)
    calls = []
    w.bind_change(lambda: calls.append(True))
    w.set("B")
    assert calls == [True]
