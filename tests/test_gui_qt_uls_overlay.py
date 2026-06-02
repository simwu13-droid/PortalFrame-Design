"""Tests for gui_qt.canvas.uls_overlay."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import (
    AnalysisOutput, MemberDesignCheck,
)
from portal_frame.gui_qt.canvas.uls_overlay import (
    ULS_ACTOR_PREFIX,
    apply_uls_overlay,
    clear_uls_overlay,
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


def _output_with_checks(topo, util_per_member: dict) -> AnalysisOutput:
    checks = []
    for mid, util in util_per_member.items():
        checks.append(MemberDesignCheck(
            member_id=mid,
            member_role="col",
            section_name="colA",
            L_eff=4.0,
            phi_Nc=100.0,
            phi_Nt=85.0,
            phi_Mbx=15.0,
            phi_Vy=20.0,
            util_combined=util,
            util_mv=0.5,
            util_shear=0.3,
            phi_Ms=15.0,
            status="PASS" if util <= 1.0 else "FAIL",
            controlling_combo_n="ULS-1",
            controlling_combo_v="ULS-1",
            controlling_combo_mv="ULS-1",
        ))
    return AnalysisOutput(
        case_results={}, combo_results={}, design_checks=checks,
    )


@pytest.mark.usefixtures("qtbot")
def test_apply_uls_overlay_creates_overlay_actors(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = _output_with_checks(topo, {mid: 0.5 for mid in topo.members})
    labels = apply_uls_overlay(plotter, host, topo, out)
    actor_names = [k for k in plotter.renderer.actors if k.startswith(ULS_ACTOR_PREFIX)]
    assert len(actor_names) == len(topo.members)
    assert len(labels) == len(topo.members)


@pytest.mark.usefixtures("qtbot")
def test_clear_uls_overlay_removes_all(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = _output_with_checks(topo, {mid: 0.5 for mid in topo.members})
    labels = apply_uls_overlay(plotter, host, topo, out)
    clear_uls_overlay(plotter, labels)
    assert not any(
        k.startswith(ULS_ACTOR_PREFIX) for k in plotter.renderer.actors
    )
    for lbl in labels:
        assert not lbl._observer_attached


@pytest.mark.usefixtures("qtbot")
def test_apply_uls_overlay_handles_empty_checks(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = AnalysisOutput(case_results={}, combo_results={}, design_checks=[])
    labels = apply_uls_overlay(plotter, host, topo, out)
    assert labels == []
