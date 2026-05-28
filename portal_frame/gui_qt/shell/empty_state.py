"""Empty-state overlay — shown over the canvas before any analysis ran.

Per pf-app.jsx: rgba bg + hairline border + eyebrow + instruction text.
The overlay sits at canvas centre. It is a child of the canvas widget
and installs an event filter on the canvas so it automatically follows
resize events (splitter drags, window resize). Parent must call
``setVisible(False)`` to hide once analysis completes.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets.fs.eyebrow import FsEyebrow
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class EmptyState(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        # Overlay itself is transparent to clicks (so the canvas still
        # gets mouse events); only the inner panel intercepts.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.setContentsMargins(0, 0, 0, 0)

        panel = QFrame(self)
        panel.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        panel.setStyleSheet(
            f"background: rgba(26,26,26,0.92);"
            f"border: 1px solid {T['rule']};"
            f"border-radius: 2px;"
        )
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(18, 12, 18, 12)
        pl.setSpacing(6)
        pl.addWidget(FsEyebrow("Not yet analysed"))
        msg = QLabel(
            "Configure geometry, sections and loads, then run Analyse to "
            "populate the results rail."
        )
        msg.setWordWrap(True)
        msg.setStyleSheet(
            f"color: {T['steel04']}; background: transparent;"
            f"font-family: '{FONTS['text']}'; font-size: 13px;"
        )
        msg.setMaximumWidth(360)
        pl.addWidget(msg)
        outer.addWidget(panel)

        # Track parent resize so the overlay always fills the canvas.
        parent.installEventFilter(self)
        self.setGeometry(parent.rect())

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() == QEvent.Type.Resize and obj is self.parent():
            self.setGeometry(obj.rect())
        return False
