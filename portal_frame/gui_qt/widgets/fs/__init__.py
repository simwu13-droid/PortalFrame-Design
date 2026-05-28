"""Formsteel design-system primitives.

Compose all feature UI from these. Do not style fields/buttons/etc.
inline in feature widgets — extend a primitive if a variant is missing.
"""
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS, RADIUS_INPUT, SPACING

from portal_frame.gui_qt.widgets.fs.eyebrow import FsEyebrow      # 2.2
from portal_frame.gui_qt.widgets.fs.section import FsSection      # 2.3
from portal_frame.gui_qt.widgets.fs.field import FsField          # 2.4
from portal_frame.gui_qt.widgets.fs.select import FsSelect        # 2.5
from portal_frame.gui_qt.widgets.fs.segmented import FsSegmented  # 2.6
from portal_frame.gui_qt.widgets.fs.check import FsCheck          # 2.7
from portal_frame.gui_qt.widgets.fs.radio import FsRadio          # 2.8
from portal_frame.gui_qt.widgets.fs.pill import FsPill            # 2.9
from portal_frame.gui_qt.widgets.fs.num import FsNum              # 2.10
from portal_frame.gui_qt.widgets.fs.button import FsBtnPrimary, FsBtnGhost  # 2.11

__all__ = [
    "T", "FONTS", "RADIUS_INPUT", "SPACING",
    "FsEyebrow", "FsSection", "FsField", "FsSelect", "FsSegmented",
    "FsCheck", "FsRadio", "FsPill", "FsNum",
    "FsBtnPrimary", "FsBtnGhost",
]
