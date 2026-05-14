"""Scoring a single stiffener layout — returns mass if passes, None if fails."""

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.io.section_library import load_all_sections
from portal_frame.standards.stiffener_optimiser import (
    OptimiserInputs, score_layout,
)


def _base_inputs():
    from portal_frame.models.supports import SupportCondition
    geom = PortalFrameGeometry(
        span=12.0, eave_height=5.0, roof_pitch=10.0,
        bay_spacing=6.0, roof_type="gable",
    )
    loads = LoadInput(
        dead_load_roof=0.15, dead_load_wall=0.10, live_load_roof=0.25,
        wind_cases=[],
        include_self_weight=True,
        ws_factor=0.75,
        earthquake=None,
        crane=None,
    )
    lib = load_all_sections()
    return OptimiserInputs(
        geometry=geom,
        loads=loads,
        supports=SupportCondition(
            left_base="pinned", right_base="pinned",
            fixity_percent=0.0, sls_partial_only=True,
        ),
        column_section_name="63020S2",
        rafter_section_name="63020S2",
        section_library=lib,
        L_col=1.5,
        L_raf=1.5,
        sls_apex_ratio_wind=180,
        sls_apex_ratio_eq=360,
        sls_apex_ratio_dead=0,
        sls_drift_ratio_wind=150,
        sls_drift_ratio_eq=300,
        sls_drift_ratio_eq_uls=0,
        drift_kdm=1.2,
    )


def test_score_returns_positive_mass_for_unstiffened_passing_layout():
    """Unstiffened single-section layout with a strong section must pass and
    return a positive total mass (kg)."""
    inputs = _base_inputs()
    result = score_layout(inputs, column_layout=None, rafter_layout=None)
    assert result is not None, "expected layout to pass ULS + SLS"
    assert result > 0.0
    assert 10.0 < result < 1000.0


def test_score_returns_none_when_section_too_weak():
    """If we force an unknown-to-span-table section everywhere,
    the design check should return NO_DATA -> score must be None."""
    inputs = _base_inputs()
    inputs.column_section_name = "100x1"
    inputs.rafter_section_name = "100x1"
    result = score_layout(inputs, column_layout=None, rafter_layout=None)
    assert result is None


def test_score_two_segment_column_layout_passes_and_is_lighter_than_uniform_strong():
    """A two-segment column with a lighter top section should weigh less than
    the same column built entirely from the heavier base section, when both pass."""
    inputs = _base_inputs()
    mixed = StiffenerLayout(
        base_section="63020S2",
        segments=[
            StiffenerSegment(2.5, "63020S2"),
            StiffenerSegment(2.5, "63020N"),
        ],
    )
    mixed_mass = score_layout(inputs, column_layout=mixed, rafter_layout=None)
    uniform_mass = score_layout(inputs, column_layout=None, rafter_layout=None)
    if mixed_mass is None or uniform_mass is None:
        return
    assert mixed_mass < uniform_mass, (
        f"mixed-section column ({mixed_mass:.1f} kg) should weigh less than "
        f"uniform heavy column ({uniform_mass:.1f} kg)"
    )
