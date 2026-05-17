"""NZS 1170.2:2021 §B.4 — Attached canopy wind pressure coefficients.

Implements Table B.9 (open canopies/awnings, wind normal to building wall)
and a conservative fallback for parallel wind (theta=90/270 deg).

Sign convention: Cp,n_pos > 0 = net downward; Cp,n_neg < 0 = net uplift.
Both values must be considered as separate design cases.
"""

# ─── Table B.9 ────────────────────────────────────────────────────────────────
# Lower range (hc/h < 0.5): hc/h breakpoints and (Cp,n_pos, Cp,n_neg)
_B9_LOW: list[tuple[float, float, float]] = [
    (0.1, 1.2, -0.2),
    (0.2, 0.7, -0.2),
    (0.5, 0.4, -0.2),
]
# Upper range (hc/h >= 0.5): positive Cp,n only; negative uses formula
_B9_HIGH_POS: list[tuple[float, float]] = [
    (0.5,  0.5),
    (0.75, 0.4),
    (1.0,  0.2),
]
# Coefficients for the negative formula at upper range breakpoints
# formula: cpn_neg = max(-1.5, -0.3 - coeff * (hc/wc))
_B9_HIGH_NEG_COEFF: list[tuple[float, float]] = [
    (0.5,  0.0),
    (0.75, 0.2),
    (1.0,  0.6),
]

_B9_HCH_MIN = 0.1   # minimum hc/h in table (clamp below this)
_B9_HCH_MAX = 1.0   # maximum hc/h in table (out-of-range above this)
_B9_PITCH_MAX = 10.0  # deg; §B.4 applies for slope <= 10° only


def _interp1d(table: list[tuple], x: float) -> tuple:
    """Linear interpolation on a sorted (x, ...) table. Clamps at boundaries."""
    if x <= table[0][0]:
        return table[0][1:]
    if x >= table[-1][0]:
        return table[-1][1:]
    for i in range(len(table) - 1):
        x0, x1 = table[i][0], table[i + 1][0]
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            vals = tuple(
                table[i][j] + t * (table[i + 1][j] - table[i][j])
                for j in range(1, len(table[i]))
            )
            return vals
    return table[-1][1:]


def attached_canopy_cpn(
    hc: float,
    h: float,
    wc: float,
    canopy_pitch_deg: float,
    case_type: str,  # "normal" (W1-W4, theta=0) | "parallel" (W5-W8, theta=90/270)
) -> tuple[float, float, bool]:
    """Return (Cp,n_pos, Cp,n_neg, in_range) per NZS 1170.2:2021 §B.4 Table B.9."""
    hch = hc / h if h > 0 else 0.0

    # Out-of-range checks
    if hch > _B9_HCH_MAX or canopy_pitch_deg > _B9_PITCH_MAX:
        return 0.0, 0.0, False

    if case_type == "parallel":
        # §B.4 directs use of free-roof Tables B.4(A)/(B) for parallel wind.
        # Conservative fallback: 75% of normal downward Cp,n, in_range=False signals fallback.
        hch_clamped = max(hch, _B9_HCH_MIN)
        if hch_clamped < 0.5:
            (cpn_pos, _) = _interp1d(_B9_LOW, hch_clamped)
        else:
            (cpn_pos,) = _interp1d(_B9_HIGH_POS, hch_clamped)
        fallback = float(cpn_pos * 0.75)
        return fallback, -fallback, False

    # Normal wind (theta=0 deg): Table B.9
    if hch < 0.5:
        # Lower range (hc/h < 0.5); clamp below minimum table entry
        hch_clamped = max(hch, _B9_HCH_MIN)
        cpn_pos, cpn_neg = _interp1d(_B9_LOW, hch_clamped)
        return float(cpn_pos), float(cpn_neg), True
    else:
        # Upper range (hc/h >= 0.5)
        (cpn_pos,) = _interp1d(_B9_HIGH_POS, hch)
        # Negative Cp,n uses formula: max(-1.5, -0.3 - coeff * (hc/wc))
        # where "max" means the value with lower magnitude (less negative).
        hc_over_wc = hc / wc if wc > 0 else 0.0
        (coeff,) = _interp1d(_B9_HIGH_NEG_COEFF, hch)
        formula = -0.3 - coeff * hc_over_wc
        cpn_neg = max(-1.5, formula)   # max of two negatives = less negative
        return float(cpn_pos), float(cpn_neg), True


def _compute_canopy_loads_from_table(
    case_name: str,
    canopy_left,   # CanopyConfig | None
    canopy_right,  # CanopyConfig | None
    cpn_table: dict,
    qu: float,
) -> list:
    """Build CanopyWindLoad list from GUI table Cp,n*Ka values.

    cpn_table[side]["normal_up"]  = Cp,n*Ka for W1, W3 (uplift)
    cpn_table[side]["normal_dn"]  = Cp,n*Ka for W2, W4 (downward)
    cpn_table[side]["parallel"]   = Cp,n*Ka for W5-W8 (parallel)
    """
    from portal_frame.models.loads import CanopyWindLoad

    is_parallel = case_name in ("W5", "W6", "W7", "W8")
    is_uplift = case_name in ("W1", "W3")

    loads = []
    for side, cfg in (("left", canopy_left), ("right", canopy_right)):
        if cfg is None or not cfg.enabled:
            continue
        side_cpn = cpn_table.get(side, {})
        if is_parallel:
            cpn_net = side_cpn.get("parallel", 0.0)
        elif is_uplift:
            cpn_net = side_cpn.get("normal_up", 0.0)
        else:
            cpn_net = side_cpn.get("normal_dn", 0.0)
        pressure_kpa = float(cpn_net * qu)
        loads.append(CanopyWindLoad(side=side, pressure_kpa=pressure_kpa, in_range=True))
    return loads


def _compute_canopy_loads(
    case_name: str,
    canopy_left,   # CanopyConfig | None
    canopy_right,  # CanopyConfig | None
    eave_height: float,
    qu: float,
) -> list:
    """Build CanopyWindLoad list for one wind case.

    W1, W3 = uplift dominant -> use negative Cp,n (uplift on canopy)
    W2, W4 = downward dominant -> use positive Cp,n (downward on canopy)
    W5-W8  = transverse (parallel to canopy axis) -> fallback
    """
    from portal_frame.models.loads import CanopyWindLoad

    # Determine case type and which Cp,n sign to apply
    if case_name in ("W1", "W3"):
        case_type = "normal"
        use_sign = "neg"   # uplift cases: apply negative (uplift) pressure
    elif case_name in ("W2", "W4"):
        case_type = "normal"
        use_sign = "pos"   # downward cases: apply positive (downward) pressure
    else:  # W5-W8 transverse
        case_type = "parallel"
        use_sign = "pos"   # fallback: downward pressure

    loads = []
    for side, cfg in (("left", canopy_left), ("right", canopy_right)):
        if cfg is None or not cfg.enabled:
            continue
        h = eave_height
        hc = cfg.attach_height
        wc = cfg.projection  # canopy projection = canopy width

        if cfg.wind_mode == "manual":
            cpn = (cfg.manual_cpn_lower if use_sign == "neg"
                   else cfg.manual_cpn_upper)
            in_range = False
        else:
            cpn_pos, cpn_neg, in_range = attached_canopy_cpn(
                hc=hc, h=h, wc=wc,
                canopy_pitch_deg=cfg.pitch_deg,
                case_type=case_type,
            )
            cpn = cpn_neg if use_sign == "neg" else cpn_pos

        pressure_kpa = float(cpn * qu)  # signed: negative = uplift
        loads.append(CanopyWindLoad(side=side, pressure_kpa=pressure_kpa,
                                    in_range=in_range))
    return loads
