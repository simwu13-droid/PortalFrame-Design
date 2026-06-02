"""MemberBadges — manages M1..Mn badge widgets keyed off the
LogicalMemberSummary list.

Each badge is a MemberBadgeLabel (subclass of WorldAnchoredLabel) anchored
to its member's world-space midpoint. Hover emits hovered/unhovered; click
emits badge_clicked. Highlight is driven by a QGraphicsDropShadowEffect halo
(Qt-supported) — not by mutating the stylesheet string.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QGraphicsDropShadowEffect

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


# Map design-check status → hex colour token.
_STATUS_COLOR: dict[str, str] = {
    "PASS":    T["energy"],
    "WARN":    T["warn"],
    "FAIL":    T["fail"],
    "NO_DATA": T["steel03"],
}

# White used for pre-analysis placeholder badges.
_PRE_ANALYSIS_COLOR = T["white"]


class MemberBadgeLabel(WorldAnchoredLabel):
    """WorldAnchoredLabel that emits hover events with its global position."""

    # Emitted on mouse-enter with (role_id, global_x, global_y).
    hovered = Signal(str, int, int)
    # Emitted on mouse-leave.
    unhovered = Signal()

    def __init__(self, *, role_id: str, **kw) -> None:
        super().__init__(**kw, clickable=True)
        self._role_id = role_id

    def enterEvent(self, e) -> None:  # noqa: N802 — Qt API
        gp = self.mapToGlobal(self.rect().topLeft())
        self.hovered.emit(self._role_id, gp.x(), gp.y())
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:  # noqa: N802 — Qt API
        self.unhovered.emit()
        super().leaveEvent(e)


class MemberBadges(QObject):
    """Manages the set of per-member badge labels rendered on the canvas.

    Signals
    -------
    badge_clicked(role_id)
        Emitted when the user clicks a badge.
    badge_hovered(role_id, global_x, global_y)
        Emitted on mouse-enter of a badge (global screen coords of top-left).
    badge_unhovered()
        Emitted on mouse-leave of a badge.
    """

    badge_clicked = Signal(str)
    badge_hovered = Signal(str, int, int)
    badge_unhovered = Signal()

    def __init__(self, canvas) -> None:
        super().__init__(canvas)
        self.canvas = canvas
        self._labels: dict[str, MemberBadgeLabel] = {}

    # --- Public API -------------------------------------------------------

    def set_summaries(
        self,
        summaries: list,
        midpoints: dict[str, tuple[float, float]],
    ) -> None:
        """Rebuild all badges from post-analysis LogicalMemberSummary list.

        NO_DATA entries are skipped (section has no span-table data).
        Use set_placeholder_badges() for pre-analysis white badges.

        Parameters
        ----------
        summaries:
            List of LogicalMemberSummary (from compute_member_aggregations).
        midpoints:
            Mapping role_id → (world_x, world_y) for each member midpoint.
        """
        self.clear()
        for s in summaries:
            if s.status == "NO_DATA" or s.role_id not in midpoints:
                continue
            x, y = midpoints[s.role_id]
            col = _STATUS_COLOR.get(s.status, T["steel03"])
            lbl = self._create_badge(s.role_id, s.role_id, x, y, col)
            self._labels[s.role_id] = lbl

    def set_placeholder_badges(
        self,
        midpoints: dict[str, tuple[float, float]],
    ) -> None:
        """Show white M-number badges before analysis (no status colour).

        Called on every topology render so labels are always present even
        before a FEM solve.

        Parameters
        ----------
        midpoints:
            Mapping role_id (e.g. "M1") → (world_x, world_y).
        """
        self.clear()
        for role_id, (x, y) in midpoints.items():
            lbl = self._create_badge(role_id, role_id, x, y, _PRE_ANALYSIS_COLOR)
            self._labels[role_id] = lbl

    def set_visible_all(self, visible: bool) -> None:
        """Show or hide every badge (driven by the Mem layer toggle)."""
        for lbl in self._labels.values():
            lbl.setVisible(visible)

    def clear(self) -> None:
        """Destroy all badge widgets."""
        for lbl in self._labels.values():
            lbl.cleanup()
            lbl.deleteLater()
        self._labels.clear()

    def set_highlight(self, role_id: str) -> None:
        """Apply / clear a drop-shadow halo on the matching badge.

        Uses QGraphicsDropShadowEffect — the Qt-supported way to render
        a halo around a widget. Each badge has its own effect instance
        (effects cannot be shared). Passing ``None`` removes the effect.
        """
        for rid, lbl in self._labels.items():
            if rid == role_id:
                effect = QGraphicsDropShadowEffect()
                effect.setBlurRadius(16)
                effect.setOffset(0, 0)
                halo = QColor(T["energy"])
                halo.setAlpha(160)
                effect.setColor(halo)
                lbl.setGraphicsEffect(effect)
            else:
                lbl.setGraphicsEffect(None)

    # --- Private helpers --------------------------------------------------

    def _create_badge(
        self, role_id: str, text: str, x: float, y: float, col: str
    ) -> MemberBadgeLabel:
        """Build, style, and wire a single MemberBadgeLabel."""
        lbl = MemberBadgeLabel(
            role_id=role_id,
            text=text,
            anchor_xyz=(x, y, 0.0),
            plotter=self.canvas.plotter,
            parent=self.canvas.plotter,
            draggable=False,
        )
        # QLabel base-class selector — styles this badge widget directly.
        lbl.setStyleSheet(
            f"QLabel {{"
            f"  background: {T['input']};"
            f"  color: {col};"
            f"  border: 1px solid {col};"
            f"  border-radius: 2px;"
            f"  padding: 2px 6px;"
            f"}}"
        )
        from portal_frame.gui_qt.theme import font as _font
        lbl.setFont(_font(
            10, weight=QFont.Weight.Bold, family=FONTS["detail"],
            letter_spacing_em=0.04,
        ))
        lbl.clicked.connect(
            lambda *_a, r=role_id: self.badge_clicked.emit(r)
        )
        lbl.hovered.connect(self.badge_hovered.emit)
        lbl.unhovered.connect(self.badge_unhovered.emit)
        return lbl
