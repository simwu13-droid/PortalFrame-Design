"""Shared section→colour mapping for the Qt stiffener editor and canvas.

Colour is driven entirely by **section name**: two members referencing the
same section always share a colour; different sections get different colours.
The editor's SegmentBar, the table chips, and the canvas member overlay all
import from here so the visual story is identical everywhere — and applies
uniformly to portal-frame members, canopy members, varying-section
sub-members, and any future element types (purlins, bracing, …).

Two layers:

1. **Model-scoped active map** (the "intelligent" layer). Before each canvas
   render, ``set_active_sections(names)`` builds a *collision-free* assignment
   over the distinct sections present in the current model: curated colours
   win for known sections; the remaining sections each get a distinct fallback
   colour (no two different sections share until the palette is exhausted).
   ``color_for_section`` consults this map first, so every consumer agrees.

2. **Stateless fallback** for names not in the active map (e.g. unit tests, or
   a section painted a frame before the next render rebuilds the map): curated
   ``SEG_PALETTE`` first, else a deterministic MD5-hash pick. This keeps the
   old behaviour intact whenever no model context has been published.
"""
from __future__ import annotations

import hashlib
from typing import Iterable

# Curated, designer-picked colours for sections we care about.
# Mirrors pf-tabs.jsx lines 21–29. Both span-table names and the short
# library names map to the same colour for the same physical section.
SEG_PALETTE: dict[str, str] = {
    "50015N":  "#818181",
    "63015N":  "#CDCDCD",
    "63020N":  "#3A8ECF",   # steel-blue
    "63020S1": "#E07A3C",   # warm copper
    "75020N":  "#9B7BD1",   # muted violet
    "75020S1": "#E0A93C",   # amber-copper
    # Span-table names (optimiser uses these)
    "G550 63020N":              "#3A8ECF",
    "G550 63020NS1":            "#E07A3C",
    "G550 63020NS2":            "#C0392B",
    "G550 50020":               "#818181",
    "G550 270115":              "#27AE60",
    "Superspan 650x180x2.95 2S": "#8E44AD",
}

# Distinguishable palette — 10 colours chosen to read well against the
# dark theme background. Used for any section not in SEG_PALETTE. Order
# is by hue diversity: maximally distinct hues first so the first few
# fallback assignments are always visually different from each other and
# from the common curated blues (#3A8ECF, #61afef). Blues are last.
_SECTION_PALETTE = (
    "#98c379",  # green
    "#e5c07b",  # amber
    "#e06c75",  # red/rose
    "#c678dd",  # purple
    "#56b6c2",  # teal/cyan
    "#d19a66",  # warm orange
    "#d4b483",  # tan/gold
    "#b3a1de",  # lavender
    "#7eb6ff",  # light blue   ← moved to end; too similar to curated #3A8ECF
    "#61afef",  # sky blue     ← moved to end
)

_EMPTY_COLOR = "#888888"

# Model-scoped assignment, published by set_active_sections() before each
# render. Empty until a model is drawn — callers then fall back to the
# stateless curated/hash path.
_active_map: dict[str, str] = {}


def build_section_color_map(names: Iterable[str]) -> dict[str, str]:
    """Assign a distinct, collision-free colour to each section name.

    - Known sections keep their curated ``SEG_PALETTE`` colour.
    - Remaining sections are assigned fallback-palette colours in sorted-name
      order, skipping any colour already taken, so no two *different* sections
      share a colour until the palette is exhausted (then it cycles
      deterministically — unavoidable once there are more sections than
      colours).

    Deterministic: the same set of names always yields the same map, so the
    canvas and editor agree and colours are stable within a model.
    """
    distinct = sorted({n for n in names if n})
    result: dict[str, str] = {}
    used: set[str] = set()

    # 1. Curated colours win first; record them so fallbacks never collide.
    for n in distinct:
        if n in SEG_PALETTE:
            result[n] = SEG_PALETTE[n]
            used.add(SEG_PALETTE[n])

    # 2. Distinct fallback colours for everything else.
    free = [c for c in _SECTION_PALETTE if c not in used]
    cycle_cursor = 0
    for n in distinct:
        if n in result:
            continue
        if free:
            result[n] = free.pop(0)
        else:
            # More distinct sections than palette colours — cycle the full
            # palette so the assignment stays deterministic.
            result[n] = _SECTION_PALETTE[cycle_cursor % len(_SECTION_PALETTE)]
            cycle_cursor += 1
    return result


def set_active_sections(names: Iterable[str]) -> None:
    """Publish the current model's sections, rebuilding the active colour map.

    Call once per render (see frame_render.render_frame) with every section
    name present in the topology. All subsequent ``color_for_section`` calls
    resolve against this collision-free map until the next call.
    """
    global _active_map
    _active_map = build_section_color_map(names)


def active_section_colors() -> dict[str, str]:
    """Return a copy of the current model-scoped colour map (for inspection)."""
    return dict(_active_map)


def color_for_section(name: str, base_name: str = "") -> str:
    """Return a stable hex colour for `name`.

    Resolution order:
    1. The model-scoped active map (collision-free across the current model).
    2. Curated ``SEG_PALETTE``.
    3. Deterministic MD5-hash pick over ``_SECTION_PALETTE``.

    `base_name` is accepted for backward-compatibility with the old
    suffix-based helper and is no longer used.
    """
    if not name:
        return _EMPTY_COLOR
    if name in _active_map:
        return _active_map[name]
    if name in SEG_PALETTE:
        return SEG_PALETTE[name]
    digest = hashlib.md5(name.encode("utf-8")).hexdigest()
    idx = int(digest[:8], 16) % len(_SECTION_PALETTE)
    return _SECTION_PALETTE[idx]
