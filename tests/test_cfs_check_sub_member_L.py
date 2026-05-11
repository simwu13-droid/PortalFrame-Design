"""L_eff per sub-member: lookup must use min(user_L, sub_member_length)."""

import math

from portal_frame.analysis.results import (
    AnalysisOutput, CaseResult, MemberResult, MemberStationResult,
)
from portal_frame.models.geometry import (
    Node, Member, FrameTopology,
)
from portal_frame.models.sections import CFS_Section
from portal_frame.standards.cfs_check import check_all_members


def _flat_member_result(mid: int, n_stations: int = 5) -> MemberResult:
    sts = [
        MemberStationResult(
            position=i / (n_stations - 1),
            position_pct=100.0 * i / (n_stations - 1),
            axial=-50.0, shear=10.0, moment=20.0,
            dy_local=0.0, dx_local=0.0,
        )
        for i in range(n_stations)
    ]
    return MemberResult(member_id=mid, stations=sts)


def _envelope_pair(member_ids):
    members = {mid: _flat_member_result(mid) for mid in member_ids}
    max_cr = CaseResult(case_name="ULS-MAX", members=members, deflections={}, reactions={})
    min_cr = CaseResult(case_name="ULS-MIN", members=members, deflections={}, reactions={})
    return max_cr, min_cr


def _section(name: str = "63020S2") -> CFS_Section:
    # Real CFS_Section dataclass fields (see portal_frame/models/sections.py):
    # name, library, library_name, group, Ax, J, Iy, Iz, Iw, Sy, Sz
    return CFS_Section(
        name=name, library="LIBRARY_SG14_SECTION_FS.slsc",
        library_name="FS", group="63020",
        Ax=300.0, J=1.0, Iy=1.0e6, Iz=1.0e6,
    )


def test_sub_member_L_eff_clamped_to_geometric_length(monkeypatch):
    """A 1.0 m sub-member with user L_col=3.0 should look up at L=1.0."""

    # Topology: a single 1.0 m vertical sub-member (section_id=3, named "63020S2")
    topo = FrameTopology(
        nodes={
            1: Node(1, 0.0, 0.0),
            2: Node(2, 0.0, 1.0),
        },
        members={
            1: Member(1, 1, 2, 3),
        },
        section_assignments={1: "63020N", 2: "63020N", 3: "63020S2"},
    )

    seen_L = []

    def fake_phi_Nc(name, L):
        seen_L.append(("Nc", name, L))
        return 200.0

    def fake_phi_Mbx(name, L):
        seen_L.append(("Mbx", name, L))
        return 30.0

    def fake_phi_Vy(name):
        return 50.0

    monkeypatch.setattr("portal_frame.standards.cfs_check.phi_Nc", fake_phi_Nc)
    monkeypatch.setattr("portal_frame.standards.cfs_check.phi_Mbx", fake_phi_Mbx)
    monkeypatch.setattr("portal_frame.standards.cfs_check.phi_Vy", fake_phi_Vy)

    col_sec = _section("63020N")
    raf_sec = _section("63020N")

    check_all_members(
        topology=topo,
        envelope_curves=_envelope_pair([1]),
        column_section=col_sec,
        rafter_section=raf_sec,
        L_col=3.0,
        L_raf=3.0,
    )

    # All recorded lookups for this 1.0 m sub-member must use L=1.0, not 3.0
    relevant = [entry for entry in seen_L if entry[1] == "63020S2"]
    assert relevant, "expected at least one capacity lookup for 63020S2"
    for kind, name, L in relevant:
        assert math.isclose(L, 1.0, abs_tol=1e-6), (
            f"{kind}({name}) used L={L}, expected min(3.0, 1.0)=1.0"
        )


def test_sub_member_L_eff_does_not_exceed_user_value(monkeypatch):
    """A 5.0 m sub-member with user L_col=2.0 should still use L=2.0."""

    topo = FrameTopology(
        nodes={
            1: Node(1, 0.0, 0.0),
            2: Node(2, 0.0, 5.0),
        },
        members={
            1: Member(1, 1, 2, 1),
        },
        section_assignments={1: "63020N", 2: "63020N"},
    )

    seen_L = []

    def fake_phi_Nc(name, L):
        seen_L.append(L)
        return 200.0

    monkeypatch.setattr("portal_frame.standards.cfs_check.phi_Nc", fake_phi_Nc)
    monkeypatch.setattr(
        "portal_frame.standards.cfs_check.phi_Mbx", lambda n, L: 30.0)
    monkeypatch.setattr(
        "portal_frame.standards.cfs_check.phi_Vy", lambda n: 50.0)

    col_sec = _section("63020N")
    raf_sec = _section("63020N")
    check_all_members(
        topology=topo,
        envelope_curves=_envelope_pair([1]),
        column_section=col_sec,
        rafter_section=raf_sec,
        L_col=2.0,
        L_raf=2.0,
    )

    assert seen_L, "expected at least one phi_Nc lookup"
    for L in seen_L:
        assert math.isclose(L, 2.0, abs_tol=1e-6), (
            f"used L={L}, expected user-input 2.0 (cap should be user value)"
        )
