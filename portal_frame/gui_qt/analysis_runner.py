"""Minimal Qt-side analysis pipeline for the M2 vertical slice.

Two pure functions, no PySide6 imports:

- ``build_request`` composes an AnalysisRequest from primitive parameters
  (no ``app`` object). Used by the Qt Frame tab.
- ``run_pynite_analysis`` runs PyNiteSolver and returns AnalysisOutput.

The existing ``gui/analysis_runner.py`` takes a Tk ``app`` and reads
StringVars. Until orchestration is lifted (own milestone), M2 reaches
directly into the backend with the smallest possible surface.
"""
from __future__ import annotations

from portal_frame.analysis.results import AnalysisOutput
from portal_frame.models.crane import CraneInputs
from portal_frame.models.geometry import CanopyConfig, PortalFrameGeometry
from portal_frame.models.loads import EarthquakeInputs, LoadInput
from portal_frame.models.sections import CFS_Section
from portal_frame.models.stiffeners import StiffenerLayout
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.standards.stiffener_optimiser import OptimiserInputs


def _compose_geometry(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    roof_pitch_2: float | None,
    bay_spacing: float,
    roof_type: str,
    crane: CraneInputs | None,
    column_layout: StiffenerLayout | None,
    rafter_layout: StiffenerLayout | None,
    canopy_left: CanopyConfig | None,
    canopy_right: CanopyConfig | None,
) -> PortalFrameGeometry:
    """Compose the PortalFrameGeometry shared by build_request and build_optimiser_inputs."""
    geometry = PortalFrameGeometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane_rail_height=crane.rail_height if crane is not None else None,
    )
    geometry.column_stiffeners = column_layout
    geometry.rafter_stiffeners = rafter_layout
    # Mono-pitch: left and right columns have different heights (eave vs ridge),
    # so the left-column layout cannot be mirrored to the right column.
    # Disable mirroring for mono so the right column stays at its base section.
    if roof_type == "mono" and column_layout is not None:
        geometry.mirror_columns = False
    if canopy_left is not None:
        geometry.canopy_left = canopy_left
    if canopy_right is not None:
        geometry.canopy_right = canopy_right
    return geometry


def build_request(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    bay_spacing: float,
    column_section_name: str,
    rafter_section_name: str,
    sections: dict[str, CFS_Section],
    roof_pitch_2: float | None = None,
    roof_type: str = "gable",
    supports: SupportCondition | None = None,
    load_input: LoadInput | None = None,
    dead_load_roof: float = 0.0,
    dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
    wind_cases: list | None = None,
    earthquake: EarthquakeInputs | None = None,
    crane: CraneInputs | None = None,
    column_layout: StiffenerLayout | None = None,
    rafter_layout: StiffenerLayout | None = None,
    canopy_left: CanopyConfig | None = None,
    canopy_right: CanopyConfig | None = None,
) -> AnalysisRequest:
    """Compose an AnalysisRequest from explicit primitive inputs.

    Raises KeyError if either section name is missing from sections dict.
    """
    col_sec = sections[column_section_name]
    raf_sec = sections[rafter_section_name]

    geometry = _compose_geometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
    topology = geometry.to_topology_with_sections(
        column_section_name, rafter_section_name
    )

    if load_input is None:
        load_input = LoadInput(
            dead_load_roof=dead_load_roof,
            dead_load_wall=dead_load_wall,
            live_load_roof=live_load_roof,
            wind_cases=list(wind_cases) if wind_cases else [],
            earthquake=earthquake,
            crane=crane,
        )

    return AnalysisRequest(
        topology=topology,
        column_section=col_sec,
        rafter_section=raf_sec,
        supports=supports or SupportCondition(),
        load_input=load_input,
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        bay_spacing=bay_spacing,
    )


def build_optimiser_inputs(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    bay_spacing: float,
    column_section_name: str,
    rafter_section_name: str,
    sections: dict[str, CFS_Section],
    roof_pitch_2: float | None = None,
    roof_type: str = "gable",
    supports: SupportCondition | None = None,
    dead_load_roof: float = 0.0,
    dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
    wind_cases: list | None = None,
    earthquake: EarthquakeInputs | None = None,
    crane: CraneInputs | None = None,
    column_layout: StiffenerLayout | None = None,
    rafter_layout: StiffenerLayout | None = None,
    canopy_left: CanopyConfig | None = None,
    canopy_right: CanopyConfig | None = None,
    sls_apex_ratio_wind: int = 180,
    sls_apex_ratio_eq: int = 360,
    sls_drift_ratio_wind: int = 150,
    sls_drift_ratio_eq: int = 300,
) -> OptimiserInputs:
    """Compose OptimiserInputs from explicit primitive inputs.

    Reuses build_request for load_input/supports composition and
    _compose_geometry for the geometry, so the optimiser sees exactly the
    same model as the main analysis path.

    Raises KeyError if either section name is missing from `sections`.
    L_col = eave_height, L_raf = 1.5 — mirrors the app.py design-check
    fallback because the Qt UI does not expose effective-length inputs.
    """
    req = build_request(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        bay_spacing=bay_spacing,
        column_section_name=column_section_name,
        rafter_section_name=rafter_section_name,
        sections=sections,
        roof_pitch_2=roof_pitch_2,
        roof_type=roof_type,
        supports=supports,
        dead_load_roof=dead_load_roof,
        dead_load_wall=dead_load_wall,
        live_load_roof=live_load_roof,
        wind_cases=wind_cases,
        earthquake=earthquake,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
    geometry = _compose_geometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
        roof_type=roof_type,
        crane=crane,
        column_layout=column_layout,
        rafter_layout=rafter_layout,
        canopy_left=canopy_left,
        canopy_right=canopy_right,
    )
    return OptimiserInputs(
        geometry=geometry,
        loads=req.load_input,
        supports=req.supports,
        column_section_name=column_section_name,
        rafter_section_name=rafter_section_name,
        section_library=sections,
        L_col=eave_height,
        L_raf=1.5,
        sls_apex_ratio_wind=sls_apex_ratio_wind,
        sls_apex_ratio_eq=sls_apex_ratio_eq,
        sls_drift_ratio_wind=sls_drift_ratio_wind,
        sls_drift_ratio_eq=sls_drift_ratio_eq,
    )


def run_pynite_analysis(request: AnalysisRequest) -> AnalysisOutput:
    """Run PyNite on the request and return the populated AnalysisOutput."""
    # Imported lazily — pulling in PyNite (and its matplotlib dependency)
    # costs ~0.5 s, so it is kept off the app-startup path.
    from portal_frame.solvers.pynite_solver import PyNiteSolver

    solver = PyNiteSolver()
    solver.build_model(request)
    solver.solve()
    if solver.output is None:
        raise RuntimeError("PyNiteSolver produced no output after solve()")
    return solver.output
