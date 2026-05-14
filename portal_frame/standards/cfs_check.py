"""AS/NZS 4600 cold-formed steel member capacity checks.

Capacity values for compression and major-axis bending are looked up from
Formsteel's pre-computed span table (`docs/CFS_Span_Table.xlsx`). Tension
capacity is computed directly from Eq 3.2.2(2):

    Nt = 0.85 * kt * An * fu

with kt=1, An=Ag, fu=550 MPa for G550 sheet steel.

Three interaction checks are performed per member:

  Cl 3.5.1  — combined axial + bending (linear):
                  N*/φN + M*/φMbx ≤ 1.0

  Cl 3.3.5  — combined bending + shear (quadratic, unstiffened web):
                  (M*/φMs)² + (V*/φVy)² ≤ 1.0
              φMs is approximated as φMbx at 1 m span (≈ section capacity).

  Shear alone — V*/φVy ≤ 1.0  (checked independently)

Each check is evaluated for every ULS combo individually using the
paired (N*, M*, V*) that co-exist in that combo.  The worst util per
check type is reported, together with the controlling combo name.
"""

import math

from portal_frame.analysis.results import MemberDesignCheck
from portal_frame.models.geometry import FrameTopology
from portal_frame.models.sections import CFS_Section
from portal_frame.standards.cfs_span_table import phi_Mbx, phi_Nc, phi_Vy

G550_FU_MPA = 550.0
TENSION_K = 0.85   # 0.85 coefficient in Eq 3.2.2(2)
PHI_MS_LENGTH = 1.0  # m — span used to approximate section moment capacity φMs


def phi_Nt(section: CFS_Section) -> float:
    """Tension capacity Nt (kN) per AS/NZS 4600 Eq 3.2.2(2).

    Nt = 0.85 * kt * An * fu  with kt=1, An=Ag, fu=550 MPa.
    Section.Ax is in mm², so result in N is divided by 1000 to give kN.
    """
    return TENSION_K * section.Ax * G550_FU_MPA / 1000.0


def check_member(
    member_id: int,
    member_role: str,
    section: CFS_Section,
    L_eff: float,
    N_max_compression: float,
    N_max_tension: float,
    M_max: float,
    V_max: float = 0.0,
    util_mv: float = 0.0,
    phi_Ms: float | None = None,
    controlling_combo_n: str = "",
    controlling_combo_v: str = "",
    controlling_combo_mv: str = "",
) -> MemberDesignCheck:
    """Run bending, axial, shear, and combined checks on one member.

    Args:
        member_id: topology member id (for display)
        member_role: "col" or "raf"
        section: the CFS section assigned to this member
        L_eff: effective length (m) for compression + LTB lookups
        N_max_compression: largest compressive force (kN, ≥ 0) from worst Cl 3.5.1 combo
        N_max_tension: largest tensile force (kN, ≥ 0) from worst Cl 3.5.1 combo
        M_max: largest |moment| (kNm) from worst Cl 3.5.1 combo
        V_max: largest |shear| (kN) from worst shear-alone combo
        util_mv: pre-computed (M*/φMs)² + (V*/φVy)² from worst Cl 3.3.5 combo
        phi_Ms: section moment capacity (kNm) used for Cl 3.3.5
        controlling_combo_*: combo names for display
    """
    pNc = phi_Nc(section.name, L_eff)
    pNt = phi_Nt(section)
    pMbx = phi_Mbx(section.name, L_eff)
    pVy = phi_Vy(section.name)

    if pNc is None or pMbx is None or pVy is None:
        return MemberDesignCheck(
            member_id=member_id,
            member_role=member_role,
            section_name=section.name,
            L_eff=L_eff,
            phi_Nc=pNc,
            phi_Nt=pNt,
            phi_Mbx=pMbx,
            phi_Vy=pVy,
            phi_Ms=phi_Ms,
            N_compression=N_max_compression,
            N_tension=N_max_tension,
            M_max=M_max,
            V_max=V_max,
            util_axial=0.0,
            util_bending=0.0,
            util_shear=0.0,
            util_combined=0.0,
            util_mv=0.0,
            status="NO_DATA",
            controlling_combo_n=controlling_combo_n,
            controlling_combo_v=controlling_combo_v,
            controlling_combo_mv=controlling_combo_mv,
        )

    util_c = N_max_compression / pNc if pNc > 0 else 0.0
    util_t = N_max_tension / pNt if pNt > 0 else 0.0
    util_axial = max(util_c, util_t)
    util_bending = M_max / pMbx if pMbx > 0 else 0.0
    util_shear = V_max / pVy if pVy > 0 else 0.0
    util_combined = util_axial + util_bending

    fails = (util_combined > 1.0) or (util_shear > 1.0) or (util_mv > 1.0)
    status = "FAIL" if fails else "PASS"

    return MemberDesignCheck(
        member_id=member_id,
        member_role=member_role,
        section_name=section.name,
        L_eff=L_eff,
        phi_Nc=pNc,
        phi_Nt=pNt,
        phi_Mbx=pMbx,
        phi_Vy=pVy,
        phi_Ms=phi_Ms,
        N_compression=N_max_compression,
        N_tension=N_max_tension,
        M_max=M_max,
        V_max=V_max,
        util_axial=util_axial,
        util_bending=util_bending,
        util_shear=util_shear,
        util_combined=util_combined,
        util_mv=util_mv,
        status=status,
        controlling_combo_n=controlling_combo_n,
        controlling_combo_v=controlling_combo_v,
        controlling_combo_mv=controlling_combo_mv,
    )


def check_all_members(
    topology: FrameTopology,
    envelope_curves: tuple | None,
    column_section: CFS_Section,
    rafter_section: CFS_Section,
    L_col: float,
    L_raf: float,
    combo_results: dict | None = None,
    canopy_Le: dict | None = None,
) -> list[MemberDesignCheck]:
    """Run design checks for every member in the topology.

    Each ULS combo is checked individually so that the paired (N*, M*, V*)
    that co-exist in that combo are used — this avoids the over-conservatism
    of combining worst-ever N with worst-ever M from different combos.

    Three checks are tracked per member:
      - Cl 3.5.1: worst util_combined = N*/φN + M*/φMbx across all ULS combos
      - Shear:    worst util_shear = V*/φVy across all ULS combos
      - Cl 3.3.5: worst util_mv = (M*/φMs)² + (V*/φVy)² across all ULS combos

    `envelope_curves` is retained for early-exit when None. The max/min
    curves are not used for force extraction (combo_results drives that).
    """
    if envelope_curves is None:
        return []
    if not combo_results:
        # Fall back to treating the envelope max/min curves as two synthetic combos
        max_cr, min_cr = envelope_curves
        combo_results = {"ULS-ENV-max": max_cr, "ULS-ENV-min": min_cr}

    sec_map = topology.section_assignments or {1: column_section.name, 2: rafter_section.name}
    section_lookup = _resolve_section_lookup(sec_map, column_section, rafter_section)

    # Pre-compute φMs (section capacity ≈ φMbx at 1 m) per section name
    phi_ms_cache: dict[str, float | None] = {}

    def _phi_ms(sec_name: str) -> float | None:
        if sec_name not in phi_ms_cache:
            phi_ms_cache[sec_name] = phi_Mbx(sec_name, PHI_MS_LENGTH)
        return phi_ms_cache[sec_name]

    # Only iterate ULS combos
    uls_combos = {n: cr for n, cr in combo_results.items() if n.startswith("ULS")}

    checks: list[MemberDesignCheck] = []
    for mid, member in topology.members.items():
        sec_name = sec_map.get(member.section_id, column_section.name)
        section = section_lookup.get(sec_name, column_section)

        if member.role == "canopy":
            _canopy_side = next(
                (s for s, cmid in topology.canopy_member_ids.items() if cmid == mid),
                None)
            if canopy_Le and _canopy_side and _canopy_side in canopy_Le:
                L_eff = canopy_Le[_canopy_side]
            else:
                L_eff = _member_length(topology, member)
            role = "raf"  # use rafter-style interaction checks for canopy
        else:
            is_column = _is_column_member(topology, member)
            role = "col" if is_column else "raf"
            user_L = L_col if is_column else L_raf
            L_eff = min(user_L, _member_length(topology, member))

        pMs = _phi_ms(sec_name)
        pVy = phi_Vy(sec_name)

        # Per-combo tracking for the three independent checks
        best_combined = -1.0
        best_shear = -1.0
        best_mv = -1.0
        combo_n = ""
        combo_v = ""
        combo_mv = ""
        member_seen = False  # True once the member appears in at least one combo

        # Forces for the controlling Cl 3.5.1 combo (needed by check_member)
        best_N_comp = 0.0
        best_N_tens = 0.0
        best_M = 0.0
        best_V = 0.0

        for cname, cr in uls_combos.items():
            if mid not in cr.members:
                continue
            stations = cr.members[mid].stations
            if not stations:
                continue
            member_seen = True

            N_pos = max(st.axial for st in stations)   # most tensile
            N_neg = min(st.axial for st in stations)   # most compressive
            M_abs = max(abs(st.moment) for st in stations)
            V_abs = max(abs(st.shear) for st in stations)

            N_comp = abs(min(N_neg, 0.0))
            N_tens = max(N_pos, 0.0)

            # Cl 3.5.1 — need capacity values to compute util
            pNc = phi_Nc(sec_name, L_eff)
            pNt_val = phi_Nt(section)
            pMbx = phi_Mbx(sec_name, L_eff)
            if pNc is None or pMbx is None:
                continue  # NO_DATA section — skip combo; check_member will emit NO_DATA

            util_c = N_comp / pNc if pNc > 0 else 0.0
            util_t = N_tens / pNt_val if pNt_val > 0 else 0.0
            util_axial = max(util_c, util_t)
            util_bending = M_abs / pMbx if pMbx > 0 else 0.0
            util_combined = util_axial + util_bending

            if util_combined > best_combined:
                best_combined = util_combined
                combo_n = cname
                best_N_comp = N_comp
                best_N_tens = N_tens
                best_M = M_abs

            # Shear alone
            util_shear = V_abs / pVy if (pVy and pVy > 0) else 0.0
            if util_shear > best_shear:
                best_shear = util_shear
                combo_v = cname
                best_V = V_abs

            # Cl 3.3.5 — combined bending + shear
            if pMs is not None and pMs > 0 and pVy is not None and pVy > 0:
                util_mv = (M_abs / pMs) ** 2 + (V_abs / pVy) ** 2
            else:
                util_mv = 0.0
            if util_mv > best_mv:
                best_mv = util_mv
                combo_mv = cname

        if not member_seen:
            # Member absent from all combos (e.g. crane bracket in non-crane model)
            continue

        checks.append(check_member(
            member_id=mid,
            member_role=role,
            section=section,
            L_eff=L_eff,
            N_max_compression=best_N_comp,
            N_max_tension=best_N_tens,
            M_max=best_M,
            V_max=best_V,
            util_mv=max(best_mv, 0.0),
            phi_Ms=pMs,
            controlling_combo_n=combo_n,
            controlling_combo_v=combo_v,
            controlling_combo_mv=combo_mv,
        ))

    return checks


def _resolve_section_lookup(sec_map, column_section, rafter_section):
    lookup = {
        column_section.name: column_section,
        rafter_section.name: rafter_section,
    }
    missing = {n for n in sec_map.values() if n not in lookup}
    if missing:
        from portal_frame.io.section_library import load_all_sections, get_section
        library = load_all_sections()
        for name in missing:
            try:
                lookup[name] = get_section(name, library)
            except Exception:
                lookup[name] = column_section
    return lookup


def _is_column_member(topology, member) -> bool:
    n1 = topology.nodes[member.node_start]
    n2 = topology.nodes[member.node_end]
    return abs(n1.x - n2.x) < 1e-6


def _member_length(topology, member) -> float:
    n1 = topology.nodes[member.node_start]
    n2 = topology.nodes[member.node_end]
    return math.hypot(n2.x - n1.x, n2.y - n1.y)
