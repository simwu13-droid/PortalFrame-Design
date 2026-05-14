"""Section usage aggregator — per-section length + mass over a topology."""

import math
from dataclasses import dataclass

STEEL_DENSITY_KG_M3 = 7850.0


@dataclass(eq=True)
class SectionUsage:
    section_name: str
    length_m: float
    mass_kg: float


def compute_section_usage(topology, section_lookup) -> dict[str, SectionUsage]:
    """Aggregate per-section length and mass across all members in topology.

    Args:
        topology: FrameTopology with section_assignments populated.
        section_lookup: dict[str, CFS_Section] used to read Ax (mm^2).
            Sections missing from the lookup contribute length but mass=0.
    Returns:
        dict mapping section_name -> SectionUsage (sorted insertion order).
    """
    sec_map = topology.section_assignments or {}
    accum: dict[str, list[float]] = {}  # name -> [length_m, mass_kg]

    for m in topology.members.values():
        name = sec_map.get(m.section_id)
        if name is None:
            continue
        n1 = topology.nodes[m.node_start]
        n2 = topology.nodes[m.node_end]
        L = math.hypot(n2.x - n1.x, n2.y - n1.y)

        sec = section_lookup.get(name)
        # Ax is in mm^2; mass per metre = density * area (m^2)
        mass_per_m = (
            STEEL_DENSITY_KG_M3 * (sec.Ax * 1e-6) if sec is not None else 0.0
        )
        mass = L * mass_per_m

        if name not in accum:
            accum[name] = [0.0, 0.0]
        accum[name][0] += L
        accum[name][1] += mass

    return {
        name: SectionUsage(name, vals[0], vals[1])
        for name, vals in accum.items()
    }
