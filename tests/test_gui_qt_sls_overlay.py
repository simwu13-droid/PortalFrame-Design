"""Tests for gui_qt.canvas.sls_overlay."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import AnalysisOutput, SLSCheck
from portal_frame.gui_qt.canvas.sls_overlay import (
    apply_sls_overlay, clear_sls_overlay,
)
from portal_frame.models.geometry import PortalFrameGeometry


def _host(qtbot):
    h = QWidget(); h.resize(400, 400)
    lay = QVBoxLayout(h); lay.setContentsMargins(0, 0, 0, 0)
    p = QtInteractor(h); p.enable_parallel_projection(); p.view_xy()
    lay.addWidget(p); qtbot.addWidget(h); h.show(); qtbot.waitExposed(h)
    p.render(); return h, p


def _topology():
    geom = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0,
                               bay_spacing=6.0)
    return geom.to_topology_with_sections("colA", "rafA")


def _output_with_sls() -> AnalysisOutput:
    return AnalysisOutput(
        case_results={}, combo_results={},
        sls_checks=[
            SLSCheck(metric="apex_dy", category="wind",
                     deflection_mm=20.0, limit_mm=111.1,
                     ratio=180, actual_ratio=1000,
                     util=0.18, status="PASS",
                     controlling_combo="SLS-3",
                     reference_length_m=20.0, reference_symbol="L"),
            SLSCheck(metric="drift", category="wind",
                     deflection_mm=15.0, limit_mm=40.0,
                     ratio=150, actual_ratio=400,
                     util=0.375, status="PASS",
                     controlling_combo="SLS-3",
                     reference_length_m=6.0, reference_symbol="h"),
        ],
    )


@pytest.mark.usefixtures("qtbot")
def test_apply_sls_overlay_creates_labels(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = _output_with_sls()
    labels = apply_sls_overlay(plotter, host, topo, out)
    assert len(labels) >= 1


@pytest.mark.usefixtures("qtbot")
def test_clear_sls_overlay_removes_labels(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = _output_with_sls()
    labels = apply_sls_overlay(plotter, host, topo, out)
    clear_sls_overlay(labels)
    for lbl in labels:
        assert not lbl._observer_attached


@pytest.mark.usefixtures("qtbot")
def test_apply_sls_overlay_handles_empty(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = AnalysisOutput(case_results={}, combo_results={}, sls_checks=[])
    labels = apply_sls_overlay(plotter, host, topo, out)
    assert labels == []
