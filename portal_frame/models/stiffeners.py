"""Stiffener layout data model — segmented sections along a member axis."""

from dataclasses import dataclass, field

LENGTH_TOL_M = 1e-3  # ±1 mm tolerance for layout/member-length matching


@dataclass
class StiffenerSegment:
    """One segment along a column or rafter, with its own CFS section."""
    length_m: float
    section_name: str


@dataclass
class StiffenerLayout:
    """Ordered stiffener segments along a column or rafter.

    Segments are interpreted from the *start* joint of the member:
      - Column: start = base, end = knee
      - Rafter: start = knee, end = apex (left rafter); when mirrored to the
        right rafter the segments are reversed so the knee end stays at the
        knee end of the mirrored member.
    """
    base_section: str
    segments: list[StiffenerSegment] = field(default_factory=list)

    @property
    def total_length(self) -> float:
        return sum(s.length_m for s in self.segments)

    def section_names(self) -> set[str]:
        names = {self.base_section}
        names.update(s.section_name for s in self.segments)
        return names


def validate_layout_length(layout: StiffenerLayout,
                           member_length_m: float) -> None:
    """Raise ValueError if layout total != member length within tolerance."""
    if not layout.segments:
        raise ValueError(
            "StiffenerLayout must have at least one segment "
            "(use None for an unsegmented member instead)."
        )
    delta = abs(layout.total_length - member_length_m)
    if delta > LENGTH_TOL_M:
        raise ValueError(
            f"StiffenerLayout total length {layout.total_length:.4f} m "
            f"does not match member length {member_length_m:.4f} m "
            f"(delta {delta*1000:.2f} mm)."
        )
