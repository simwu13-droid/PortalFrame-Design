"""Pure logic for stiffener editor — segment manipulation, snapping, filtering.

No tkinter imports here. All UI side-effects belong in stiffener_editor.py.
"""

from portal_frame.models.stiffeners import StiffenerSegment

MIN_SEG_M = 0.1  # Minimum segment length to avoid zero-length sub-members


def snap_value(value_m: float, snap_m: float) -> float:
    if snap_m <= 0.0:
        return value_m
    return round(value_m / snap_m) * snap_m


def move_boundary(segments: list[StiffenerSegment], boundary_index: int,
                  new_position_m: float, total_length_m: float
                  ) -> list[StiffenerSegment]:
    """Move the boundary between segments[boundary_index] and [+1] to the
    given absolute position from the start of the member.

    Returns a new list — does not mutate the original.
    """
    cumulative = [0.0]
    for s in segments:
        cumulative.append(cumulative[-1] + s.length_m)

    lo = cumulative[boundary_index] + MIN_SEG_M
    hi = cumulative[boundary_index + 2] - MIN_SEG_M
    pos = max(lo, min(hi, new_position_m))

    new = list(segments)
    new[boundary_index] = StiffenerSegment(
        pos - cumulative[boundary_index], segments[boundary_index].section_name,
    )
    new[boundary_index + 1] = StiffenerSegment(
        cumulative[boundary_index + 2] - pos,
        segments[boundary_index + 1].section_name,
    )
    return new


def split_largest(segments: list[StiffenerSegment],
                  base_section: str) -> list[StiffenerSegment]:
    """Split the longest segment in half, naming both halves like the original."""
    if not segments:
        return [StiffenerSegment(MIN_SEG_M, base_section)]
    idx = max(range(len(segments)), key=lambda i: segments[i].length_m)
    target = segments[idx]
    half = target.length_m / 2.0
    new = list(segments)
    new[idx] = StiffenerSegment(half, target.section_name)
    new.insert(idx + 1, StiffenerSegment(half, target.section_name))
    return new


def delete_segment(segments: list[StiffenerSegment],
                   index: int) -> list[StiffenerSegment]:
    """Remove segments[index]; merge its length into the right neighbour
    (or left if index is the last)."""
    if len(segments) <= 1:
        return segments
    new = list(segments)
    removed = new.pop(index)
    target_idx = index if index < len(new) else index - 1
    target = new[target_idx]
    new[target_idx] = StiffenerSegment(
        target.length_m + removed.length_m, target.section_name,
    )
    return new


def family_filter(section_names: list[str], base: str) -> list[str]:
    """Keep only names that share the base's stem.

    Stem = leading digits of `base`. Names that start with that stem (e.g.
    "63020", "63020S1", "63020S2") match; "50020" does not.
    """
    stem = ""
    for ch in base:
        if ch.isdigit():
            stem += ch
        else:
            break
    if not stem:
        return list(section_names)
    return [n for n in section_names if n.startswith(stem)]
