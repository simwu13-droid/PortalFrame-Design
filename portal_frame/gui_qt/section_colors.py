"""Shared section→colour mapping for the Qt stiffener editor and canvas.

Same section name always gets the same colour. Different section names
get different colours. Hash-based mapping over a fixed palette so the
editor bar, the canvas member overlay, and the SegmentBar all tell
exactly the same visual story.
"""
from __future__ import annotations

import hashlib

# Distinguishable palette — 10 colours chosen to read well against the
# dark theme background. Order is fixed so colours are deterministic.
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
    """
    if not name:
        return _EMPTY_COLOR
    digest = hashlib.md5(name.encode("utf-8")).hexdigest()
    idx = int(digest[:8], 16) % len(_SECTION_PALETTE)
    return _SECTION_PALETTE[idx]
