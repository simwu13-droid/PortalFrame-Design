"""Verify the logical-member aggregation collapses sub-member checks
into 4 (or 3 for mono) per-role summaries with the worst sub-member
correctly identified."""
from portal_frame.analysis.results import (
    AnalysisOutput,
    MemberDesignCheck,
)
from portal_frame.gui_qt.analysis_runner import compute_member_aggregations


def _mk(member_id, role, util_combined, util_mv=0.0, util_shear=0.0,
        x_mid=5.0, status="PASS"):
    chk = MemberDesignCheck(
        member_id=member_id, member_role=role, section_name="63020N",
        L_eff=3.0, phi_Nc=None, phi_Nt=200.0, phi_Mbx=None,
        util_combined=util_combined, util_mv=util_mv, util_shear=util_shear,
        status=status,
        controlling_combo_n="ULS-2", controlling_combo_v="ULS-3",
        controlling_combo_mv="ULS-2",
    )
    return chk, x_mid


def _wrap(checks_with_x, apex_x=12.0):
    out = AnalysisOutput(case_results={}, combo_results={})
    out.design_checks = [c for c, _ in checks_with_x]
    return out, {c.member_id: x for c, x in checks_with_x}, apex_x


def test_four_logical_roles_for_gable():
    checks = [
        _mk(1, "col", 0.5, x_mid=0.0),    # col left
        _mk(2, "raf", 0.6, x_mid=6.0),    # rafter left
        _mk(3, "raf", 0.7, x_mid=18.0),   # rafter right
        _mk(4, "col", 0.8, x_mid=24.0),   # col right
    ]
    out, xmap, apex_x = _wrap(checks)
    aggs = compute_member_aggregations(out, xmap, apex_x, roof_type="gable")
    roles = [a.role_id for a in aggs]
    assert roles == ["M1", "M2", "M3", "M4"]
    # M4 (col right) worst is util 0.8
    assert aggs[3].worst_util == 0.8


def test_three_logical_roles_for_mono():
    checks = [
        _mk(1, "col", 0.5, x_mid=0.0),
        _mk(2, "raf", 0.6, x_mid=12.0),
        _mk(4, "col", 0.8, x_mid=24.0),
    ]
    out, xmap, apex_x = _wrap(checks)
    aggs = compute_member_aggregations(out, xmap, apex_x, roof_type="mono")
    # Mono has Col L, Raf L, Col R → sequential M1, M2, M3 (no Raf R slot)
    roles = [a.role_id for a in aggs]
    assert roles == ["M1", "M2", "M3"]


def test_worst_sub_member_identified():
    # Three sub-members on the left rafter; the middle one is worst.
    checks = [
        _mk(2, "raf", 0.5, x_mid=2.0),
        _mk(7, "raf", 0.9, x_mid=4.0),   # worst — should be the summary's worst
        _mk(8, "raf", 0.6, x_mid=6.0),
    ]
    out, xmap, apex_x = _wrap(checks)
    aggs = compute_member_aggregations(out, xmap, apex_x, roof_type="gable")
    # Multiple Raf-L subs → a header entry is emitted with worst_check.member_id == 7
    hdr = next(a for a in aggs if a.is_header and a.role_label == "Raf L")
    assert hdr.worst_check.member_id == 7
    assert len(hdr.sub_checks) == 3


def test_role_with_no_subchecks_is_no_data():
    out = AnalysisOutput(case_results={}, combo_results={})
    out.design_checks = []
    aggs = compute_member_aggregations(out, {}, 12.0, roof_type="gable")
    assert all(a.status == "NO_DATA" for a in aggs)
