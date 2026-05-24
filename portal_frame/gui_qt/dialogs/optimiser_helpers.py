"""Pure helpers for the optimiser dialog. No Qt imports.

Ported verbatim from gui/dialogs/optimiser_dialog.py so the dialog stays
purely UI and these stay unit-testable without QApplication.
"""
from __future__ import annotations

import re

from portal_frame.models.stiffeners import StiffenerLayout


def _format_layout(layout: StiffenerLayout | None, label: str) -> str:
    """One-line summary of a StiffenerLayout for the dialog preview."""
    if layout is None:
        return f"{label}: (no stiffener)"
    if len(layout.segments) == 1:
        seg = layout.segments[0]
        return f"{label}: {seg.section_name} (uniform {seg.length_m:.2f} m)"
    parts = []
    x = 0.0
    for seg in layout.segments:
        parts.append(f"{seg.section_name} [{x:.2f}-{x + seg.length_m:.2f} m]")
        x += seg.length_m
    return f"{label}: " + " + ".join(parts)


def _related_to_base(base_name: str, all_names: list[str]) -> set[str]:
    """Sections sharing the leading numeric stem with `base_name`.

    e.g. base "63020N" → matches "63020N", "63020S1", "63020S2".
    Requires the stem to be followed by a non-digit (or end of name) so
    "50020" does not match "500200".
    """
    if not base_name:
        return set()
    m = re.match(r"\d+", base_name)
    if not m:
        return {base_name} if base_name in all_names else set()
    stem = m.group(0)
    out: set[str] = set()
    for n in all_names:
        if n.startswith(stem) and (
                len(n) == len(stem) or not n[len(stem)].isdigit()):
            out.add(n)
    return out
