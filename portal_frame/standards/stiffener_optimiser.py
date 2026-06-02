"""Stiffener layout optimiser — scoring + grid search.

Given a frame and a set of acceptable sections, find the lightest layout
that still passes ULS (CFS capacity) and SLS (apex deflection + eave drift).
"""

from __future__ import annotations

import copy
import math
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import Callable, Iterator, Optional

from portal_frame.analysis.section_usage import compute_section_usage
from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver
from portal_frame.standards.cfs_check import check_all_members
from portal_frame.standards.serviceability import (
    check_apex_deflection, check_eave_drift,
)


@dataclass
class OptimiserInputs:
    """Everything `score_layout` needs to evaluate one candidate."""
    geometry: PortalFrameGeometry
    loads: LoadInput               # wind/EQ/crane live INSIDE LoadInput
    supports: SupportCondition
    column_section_name: str
    rafter_section_name: str
    section_library: dict
    L_col: float
    L_raf: float
    sls_apex_ratio_wind: int = 180
    sls_apex_ratio_eq: int = 360
    sls_apex_ratio_dead: int = 0
    sls_drift_ratio_wind: int = 150
    sls_drift_ratio_eq: int = 300
    sls_drift_ratio_eq_uls: int = 0
    drift_kdm: float = 1.2


def _scale_layout_to_length(
    layout: StiffenerLayout | None, new_length_m: float,
) -> StiffenerLayout | None:
    """Return a copy of `layout` with segment lengths scaled to `new_length_m`.

    Preserves section assignments and segment count; only resizes lengths
    proportionally so the new total exactly equals `new_length_m`. Returns
    None if `layout` is None.
    """
    if layout is None:
        return None
    total = layout.total_length
    if total <= 0:
        return None
    scale = new_length_m / total
    segs = [StiffenerSegment(s.length_m * scale, s.section_name)
            for s in layout.segments]
    # Absorb any float drift in the last segment so the sum is exact.
    diff = new_length_m - sum(s.length_m for s in segs)
    if segs:
        segs[-1] = StiffenerSegment(segs[-1].length_m + diff,
                                    segs[-1].section_name)
    return StiffenerLayout(base_section=layout.base_section, segments=segs)


def _apply_layouts_to_geometry(
    geom: PortalFrameGeometry,
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
) -> None:
    """Assign column/rafter layouts to `geom`, scaling to the right side when
    member lengths differ.

    - Mono-pitch: right column is taller than the left. Mirror is disabled
      and a scaled right-column layout is provided so the right column gets
      the same section assignments at proportional positions.
    - Asymmetric gable (roof_pitch_2 != roof_pitch): left and right rafter
      lengths differ. Mirror is disabled and a scaled right-rafter layout
      is provided.
    Without this, the un-laid-out side keeps the base section name (e.g.
    "50x1"), which may not exist in the span table and will fail capacity
    checks even when the chosen stiffener section would pass.
    """
    geom.column_stiffeners = column_layout
    geom.rafter_stiffeners = rafter_layout

    # Columns
    if geom.roof_type == "mono":
        geom.mirror_columns = False
        right_col_length = geom.ridge_height  # right column runs 0 → ridge_height
        geom.column_stiffeners_right = _scale_layout_to_length(
            column_layout, right_col_length)
    else:
        geom.mirror_columns = True
        geom.column_stiffeners_right = None

    # Rafters
    rise = geom.ridge_height - geom.eave_height
    if geom.roof_type == "mono":
        # Single rafter — no right rafter to mirror to.
        geom.mirror_rafters = True
        geom.rafter_stiffeners_right = None
    else:
        left_raf_length = math.hypot(geom.apex_x, rise)
        right_raf_length = math.hypot(geom.span - geom.apex_x, rise)
        if abs(left_raf_length - right_raf_length) < 1e-3:
            geom.mirror_rafters = True
            geom.rafter_stiffeners_right = None
        else:
            geom.mirror_rafters = False
            geom.rafter_stiffeners_right = _scale_layout_to_length(
                rafter_layout, right_raf_length)


def score_layout(
    inputs: OptimiserInputs,
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
) -> float | None:
    """Run the full pipeline for one candidate. Returns mass (kg) or None.

    Returns None if:
    - Any member fails ULS capacity check (FAIL or NO_DATA)
    - Any SLS deflection check fails
    - The solver raises an exception

    Returns total steel mass (kg) across all members if the design passes.
    """
    geom = copy.deepcopy(inputs.geometry)
    _apply_layouts_to_geometry(geom, column_layout, rafter_layout)

    col_sec = inputs.section_library.get(inputs.column_section_name)
    raf_sec = inputs.section_library.get(inputs.rafter_section_name)

    # If the named sections don't exist in the library we cannot proceed.
    if col_sec is None or raf_sec is None:
        return None

    topo = geom.to_topology_with_sections(
        inputs.column_section_name, inputs.rafter_section_name)

    req = AnalysisRequest(
        topology=topo,
        column_section=col_sec,
        rafter_section=raf_sec,
        supports=inputs.supports,
        load_input=inputs.loads,
        span=geom.span,
        eave_height=geom.eave_height,
        roof_pitch=geom.roof_pitch,
        bay_spacing=geom.bay_spacing,
    )
    try:
        solver = PyNiteSolver()
        solver.build_model(req)
        solver.solve()
    except Exception:
        return None

    out = solver.output
    if out is None or out.uls_envelope_curves is None:
        return None

    # ULS capacity checks
    design_checks = check_all_members(
        topology=topo,
        envelope_curves=out.uls_envelope_curves,
        column_section=col_sec,
        rafter_section=raf_sec,
        L_col=inputs.L_col,
        L_raf=inputs.L_raf,
        combo_results=out.combo_results,
    )
    for dc in design_checks:
        if dc.status != "PASS":
            return None

    # SLS deflection checks
    apex_checks = check_apex_deflection(
        topology=topo,
        combo_results=out.combo_results,
        combo_descriptions=out.combo_descriptions,
        limit_ratio_wind=inputs.sls_apex_ratio_wind,
        limit_ratio_eq=inputs.sls_apex_ratio_eq,
        limit_ratio_dead=inputs.sls_apex_ratio_dead,
    )
    drift_checks = check_eave_drift(
        topology=topo,
        combo_results=out.combo_results,
        combo_descriptions=out.combo_descriptions,
        limit_ratio_wind=inputs.sls_drift_ratio_wind,
        limit_ratio_eq=inputs.sls_drift_ratio_eq,
        limit_ratio_eq_uls=inputs.sls_drift_ratio_eq_uls,
        k_dm=inputs.drift_kdm,
    )
    for sls in (*apex_checks, *drift_checks):
        if sls.status != "PASS":
            return None

    # Compute and return total steel mass
    usage = compute_section_usage(topo, inputs.section_library)
    return sum(u.mass_kg for u in usage.values())


def enumerate_candidates(
    *,
    member_length_m: float,
    section_names: list[str],
    max_segments: int,
    snap_m: float = 0.5,
    min_seg_m: float = 0.5,
) -> Iterator[StiffenerLayout]:
    """Yield candidate StiffenerLayouts for one member.

    Uniform 1-segment layout for each section, then mixed layouts up to
    max_segments. Segments shorter than min_seg_m are excluded. All-same-section
    multi-segment layouts are skipped (already emitted as uniform 1-segment).
    """
    if member_length_m <= 0 or not section_names:
        return

    # Uniform 1-segment layouts
    for name in section_names:
        yield StiffenerLayout(
            base_section=name,
            segments=[StiffenerSegment(member_length_m, name)],
        )

    if max_segments < 2:
        return

    def _split_lengths(n_segs: int) -> Iterator[list[float]]:
        def _rec(remaining: float, segs_left: int) -> Iterator[list[float]]:
            if segs_left == 1:
                if remaining + 1e-9 >= min_seg_m:
                    yield [remaining]
                return
            L = min_seg_m
            while L <= remaining - min_seg_m + 1e-9:
                for rest in _rec(remaining - L, segs_left - 1):
                    yield [L, *rest]
                L += snap_m
        yield from _rec(member_length_m, n_segs)

    def _section_tuples(n_segs: int) -> Iterator[tuple[str, ...]]:
        def _rec(prefix: tuple[str, ...]) -> Iterator[tuple[str, ...]]:
            if len(prefix) == n_segs:
                yield prefix
                return
            for n in section_names:
                yield from _rec(prefix + (n,))
        for combo in _rec(()):
            if len(set(combo)) > 1:  # skip all-same → already emitted as uniform
                yield combo

    for n_segs in range(2, max_segments + 1):
        for lengths in _split_lengths(n_segs):
            for names in _section_tuples(n_segs):
                yield StiffenerLayout(
                    base_section=names[0],
                    segments=[
                        StiffenerSegment(L, name)
                        for L, name in zip(lengths, names)
                    ],
                )


@dataclass
class OptimiserResult:
    column_layout: StiffenerLayout | None
    rafter_layout: StiffenerLayout | None
    mass_kg: float


def _predict_mass(
    inputs: OptimiserInputs,
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
) -> float:
    """Total steel mass (kg) for one layout pair WITHOUT running analysis.

    Mass is fully determined by the topology + section areas, so we can sort
    candidates cheaply before any FEM solve. Returns +inf if the layout is
    invalid (missing sections) so it sinks to the end of the sort order.
    """
    geom = copy.copy(inputs.geometry)
    _apply_layouts_to_geometry(geom, column_layout, rafter_layout)
    try:
        topo = geom.to_topology_with_sections(
            inputs.column_section_name, inputs.rafter_section_name)
    except Exception:
        return math.inf
    usage = compute_section_usage(topo, inputs.section_library)
    return sum(u.mass_kg for u in usage.values())


def _strongest_uniform_layout(
    inputs: OptimiserInputs, family: list[str], member_length_m: float,
) -> StiffenerLayout | None:
    """Uniform 1-segment layout using the largest-Ax section in the family.

    Used as a "strong reference" for the other member during decoupled
    search so the held-fixed side does not mask failures on the side
    being optimised. Returns None if the family is empty.
    """
    if not family:
        return None
    best_name = max(family, key=lambda n: getattr(
        inputs.section_library.get(n), "Ax", 0.0) or 0.0)
    return StiffenerLayout(
        base_section=best_name,
        segments=[StiffenerSegment(member_length_m, best_name)],
    )


# Worker-process globals populated by `_worker_init` so per-task payloads
# only need to carry the two layouts (not the whole OptimiserInputs).
_WORKER_INPUTS: OptimiserInputs | None = None


def _worker_init(inputs: OptimiserInputs, span_payload: tuple) -> None:
    """ProcessPoolExecutor initializer — runs ONCE per worker process.

    Caches `inputs` in module-level state so per-task overhead is just
    the (column_layout, rafter_layout) pair. Also installs the pre-parsed
    span-table dicts so workers don't each re-parse the xlsx via openpyxl
    on first lookup.
    """
    global _WORKER_INPUTS
    _WORKER_INPUTS = inputs
    nc, mbx, vy, lengths = span_payload
    from portal_frame.standards import cfs_span_table as _cst
    _cst._NC_TABLE = nc
    _cst._MBX_TABLE = mbx
    _cst._VY_TABLE = vy
    _cst._TABLE_LENGTHS = lengths


def _score_pair_worker(
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
) -> float | None:
    """Worker-side scoring — reads `inputs` from the per-process global."""
    return score_layout(_WORKER_INPUTS, column_layout=column_layout,
                        rafter_layout=rafter_layout)


def _build_span_payload() -> tuple:
    """Eager-load the span table in the main process and return its dicts.

    Shipping these to worker processes via the pool initializer avoids
    32× redundant xlsx parses when `workers` is large.
    """
    from portal_frame.standards import cfs_span_table as _cst
    _cst._ensure_loaded()
    return (_cst._NC_TABLE, _cst._MBX_TABLE, _cst._VY_TABLE, _cst._TABLE_LENGTHS)


SOLVER_MODES = ("optimal", "fast", "quickest")


def find_lightest_layout(
    inputs: OptimiserInputs,
    *,
    column_family: list[str],
    rafter_family: list[str],
    column_max_segments: int = 2,
    rafter_max_segments: int = 2,
    snap_m: float = 0.5,
    min_seg_m: float = 0.5,
    progress: Optional[Callable[[int, int], bool]] = None,
    workers: int = 1,
    mode: str = "optimal",
    optimise_column: bool = True,
    optimise_rafter: bool = True,
    held_column_layout: StiffenerLayout | None = None,
    held_rafter_layout: StiffenerLayout | None = None,
) -> OptimiserResult | None:
    """Hybrid iterative-decoupled + pruned-coupled search.

    Phase 1 (iterative coordinate descent): alternate one-sided searches —
    find lightest column with rafter pinned, then lightest rafter with that
    column pinned, then column again with the new rafter, until total mass
    stops dropping (cap 5 iterations). Each iteration is O(N+M) FEM solves;
    the converged result is a tight feasible upper bound that respects
    cross-coupling between members.

    Phase 2 (pruned coupled verifier): walk all pairs in mass-ascending
    order, skipping any whose predicted mass is ≥ the upper bound. First
    PASS replaces the bound. Usually prunes everything because Phase 1
    already converged tightly.

    Together this preserves provable optimality while greatly reducing
    FEM-solve count vs. unpruned exhaustive search. `progress(done, total)`
    is called after each candidate; return False to cancel.

    `mode` controls the accuracy/speed trade-off:
        - "optimal"  : iterative Phase 1 + Phase 2 verifier (provably optimal)
        - "fast"     : iterative Phase 1 only (skip verifier; ≥99% accuracy)
        - "quickest" : single-pass Phase 1, no iteration, no verifier (~90-95%)
    """
    if mode not in SOLVER_MODES:
        raise ValueError(f"Unknown mode {mode!r}; choose from {SOLVER_MODES}")
    if not (optimise_column or optimise_rafter):
        raise ValueError("At least one of optimise_column / optimise_rafter "
                         "must be True.")
    geom = inputs.geometry
    L_col = geom.eave_height
    rise = geom.ridge_height - geom.eave_height
    if geom.roof_type == "mono":
        L_raf = math.hypot(geom.span, rise)
    else:
        L_raf = math.hypot(geom.apex_x, rise)

    if optimise_column:
        column_candidates: list[StiffenerLayout | None] = [None]
        column_candidates.extend(enumerate_candidates(
            member_length_m=L_col,
            section_names=column_family,
            max_segments=column_max_segments,
            snap_m=snap_m,
            min_seg_m=min_seg_m,
        ))
    else:
        # Column held fixed at the user's current layout.
        column_candidates = [held_column_layout]

    if optimise_rafter:
        rafter_candidates: list[StiffenerLayout | None] = [None]
        rafter_candidates.extend(enumerate_candidates(
            member_length_m=L_raf,
            section_names=rafter_family,
            max_segments=rafter_max_segments,
            snap_m=snap_m,
            min_seg_m=min_seg_m,
        ))
    else:
        rafter_candidates = [held_rafter_layout]

    pairs = [(cl, rl) for cl in column_candidates for rl in rafter_candidates]
    # Soft cap — the hybrid algorithm short-circuits well before evaluating
    # the full space, but a 50k+ candidate list still takes meaningful memory
    # for the sort key precomputation. Tune up if needed.
    MAX_CANDIDATES = 50000
    if len(pairs) > MAX_CANDIDATES:
        raise ValueError(
            f"Search space too large: {len(pairs)} candidates "
            f"(max {MAX_CANDIDATES}). Reduce section family, max_segments, "
            f"or coarsen snap_m."
        )

    # Mode-specific iteration cap and Phase 2 toggle.
    #   optimal : iterate up to 5 times, then run Phase 2 verifier
    #   fast    : iterate up to 5 times, skip Phase 2
    #   quickest: 1 iteration only (single-pass decoupled), skip Phase 2
    if mode == "quickest":
        max_phase1_iters = 1
        run_phase2 = False
    elif mode == "fast":
        max_phase1_iters = 5
        run_phase2 = False
    else:  # "optimal"
        max_phase1_iters = 5
        run_phase2 = True

    phase1_budget = max_phase1_iters * (
        len(column_candidates) + len(rafter_candidates)) + 1
    total = phase1_budget + (len(pairs) if run_phase2 else 0)
    done = 0
    cancelled = False

    def _tick() -> bool:
        nonlocal done, cancelled
        done += 1
        if progress is None:
            return True
        cont = progress(done, total)
        if cont is False:
            cancelled = True
            return False
        return True

    workers = max(1, int(workers))
    executor = None
    if workers > 1:
        span_payload = _build_span_payload()
        executor = ProcessPoolExecutor(
            max_workers=workers,
            initializer=_worker_init,
            initargs=(inputs, span_payload),
        )

    # Memoise predicted mass — sort + Phase 2 prune both hit each pair.
    _predict_cache: dict[tuple[int, int], float] = {}

    def _predict(cl, rl) -> float:
        key = (id(cl), id(rl))
        cached = _predict_cache.get(key)
        if cached is not None:
            return cached
        v = _predict_mass(inputs, cl, rl)
        _predict_cache[key] = v
        return v

    def _score_batch(
        batch: list[tuple[StiffenerLayout | None, StiffenerLayout | None]],
    ) -> list[float | None]:
        """Evaluate a chunk of pairs — parallel via executor, else sequential."""
        if executor is None:
            return [score_layout(inputs, column_layout=cl, rafter_layout=rl)
                    for cl, rl in batch]
        futures = [executor.submit(_score_pair_worker, cl, rl)
                   for cl, rl in batch]
        return [f.result() for f in futures]

    def _walk_chunked(
        ranked_pairs: list[tuple[StiffenerLayout | None, StiffenerLayout | None]],
        upper_mass: float | None = None,
    ) -> OptimiserResult | None:
        """Evaluate sorted pairs in chunks of `workers`. Return lightest PASS.

        Within each chunk all pairs are evaluated so the lightest passing one
        is provably optimal among everything seen so far (chunks are sorted
        ascending). Stops early when a chunk's predicted-mass floor crosses
        `upper_mass` — no remaining pair could improve on it.
        """
        chunk_size = max(1, workers)
        for i in range(0, len(ranked_pairs), chunk_size):
            chunk = ranked_pairs[i:i + chunk_size]
            if upper_mass is not None:
                # Sorted ascending, so once a pair exceeds the bound the rest do too.
                first_pred = _predict(chunk[0][0], chunk[0][1])
                if first_pred >= upper_mass - 1e-9:
                    return None
                chunk = [p for p in chunk
                         if _predict(p[0], p[1])
                         < upper_mass - 1e-9]
                if not chunk:
                    return None
            masses = _score_batch(chunk)
            best_in_chunk: OptimiserResult | None = None
            for (cl, rl), mass in zip(chunk, masses):
                if not _tick():
                    return best_in_chunk
                if mass is not None and (
                        best_in_chunk is None or mass < best_in_chunk.mass_kg):
                    best_in_chunk = OptimiserResult(
                        column_layout=cl, rafter_layout=rl, mass_kg=mass)
            if best_in_chunk is not None:
                return best_in_chunk
        return None

    try:
        # Phase 1: iterative coordinate descent.
        # Start by pinning the rafter to the strongest uniform section so the
        # first column walk is unbiased. Then alternate: each new search uses
        # the previous side's winner as the held layout. Stop when total mass
        # stops dropping (within 0.1 kg) or after `max_phase1_iters`.
        # Seed: if rafter is being optimised use the strongest uniform as a
        # neutral starting reference; if it's being held, use the held layout.
        if optimise_rafter:
            seed_raf = _strongest_uniform_layout(inputs, rafter_family, L_raf)
        else:
            seed_raf = held_rafter_layout
        upper: OptimiserResult | None = None
        prev_mass: float | None = None
        col_layout: StiffenerLayout | None = None
        raf_layout: StiffenerLayout | None = seed_raf

        for _iter in range(max_phase1_iters):
            # Column walk with the current held rafter.
            col_pairs = sorted(
                ((c, raf_layout) for c in column_candidates),
                key=lambda p: _predict(p[0], p[1]))
            col_result = _walk_chunked(col_pairs)
            if cancelled:
                return upper
            if col_result is None:
                # No column passes with this rafter — abandon Phase 1.
                break
            col_layout = col_result.column_layout

            # Rafter walk with the freshly chosen column held.
            raf_pairs = sorted(
                ((col_layout, r) for r in rafter_candidates),
                key=lambda p: _predict(p[0], p[1]))
            raf_result = _walk_chunked(raf_pairs)
            if cancelled:
                return upper
            if raf_result is None:
                break
            raf_layout = raf_result.rafter_layout

            # `raf_result` already verified the (col_layout, raf_layout) pair
            # via _score_batch, so its mass is the true coupled mass.
            upper = OptimiserResult(
                column_layout=col_layout, rafter_layout=raf_layout,
                mass_kg=raf_result.mass_kg)
            if prev_mass is not None and prev_mass - upper.mass_kg < 0.1:
                break  # converged
            prev_mass = upper.mass_kg

        # Phase 2: pruned coupled walk (skipped in "fast" / "quickest" modes).
        if run_phase2:
            ranked_pairs = sorted(
                pairs, key=lambda p: _predict(p[0], p[1]))
            phase2 = _walk_chunked(
                ranked_pairs,
                upper_mass=upper.mass_kg if upper is not None else None,
            )
            if phase2 is not None and (
                    upper is None or phase2.mass_kg < upper.mass_kg):
                upper = phase2

        if progress is not None and not cancelled:
            progress(total, total)
        return upper
    finally:
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)
