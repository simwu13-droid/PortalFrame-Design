"""Shared widget helpers for the dialogs package."""
import tkinter as tk

from portal_frame.gui.theme import COLORS, FONT_MONO


def styled_entry(parent, var, width, row, col, padx=1, pady=1):
    """Create a consistently-styled Entry widget and grid it."""
    e = tk.Entry(parent, textvariable=var, font=FONT_MONO, width=width,
                 bg=COLORS["bg_input"], fg=COLORS["fg_bright"],
                 insertbackground=COLORS["fg_bright"], relief="flat",
                 highlightthickness=1, highlightcolor=COLORS["accent"],
                 highlightbackground=COLORS["border"])
    e.grid(row=row, column=col, padx=padx, pady=pady)
    return e


def attach_tooltip(widget, text):
    """Show *text* in a small popup while the cursor is over *widget*."""
    state = {"tip": None}

    def _show(_event=None):
        if state["tip"] is not None:
            return
        x = widget.winfo_rootx() + 20
        y = widget.winfo_rooty() + widget.winfo_height() + 4
        tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{x}+{y}")
        tk.Label(tip, text=text, font=FONT_MONO, justify="left",
                 bg="#1c1c1c", fg="#dcdcdc",
                 relief="solid", borderwidth=1,
                 padx=6, pady=4).pack()
        state["tip"] = tip

    def _hide(_event=None):
        if state["tip"] is not None:
            state["tip"].destroy()
            state["tip"] = None

    widget.bind("<Enter>", _show, add="+")
    widget.bind("<Leave>", _hide, add="+")
