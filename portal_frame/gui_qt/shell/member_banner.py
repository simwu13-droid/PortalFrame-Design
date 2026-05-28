"""MemberBanner — floating overlay shown on badge hover.

Pinned to canvas top-left. Status-coloured border. Has × close.

z-order: child of the canvas widget. Hooks the VTK render_window
EndEvent observer (raise_() + repaint()) so it stays above the VTK
OpenGL surface after every pan / rotate — same pattern used by the HUD.
"""
from __future__ import annotations

import vtk
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class MemberBanner(QWidget):
    """Floating overlay shown when hovering a member badge on the canvas."""

    closed = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setVisible(False)
        # Bug D: force opaque painting so children inherit a solid background
        # under the VTK OpenGL surface (Windows paint corruption fix).
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, False)
        self.setAutoFillBackground(True)
        _pal = self.palette()
        _pal.setColor(QPalette.ColorRole.Window, QColor(T["card"]))
        self.setPalette(_pal)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

        # --- VTK z-order fix: re-raise after every VTK render so the
        # OpenGL surface never covers this Qt overlay widget.
        # We obtain the render_window from the parent (FrameCanvas). If
        # the parent is not a canvas (test/preview), skip gracefully.
        self._vtk_observer_tag = None
        self._vtk_renderer = None
        canvas = parent
        plotter = getattr(canvas, "plotter", None)
        if plotter is not None:
            try:
                rw = plotter.render_window
                self._vtk_renderer = rw
                self._vtk_observer_tag = rw.AddObserver(
                    vtk.vtkCommand.EndEvent, self._on_vtk_render
                )
            except Exception:
                pass

        # --- Layout -------------------------------------------------------
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 8)
        outer.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(8)
        self._pill = FsPill("M—")
        head.addWidget(self._pill)

        self._label = QLabel("")
        self._label.setFont(_font(
            14, weight=QFont.Weight.Medium, family=FONTS["text"],
        ))
        self._label.setStyleSheet(
            f"color: {T['white']}; background: transparent;"
        )
        head.addWidget(self._label)
        head.addStretch(1)

        close = QPushButton("×")
        close.setStyleSheet(
            f"QPushButton {{"
            f"  background: transparent; color: {T['steel03']};"
            f"  border: none; font-size: 16px; padding: 0 6px;"
            f"}}"
        )
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self._on_close)
        head.addWidget(close)
        outer.addLayout(head)

        self._meta = QLabel("")
        self._meta.setFont(_font(
            11, weight=QFont.Weight.Normal, family=FONTS["detail"],
            letter_spacing_em=0.04,
        ))
        self._meta.setStyleSheet(
            f"color: {T['steel04']};"
        )
        outer.addWidget(self._meta)

        self._status = QLabel("")
        self._status.setFont(_font(
            11, weight=QFont.Weight.Normal, family=FONTS["detail"],
            letter_spacing_em=0.04,
        ))
        self._status.setStyleSheet("")
        outer.addWidget(self._status)

    # --- Public API -------------------------------------------------------

    def show_for(
        self,
        role_id: str,
        role_label: str,
        summary,
        x: int,
        y: int,
    ) -> None:
        """Populate and show the banner at canvas-local position (x, y)."""
        wc = summary.worst_check
        if summary.status == "FAIL":
            col = T["fail"]
        elif summary.status == "WARN":
            col = T["warn"]
        else:
            col = T["energy"]

        # Use a solid background colour — rgba on a Qt widget overlaid on a
        # VTK OpenGL surface requires WA_TranslucentBackground which causes
        # paint corruption on Windows.  The card token (#262626) is opaque
        # and visually equivalent to the old near-black translucent colour.
        self.setStyleSheet(
            f"MemberBanner {{"
            f"  background: {T['card']};"
            f"  border: 1px solid {col};"
            f"  border-radius: 2px;"
            f"}}"
        )
        self._pill.setText(role_id)
        self._pill.set_color(col)
        self._label.setText(role_label)

        if wc:
            self._meta.setText(
                f"Σ {summary.worst_util:.2f}  ·  {wc.controlling_combo_n}"
            )
            self._status.setText(f"{summary.status}  ·  AS/NZS 4600 Cl 3.5.1")
            self._status.setStyleSheet(f"color: {col};")
        else:
            self._meta.setText("No data")
            self._status.setText("")
            self._status.setStyleSheet("")

        self.move(x, y)
        self.adjustSize()
        self.setVisible(True)
        self.raise_()
        self._hide_timer.stop()

    def hide_soon(self) -> None:
        """Start the 200 ms countdown to hide."""
        self._hide_timer.start(200)

    def cancel_hide(self) -> None:
        """Cancel any pending hide (called when the cursor enters the banner)."""
        self._hide_timer.stop()

    # --- Events -----------------------------------------------------------

    def enterEvent(self, event) -> None:  # noqa: N802 — Qt API
        self.cancel_hide()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 — Qt API
        self.hide_soon()
        super().leaveEvent(event)

    # --- Internal ---------------------------------------------------------

    def _on_close(self) -> None:
        self._hide_timer.stop()
        self.hide()
        self.closed.emit()

    def _on_vtk_render(self, caller, event) -> None:
        """Called after every VTK render — keeps this Qt overlay on top."""
        if self.isVisible():
            self.raise_()
            self.repaint()

    def cleanup(self) -> None:
        """Remove VTK observer. Idempotent."""
        if self._vtk_observer_tag is not None and self._vtk_renderer is not None:
            try:
                self._vtk_renderer.RemoveObserver(self._vtk_observer_tag)
            except Exception:
                pass
            self._vtk_observer_tag = None
            self._vtk_renderer = None
