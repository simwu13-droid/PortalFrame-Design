"""Shared section→colour mapping for the Qt stiffener editor and canvas.

Same section name always gets the same colour. Different section names
get different colours. The editor's SegmentBar, the table chips, and
the canvas member overlay all import from here so the visual story is
identical everywhere.

Lookup order:
1. SEG_PALETTE — explicit named mapping (curated colours for common
   sections; mirrors pf-tabs.jsx).
2. Hash-based fallback over _SECTION_PALETTE so any unknown name still
   gets a stable, distinguishable colour.
"""
from __future__ import annotations

import hashlib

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
# dark theme background. Hash-based fallback for any name not in
# SEG_PALETTE. Order fixed so colours are deterministic.
_SECTION_PALETTE = (
    "#7eb6ff",  # blue
    "#98c379",  # green
    "#e5c07b",  # amber
    "#c678dd",  # purple
    "#56b6c2",  # cyan
    "#e06c75",  # red
    "#d19a66",  # orange
    "#61afef",  # sky blue
    "#d4b483",  # tan
    "#b3a1de",  # lavender
)

_EMPTY_COLOR = "#888888"


def color_for_section(name: str, base_name: str = "") -> str:
    """Return a stable hex colour for `name`.

    `base_name` is accepted for API compatibility with the previous
    suffix-based helper but is no longer used — the colour is determined
    entirely by the section name so that, e.g., ``63020S1`` and
    ``650180295S1`` get distinct colours.

    Curated names in SEG_PALETTE win first; everything else falls back to
    a deterministic MD5-hashed pick over _SECTION_PALETTE.
    """
    if not name:
        return _EMPTY_COLOR
    if name in SEG_PALETTE:
        return SEG_PALETTE[name]
    digest = hashlib.md5(name.encode("utf-8")).hexdigest()
    idx = int(digest[:8], 16) % len(_SECTION_PALETTE)
    return _SECTION_PALETTE[idx]
