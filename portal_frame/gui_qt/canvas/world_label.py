"""World-anchored QLabel overlays for the pyvistaqt canvas.

Core M1 spike. Proves Qt widgets can be glued to 3D world coordinates
on top of a VTK-rendered canvas. Reused by M2+ tabs for dimensions,
utilisation badges, deflection ratios, reaction values, etc.

Mechanism
---------
1. Each label stores a 3D anchor (x, y, z).
2. A VTK ``EndEvent`` observer on the renderer fires after every render
   (pan, zoom, programmatic camera changes, resize) and reprojects the
   anchor to display coords, then moves the QLabel.
3. VTK display Y is bottom-up; Qt Y is top-down — flip via render height.
4. The label is a child of the same QWidget that holds the QtInteractor;
   ``mapTo`` translates from the plotter's local coords to the parent's.
5. Drag support added in Task 5.
"""
from __future__ import annotations

import vtk
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QLabel, QWidget
from pyvistaqt import QtInteractor


class WorldAnchoredLabel(QLabel):
    """A QLabel glued to a 3D world coordinate via VTK projection."""

    # Emitted when the label is clicked and clickable=True.
    clicked = Signal()

    def __init__(
        self,
        text: str,
        anchor_xyz: tuple[float, float, float],
        plotter: QtInteractor,
        parent: QWidget,
        draggable: bool = True,
        clickable: bool = False,
    ) -> None:
        super().__init__(text, parent)
        self.anchor_xyz = anchor_xyz
        self._plotter = plotter
        self._renderer = plotter.renderer
        self._screen_offset = QPoint(0, 0)
        self._draggable = draggable
        self._clickable = clickable
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._drag_start_local: QPoint | None = None
        self._drag_start_offset: QPoint | None = None
        self._dragging = False
        self._user_visible = True
        self._last_pos: QPoint | None = None

        # Default style — caller may override with setStyleSheet.
        self.setStyleSheet(
            "QLabel { background: rgba(40, 40, 48, 220); "
            "color: #ffffff; padding: 3px 6px; "
            "border: 1px solid #007acc; }"
        )
        self.adjustSize()

        # EndEvent fires after every VTK render.
        self._observer_tag = self._renderer.AddObserver(
            vtk.vtkCommand.EndEvent, self._on_render
        )
        self._observer_attached = True
        self.reposition()

    # --- Public API ------------------------------------------------------

    def set_anchor(self, x: float, y: float, z: float = 0.0) -> None:
        self.anchor_xyz = (x, y, z)
        self.reposition()

    def reposition(self) -> None:
        """Project anchor world point to screen and move the label."""
        # Skip while the canvas has no real size yet. Projecting against a
        # transient startup size throws the label to a bogus spot; the next
        # render snaps it back, which the user sees as flicker.
        w = self._plotter.width()
        h = self._plotter.height()
        if w <= 1 or h <= 1:
            return

        x, y, z = self.anchor_xyz
        self._renderer.SetWorldPoint(x, y, z, 1.0)
        self._renderer.WorldToDisplay()
        dx, dy, _ = self._renderer.GetDisplayPoint()

        # VTK Y is bottom-up; Qt Y is top-down.
        screen_x = int(round(dx)) - self.width() // 2 + self._screen_offset.x()
        screen_y = int(round(h - dy)) - self.height() // 2 + self._screen_offset.y()

        # Translate from plotter-local to parent coords.
        if self.parent() is self._plotter:
            target = QPoint(screen_x, screen_y)
        else:
            origin = self._plotter.mapTo(self.parent(), QPoint(0, 0))
            target = QPoint(origin.x() + screen_x, origin.y() + screen_y)

        # Only touch the widget when something actually changed. Repeated
        # move()/raise_() during the startup render burst is what flickers.
        if target != self._last_pos:
            self.move(target)
            self._last_pos = target
        if self._user_visible and not self.isVisible():
            self.show()
            self.raise_()

    def setVisible(self, visible: bool) -> None:  # noqa: N802 — Qt API
        self._user_visible = bool(visible)
        super().setVisible(self._user_visible)

    def cleanup(self) -> None:
        """Detach VTK observer. Idempotent."""
        if getattr(self, "_observer_attached", False):
            try:
                self._renderer.RemoveObserver(self._observer_tag)
            except Exception:
                pass
            self._observer_attached = False

    # --- VTK callback ----------------------------------------------------

    def _on_render(self, caller, event) -> None:
        if not self._dragging:
            self.reposition()

    # --- Drag support ----------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._clickable and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        if self._draggable and event.button() == Qt.MouseButton.LeftButton:
            # Map to parent coords so deltas stay correct as the label moves.
            self._drag_start_local = self.mapToParent(event.position().toPoint())
            self._drag_start_offset = QPoint(self._screen_offset)
            self._dragging = True
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._drag_start_local is not None
            and self._drag_start_offset is not None
        ):
            # Parent-relative position so delta is independent of label moves.
            global_pos = self.mapToParent(event.position().toPoint())
            delta = global_pos - self._drag_start_local
            self._screen_offset = self._drag_start_offset + delta
            self.reposition()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._draggable and event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_local = None
            self._drag_start_offset = None
            self._dragging = False
            event.accept()
        else:
            super().mouseReleaseEvent(event)
