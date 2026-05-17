"""PyNite structural analysis solver — in-app FEM analysis."""

import math

from Pynite import FEModel3D

from portal_frame.solvers.base import AnalysisSolver, AnalysisRequest, AnalysisResults
from portal_frame.analysis.results import (
    AnalysisOutput, CaseResult, MemberResult, MemberStationResult,
    NodeResult, ReactionResult,
)
from portal_frame.analysis.combinations import (
    combine_case_results, compute_envelopes, compute_envelope_curves,
)
from portal_frame.standards.combinations_nzs1170_0 import build_combinations
from portal_frame.standards.earthquake_nzs1170_5 import calculate_earthquake_forces

NUM_STATIONS = 21
STEEL_DENSITY = 7850  # kg/m^3 — only valid for steel. Update if extending to timber.


class PyNiteSolver(AnalysisSolver):
    """In-app structural solver using PyNite FEModel3D.

    Note on member end releases: currently all member ends are fully rigid
    (moment-connected). If pinned apex or base-to-column joints are needed
    in future, use model.def_releases(member_name, ...) after add_member().
    """

    def __init__(self):
        self._request: AnalysisRequest | None = None
        self._output: AnalysisOutput | None = None

    @property
    def output(self) -> AnalysisOutput | None:
        return self._output

    def build_model(self, request: AnalysisRequest) -> None:
        self._request = request
        self._output = None

    def solve(self) -> AnalysisResults:
        case_names = self._build_case_names()

        s = self._request.supports
        has_partial = (s.left_base == "partial"
                       or s.right_base == "partial")
        dual_stiffness = has_partial and getattr(s, "sls_partial_only", True)

        if dual_stiffness:
            # Rotational springs change the stiffness matrix, so pinned-ULS
            # and partial-SLS results cannot be superposed from one run.
            # Solve every unfactored load case twice.
            case_results_uls = self._solve_all_cases(case_names,
                                                     force_pinned=True)
            case_results_sls = self._solve_all_cases(case_names,
                                                     force_pinned=False)
        else:
            case_results_uls = self._solve_all_cases(case_names,
                                                     force_pinned=False)
            case_results_sls = case_results_uls

        combos = self._get_combinations()
        combo_results = {}
        combo_descriptions = {}
        for combo in combos:
            src = (case_results_sls if combo.name.startswith("SLS-")
                   else case_results_uls)
            combo_results[combo.name] = combine_case_results(
                src, combo.factors, combo.name
            )
            combo_descriptions[combo.name] = combo.description

        # Expose ULS (pinned, when dual_stiffness) case results on
        # .case_results so the "Show Load Case" UI matches the ULS envelope.
        self._output = AnalysisOutput(
            case_results=case_results_uls,
            combo_results=combo_results,
            combo_descriptions=combo_descriptions,
        )
        compute_envelopes(self._output)
        compute_envelope_curves(self._output)

        return AnalysisResults(solved=True)

    def _solve_all_cases(self, case_names, force_pinned: bool):
        """Run the per-case solve loop under a single stiffness model.

        When force_pinned is True, any "partial" bases are downgraded to
        pinned before building the model — used to produce the ULS result
        set when sls_partial_only is active.
        """
        results = {}
        for case_name in case_names:
            model = self._new_model(force_pinned=force_pinned)
            self._apply_loads(model, case_name)
            model.add_load_combo("LC", {case_name: 1.0})
            try:
                model.analyze()
            except Exception as e:
                raise RuntimeError(
                    f"PyNite analysis failed for case '{case_name}' "
                    f"(force_pinned={force_pinned}): {e}\n"
                    "Check supports (singular stiffness matrix = mechanism) "
                    "and member connectivity."
                ) from e
            results[case_name] = self._extract_results(model, case_name)
        return results

    def export(self, path: str) -> None:
        pass  # PyNite solver does not export files

    # ── Model construction ──

    def _new_model(self, force_pinned: bool = False) -> FEModel3D:
        """Build a fresh PyNite model with nodes, members, supports (no loads).

        If force_pinned is True, any "partial" base condition is treated as
        "pinned" so the resulting stiffness matrix has no rotational spring.
        Used to produce the ULS result set when sls_partial_only is active.
        """
        r = self._request
        model = FEModel3D()

        # Material: CFS steel (units: kN/m^2 for E and G)
        model.add_material("Steel", 200e6, 80e6, 0.3, 7850)

        # Sections — one entry per unique section_id in topology.section_assignments.
        # Falls back to {1: column, 2: rafter} for legacy topologies.
        sec_assignments = self._get_sec_assignments(r)
        section_lookup = self._build_section_lookup(r, sec_assignments)
        for sid, sec_name in sec_assignments.items():
            sec = section_lookup[sec_name]
            model.add_section(
                f"S{sid}", sec.Ax_m, sec.Iy_m, sec.Iz_m, sec.J_m,
            )

        # Nodes
        for nid, node in r.topology.nodes.items():
            model.add_node(f"N{nid}", node.x, node.y, 0.0)

        # 2D constraints: restrain out-of-plane DOFs at ALL nodes first
        for nid in r.topology.nodes:
            model.def_support(f"N{nid}", False, False, True, True, True, False)

        # Base supports (override out-of-plane-only with full support)
        base_nodes = sorted(r.topology.get_base_nodes(), key=lambda n: n.x)
        if len(base_nodes) >= 2:
            left_cond = r.supports.left_base
            right_cond = r.supports.right_base
            if force_pinned:
                if left_cond == "partial":
                    left_cond = "pinned"
                if right_cond == "partial":
                    right_cond = "pinned"
            self._apply_support(model, base_nodes[0], left_cond)
            self._apply_support(model, base_nodes[-1], right_cond)

        # Members — section named by section_id
        for mid, mem in r.topology.members.items():
            model.add_member(
                f"M{mid}", f"N{mem.node_start}", f"N{mem.node_end}",
                "Steel", f"S{mem.section_id}",
            )

        return model

    def _apply_support(self, model, node, condition):
        name = f"N{node.id}"
        if condition == "fixed":
            model.def_support(name, True, True, True, True, True, True)
        elif condition == "partial":
            # Full restraint on DX, DY, DZ, RX, RY; RZ free and replaced
            # by a rotational spring about the in-plane axis.
            model.def_support(name, True, True, True, True, True, False)
            k_theta = self._compute_partial_ktheta(node)
            if k_theta > 0.0:
                model.def_support_spring(name, "RZ", k_theta)
        else:  # "pinned"
            model.def_support(name, True, True, True, True, True, False)

    def _compute_partial_ktheta(self, base_node) -> float:
        """Rotational spring stiffness for a partial-fixity base (kN*m/rad).

        k_theta = alpha * 4 * E * Iz / L, where:
          alpha — fixity_percent / 100, clamped to [0, 1]
          E     — 200e6 kN/m^2 (matches Steel material)
          Iz    — column section Iz_m (m^4)
          L     — distance from base node to the highest node directly above
                  (eave / knee), computed from topology coords
        """
        r = self._request
        alpha = max(0.0, min(1.0, r.supports.fixity_percent / 100.0))
        if alpha == 0.0:
            return 0.0

        E = 200e6  # kN/m^2, matches add_material("Steel", 200e6, ...)
        Iz = self._weakest_column_Iz_m(base_node)

        # Find knee height: highest node with the same x as the base node.
        x0 = base_node.x
        ys_above = [n.y for n in r.topology.nodes.values()
                    if abs(n.x - x0) < 1e-6 and n.y > base_node.y]
        if not ys_above:
            raise ValueError(
                f"Partial fixity: no column node above base N{base_node.id}."
            )
        L = max(ys_above) - base_node.y

        return alpha * 4.0 * E * Iz / L

    def _weakest_column_Iz_m(self, base_node) -> float:
        """Smallest Iz_m across all column sub-members above this base node.

        Used by partial-fixity kθ so a stiffened upper column does not
        over-state rotational stiffness at the base. Falls back to
        `r.column_section.Iz_m` when section_assignments is unset.
        """
        r = self._request
        sec_map = getattr(r.topology, "section_assignments", None)
        if sec_map is None:
            return r.column_section.Iz_m

        # Build a lookup name -> CFS_Section.
        lookup = {r.column_section.name: r.column_section,
                  r.rafter_section.name: r.rafter_section}
        missing = {n for n in sec_map.values() if n not in lookup}
        if missing:
            from portal_frame.io.section_library import (
                load_all_sections, get_section,
            )
            library = load_all_sections()
            for name in missing:
                try:
                    lookup[name] = get_section(name, library)
                except Exception:
                    pass  # leave it out; weakest-Iz scan ignores unknowns

        # Find column sub-members above this base node — same x as base.
        x0 = base_node.x
        col_section_names = set()
        for m in r.topology.members.values():
            n_start = r.topology.nodes[m.node_start]
            n_end = r.topology.nodes[m.node_end]
            if abs(n_start.x - x0) < 1e-6 and abs(n_end.x - x0) < 1e-6:
                name = sec_map.get(m.section_id)
                if name is not None:
                    col_section_names.add(name)

        candidates = [lookup[n].Iz_m for n in col_section_names if n in lookup]
        if not candidates:
            return r.column_section.Iz_m
        return min(candidates)

    def _get_sec_assignments(self, r):
        """Return topology.section_assignments or fallback {1: col, 2: raf}."""
        return (r.topology.section_assignments
                or {1: r.column_section.name, 2: r.rafter_section.name})

    def _build_section_lookup(self, r, sec_assignments):
        """Resolve every section name in sec_assignments to a CFS_Section.

        Section objects come from r.column_section / r.rafter_section first,
        then fall back to the loaded XML library. Built once per solve.

        Placeholder names ("<column>", "<rafter>") produced by to_topology()
        are mapped to the request's column/rafter section by convention
        (section_id 1 -> column, 2 -> rafter) without a library lookup.
        """
        from portal_frame.io.section_library import load_all_sections, get_section
        # Seed with placeholder names and real names for the two primary sections.
        # Placeholder convention: id 1 -> column, id 2 -> rafter.
        lookup = {
            r.column_section.name: r.column_section,
            r.rafter_section.name: r.rafter_section,
        }
        # Map any placeholder names to the appropriate section by convention.
        for sid, name in sec_assignments.items():
            if name not in lookup:
                if sid == 1:
                    lookup[name] = r.column_section
                elif sid == 2:
                    lookup[name] = r.rafter_section
        # Remaining unknowns (stiffener section names) come from the library.
        missing = {n for n in sec_assignments.values() if n not in lookup}
        if missing:
            library = load_all_sections()
            for name in missing:
                lookup[name] = get_section(name, library)
        return lookup

    # ── Case map ──

    def _build_case_names(self) -> list[str]:
        """Build ordered list of unfactored case names matching SpaceGassWriter."""
        r = self._request
        names = ["G", "Q"]
        for wc in r.load_input.wind_cases:
            names.append(wc.name)
        if r.load_input.earthquake is not None:
            names.extend(["E+", "E-"])
        crane = r.load_input.crane
        if crane is not None:
            names.extend(["Gc", "Qc"])
            for tc in crane.transverse_uls:
                names.append(tc.name)
            for tc in crane.transverse_sls:
                names.append(tc.name)
        return names

    # ── Load application ──

    def _apply_loads(self, model: FEModel3D, case_name: str) -> None:
        r = self._request
        bay = r.bay_spacing
        topo = r.topology

        rafter_ids = sorted(
            m.id for m in topo.members.values()
            if abs(topo.nodes[m.node_start].x - topo.nodes[m.node_end].x) >= 1e-6
        )
        column_ids = sorted(
            m.id for m in topo.members.values()
            if abs(topo.nodes[m.node_start].x - topo.nodes[m.node_end].x) < 1e-6
        )

        if case_name == "G":
            self._apply_dead_loads(model, case_name, rafter_ids, column_ids, bay)
        elif case_name == "Q":
            self._apply_live_loads(model, case_name, rafter_ids, bay)
        elif case_name in ("E+", "E-"):
            self._apply_earthquake_loads(model, case_name)
        elif case_name == "Gc":
            self._apply_crane_dead(model, case_name)
        elif case_name == "Qc":
            self._apply_crane_live(model, case_name)
        else:
            # Wind case or crane transverse
            wc_match = next((w for w in r.load_input.wind_cases
                             if w.name == case_name), None)
            if wc_match:
                self._apply_wind_loads(model, case_name, wc_match,
                                       rafter_ids, column_ids, bay)
            else:
                self._apply_crane_transverse(model, case_name)

    def _apply_uniform_fy(self, model, member_ids, w, case_name):
        """Apply a uniform FY load (kN/m) to a list of member IDs."""
        for mid in member_ids:
            model.add_member_dist_load(f"M{mid}", "FY", w, w, case=case_name)

    def _apply_dead_loads(self, model, case_name, rafter_ids, column_ids, bay):
        r = self._request
        topo = r.topology
        canopy_ids = [topo.canopy_member_ids[s]
                      for s in ("left", "right") if topo.has_canopy(s)]
        # Roof dead: global -Y on rafters + canopy arms
        if r.load_input.dead_load_roof > 0:
            self._apply_uniform_fy(model, rafter_ids + canopy_ids,
                                   -r.load_input.dead_load_roof * bay, case_name)
        # Wall dead: global -Y on columns
        if r.load_input.dead_load_wall > 0:
            self._apply_uniform_fy(model, column_ids,
                                   -r.load_input.dead_load_wall * bay, case_name)
        # Self-weight
        if r.load_input.include_self_weight:
            sec_assignments = self._get_sec_assignments(r)
            sec_lookup = self._build_section_lookup(r, sec_assignments)
            for mid, mem in r.topology.members.items():
                sec_name = sec_assignments.get(mem.section_id, r.column_section.name)
                sec = sec_lookup.get(sec_name, r.column_section)
                w_sw = -STEEL_DENSITY * 9.81 / 1000 * sec.Ax_m  # kN/m
                model.add_member_dist_load(f"M{mid}", "FY", w_sw, w_sw,
                                           case=case_name)

    def _apply_live_loads(self, model, case_name, rafter_ids, bay):
        r = self._request
        topo = r.topology
        canopy_ids = [topo.canopy_member_ids[s]
                      for s in ("left", "right") if topo.has_canopy(s)]
        if r.load_input.live_load_roof > 0:
            self._apply_uniform_fy(model, rafter_ids + canopy_ids,
                                   -r.load_input.live_load_roof * bay, case_name)

    def _apply_wind_loads(self, model, case_name, wc, rafter_ids, column_ids, bay):
        r = self._request
        topo = r.topology

        # Classify left/right columns
        left_col_ids = []
        right_col_ids = []
        for mid in column_ids:
            mem = topo.members[mid]
            n1 = topo.nodes[mem.node_start]
            n2 = topo.nodes[mem.node_end]
            x = min(n1.x, n2.x)
            if x == 0.0:
                left_col_ids.append(mid)
            else:
                right_col_ids.append(mid)

        # Wall loads — global X
        if wc.left_wall != 0:
            w = wc.left_wall * bay  # +ve into surface = +X
            for mid in left_col_ids:
                model.add_member_dist_load(f"M{mid}", "FX", w, w, case=case_name)
        if wc.right_wall != 0:
            w = -wc.right_wall * bay  # +ve into surface = -X for right wall
            for mid in right_col_ids:
                model.add_member_dist_load(f"M{mid}", "FX", w, w, case=case_name)

        # Rafter loads — local y (normal to surface).
        # With stiffener sub-members there are more than 2 rafter IDs, so we
        # must group by side (left / right of apex) rather than assuming
        # rafter_ids[0] = left and rafter_ids[1] = right.
        apex_x = max(topo.nodes.values(), key=lambda n: n.y).x

        left_raf_ids = []
        right_raf_ids = []
        for mid in rafter_ids:
            mem = topo.members[mid]
            n1, n2 = topo.nodes[mem.node_start], topo.nodes[mem.node_end]
            if 0.5 * (n1.x + n2.x) < apex_x:
                left_raf_ids.append(mid)
            else:
                right_raf_ids.append(mid)

        # Left rafter sub-members go eave→apex; sort eave-first so zone 0%=eave
        # maps to cumulative fraction 0.
        # Right rafter sub-members go apex→eave (preserve_direction in geometry);
        # sort apex-first (ascending x) so zone 0%=apex maps to fraction 0.
        def _eave_first(mid):
            mem = topo.members[mid]
            return min(topo.nodes[mem.node_start].y, topo.nodes[mem.node_end].y)

        def _apex_first_right(mid):
            mem = topo.members[mid]
            return min(topo.nodes[mem.node_start].x, topo.nodes[mem.node_end].x)

        left_raf_ids.sort(key=_eave_first)
        right_raf_ids.sort(key=_apex_first_right)

        rafter_data = [(left_raf_ids, wc.left_rafter_zones, wc.left_rafter)]
        if right_raf_ids:
            rafter_data.append(
                (right_raf_ids, wc.right_rafter_zones, wc.right_rafter))

        for sub_ids, zones, uniform in rafter_data:
            if not sub_ids:
                continue
            if wc.is_crosswind and zones:
                self._apply_zone_loads_to_sub_members(
                    model, case_name, sub_ids, zones, bay)
            elif uniform != 0:
                w = -uniform * bay
                for mid in sub_ids:
                    model.add_member_dist_load(
                        f"M{mid}", "Fy", w, w, case=case_name)

        # +ve pressure_kpa = downward; local-y up => negate (matches rafter)
        for cload in wc.canopy_loads:
            if not topo.has_canopy(cload.side):
                continue
            if cload.pressure_kpa == 0.0:
                continue
            canopy_mid = topo.canopy_member_ids[cload.side]
            w_kNm = -cload.pressure_kpa * bay
            model.add_member_dist_load(
                f"M{canopy_mid}", "Fy", w_kNm, w_kNm, case=case_name)

    def _apply_zone_loads_to_sub_members(self, model, case_name, sub_ids, zones, bay):
        """Apply crosswind zone loads across multiple sub-member IDs.

        sub_ids must be pre-sorted so that cumulative fraction 0 aligns with
        zone percentage 0:
          - Left rafter: eave-first (zone 0% = eave)
          - Right rafter: apex-first (zone 0% = apex), sorted by ascending x
            in _apply_wind_loads because right rafter sub-members go apex→eave.
        """
        topo = self._request.topology
        sub_info = []
        for mid in sub_ids:
            mem = topo.members[mid]
            n1, n2 = topo.nodes[mem.node_start], topo.nodes[mem.node_end]
            sub_info.append((mid, math.hypot(n2.x - n1.x, n2.y - n1.y)))

        total_len = sum(L for _, L in sub_info)
        if total_len <= 0:
            return

        active_zones = [(zone, -zone.pressure * bay) for zone in zones
                        if zone.pressure != 0]
        if not active_zones:
            return

        cumulative = 0.0
        for mid, seg_len in sub_info:
            seg_frac_s = cumulative / total_len
            seg_frac_e = (cumulative + seg_len) / total_len

            for zone, w in active_zones:
                z_s = zone.start_pct / 100.0
                z_e = zone.end_pct / 100.0
                ov_s = max(seg_frac_s, z_s)
                ov_e = min(seg_frac_e, z_e)
                if ov_s >= ov_e:
                    continue
                span_frac = seg_frac_e - seg_frac_s
                x1 = (ov_s - seg_frac_s) / span_frac * seg_len
                x2 = (ov_e - seg_frac_s) / span_frac * seg_len
                model.add_member_dist_load(
                    f"M{mid}", "Fy", w, w, x1, x2, case=case_name)

            cumulative += seg_len

    def _compute_earthquake_forces(self):
        """Run NZS 1170.5 equivalent static calc using current request inputs."""
        r = self._request
        from types import SimpleNamespace
        geom_ns = SimpleNamespace(
            span=r.span, eave_height=r.eave_height,
            ridge_height=r.eave_height + (r.span / 2.0) * math.tan(
                math.radians(r.roof_pitch)),
            bay_spacing=r.bay_spacing,
        )
        return calculate_earthquake_forces(
            geom_ns, r.load_input.dead_load_roof,
            r.load_input.dead_load_wall, r.load_input.earthquake,
        )

    def _apply_earthquake_loads(self, model, case_name):
        r = self._request
        eq_result = self._compute_earthquake_forces()
        F_uls = eq_result["F_node"]
        sign = 1.0 if case_name == "E+" else -1.0

        eave_nodes = sorted(r.topology.get_eave_nodes(), key=lambda n: n.x)
        for node in eave_nodes:
            model.add_node_load(f"N{node.id}", "FX", sign * F_uls,
                                case=case_name)

        # Crane seismic at bracket nodes
        crane = r.load_input.crane
        if crane is not None:
            gc_total = crane.dead_left + crane.dead_right
            qc_total = crane.live_left + crane.live_right
            crane_wt = gc_total + 0.6 * qc_total
            if crane_wt > 0:
                Cd_uls = eq_result["Cd_uls"]
                F_crane = Cd_uls * crane_wt / 2.0
                bracket_nodes = self._get_bracket_nodes()
                for node in bracket_nodes:
                    model.add_node_load(f"N{node.id}", "FX",
                                        sign * F_crane, case=case_name)

    def _apply_crane_vertical(self, model, case_name, left_load, right_load):
        """Apply vertical crane loads (dead or live) to bracket nodes."""
        bracket_nodes = self._get_bracket_nodes()
        if len(bracket_nodes) < 2:
            return
        model.add_node_load(f"N{bracket_nodes[0].id}", "FY",
                            -left_load, case=case_name)
        model.add_node_load(f"N{bracket_nodes[-1].id}", "FY",
                            -right_load, case=case_name)

    def _apply_crane_dead(self, model, case_name):
        crane = self._request.load_input.crane
        self._apply_crane_vertical(model, case_name,
                                   crane.dead_left, crane.dead_right)

    def _apply_crane_live(self, model, case_name):
        crane = self._request.load_input.crane
        self._apply_crane_vertical(model, case_name,
                                   crane.live_left, crane.live_right)

    def _apply_crane_transverse(self, model, case_name):
        crane = self._request.load_input.crane
        if crane is None:
            return
        bracket_nodes = self._get_bracket_nodes()
        if len(bracket_nodes) < 2:
            return
        tc = next((t for t in crane.transverse_uls + crane.transverse_sls
                   if t.name == case_name), None)
        if tc is None:
            return
        model.add_node_load(f"N{bracket_nodes[0].id}", "FX",
                            tc.left, case=case_name)
        model.add_node_load(f"N{bracket_nodes[-1].id}", "FX",
                            tc.right, case=case_name)

    def _get_bracket_nodes(self):
        """Find crane bracket nodes (same logic as SpaceGassWriter)."""
        r = self._request
        crane = r.load_input.crane
        if crane is None:
            return []
        h = crane.rail_height
        bracket_nodes = [
            n for n in r.topology.nodes.values()
            if abs(n.y - h) < 0.01 and n.y > 0
        ]
        return sorted(bracket_nodes, key=lambda n: n.x)

    # ── Result extraction ──

    def _extract_results(self, model: FEModel3D, case_name: str) -> CaseResult:
        r = self._request
        members = {}
        for mid in r.topology.members:
            m = model.members[f"M{mid}"]
            L = m.L()

            stations = []
            for i in range(NUM_STATIONS):
                x = i / (NUM_STATIONS - 1) * L
                pct = i / (NUM_STATIONS - 1) * 100
                # Negate moment and axial to match standard convention:
                # standard: +moment = sagging, +axial = tension
                # PyNite: +moment = hogging, +axial = compression
                axial = -m.axial(x, "LC")
                shear = m.shear("Fy", x, "LC")
                moment = -m.moment("Mz", x, "LC")
                # Local-y deflection in mm (PyNite returns metres).
                # Negate so positive = sagging (into frame interior), matching
                # the convention already used for axial and moment extraction.
                dy_local = -m.deflection('dy', x, "LC") * 1000
                # Local-x deflection in mm (PyNite raw — do NOT negate).
                # Used only by the δ diagram renderer to reconstruct the
                # global deformation vector via member-angle rotation.
                dx_local = m.deflection('dx', x, "LC") * 1000
                stations.append(MemberStationResult(
                    position=x, position_pct=pct,
                    axial=axial, shear=shear, moment=moment,
                    dy_local=dy_local,
                    dx_local=dx_local,
                ))

            mr = MemberResult(member_id=mid, stations=stations)
            mr.compute_extremes()
            members[mid] = mr

        deflections = {}
        for nid in r.topology.nodes:
            name = f"N{nid}"
            node = model.nodes[name]
            dx = node.DX.get("LC", 0.0) * 1000  # m -> mm
            dy = node.DY.get("LC", 0.0) * 1000
            rz = node.RZ.get("LC", 0.0)
            deflections[nid] = NodeResult(nid, dx, dy, rz)

        reactions = {}
        for base_node in r.topology.get_base_nodes():
            name = f"N{base_node.id}"
            node = model.nodes[name]
            fx = node.RxnFX.get("LC", 0.0)
            fy = node.RxnFY.get("LC", 0.0)
            mz = node.RxnMZ.get("LC", 0.0)
            reactions[base_node.id] = ReactionResult(base_node.id, fx, fy, mz)

        return CaseResult(case_name, members, deflections, reactions)

    # ── Combinations ──

    def _get_combinations(self):
        """Get NZS 1170.0 combinations using existing build_combinations()."""
        r = self._request
        wind_names = [wc.name for wc in r.load_input.wind_cases]
        eq_names = ["E+", "E-"] if r.load_input.earthquake else None

        eq_sls_factor = 1.0
        if r.load_input.earthquake and hasattr(r.load_input.earthquake, 'R_sls'):
            eq_result = self._compute_earthquake_forces()
            # SLS EQ factor = F_node_sls / F_node_uls (scales the ULS case)
            if eq_result["F_node"] > 0:
                eq_sls_factor = eq_result["F_node_sls"] / eq_result["F_node"]

        crane = r.load_input.crane
        crane_gc = "Gc" if crane else None
        crane_qc = "Qc" if crane else None
        crane_hc_uls = [tc.name for tc in crane.transverse_uls] if crane else None
        crane_hc_sls = [tc.name for tc in crane.transverse_sls] if crane else None

        uls, sls, groups = build_combinations(
            wind_case_names=wind_names,
            ws_factor=r.load_input.ws_factor,
            eq_case_names=eq_names,
            eq_sls_factor=eq_sls_factor,
            crane_gc_name=crane_gc,
            crane_qc_name=crane_qc,
            crane_hc_uls_names=crane_hc_uls,
            crane_hc_sls_names=crane_hc_sls,
        )

        from portal_frame.standards.combinations_nzs1170_0 import LoadCombination
        combos = []
        for i, (name, desc, factors) in enumerate(uls):
            combos.append(LoadCombination(name, desc, factors, 101 + i))
        for i, (name, desc, factors) in enumerate(sls):
            combos.append(LoadCombination(name, desc, factors, 201 + i))
        return combos
