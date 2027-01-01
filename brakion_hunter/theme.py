"""Dark, compact ttk theme shared by every window."""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

from .combat import CombatState

# Palette
BG = '#0f1319'
SURFACE = '#171c24'
SURFACE_2 = '#1f2630'
SURFACE_3 = '#293241'
BORDER = '#2a3340'
FG = '#e5e9f0'
MUTED = '#8b96a8'
ACCENT = '#38bdf8'
ACCENT_HOVER = '#7dd3fc'
ACCENT_FG = '#04131f'
GOOD = '#34d399'
WARN = '#fbbf24'
BAD = '#f87171'
VIOLET = '#c4b5fd'

STATE_COLORS = {
    CombatState.WAITING: MUTED,
    CombatState.BOSS_FOUND: ACCENT,
    CombatState.TRACKING: ACCENT,
    CombatState.DAMAGE_CONFIRMED: GOOD,
    CombatState.NO_DAMAGE: WARN,
    CombatState.TARGET_LOST: BAD,
    CombatState.DEFEAT_SUSPECTED: VIOLET,
}

FONT = ('Segoe UI', 9)
FONT_SMALL = ('Segoe UI', 8)
FONT_BOLD = ('Segoe UI', 9, 'bold')
FONT_TITLE = ('Segoe UI', 13, 'bold')
FONT_STATE = ('Segoe UI', 14, 'bold')
FONT_SECTION = ('Segoe UI', 8, 'bold')


def apply_theme(root: tk.Misc) -> ttk.Style:
    style = ttk.Style(root)
    try:
        style.theme_use('clam')
    except tk.TclError:
        pass

    root.configure(bg=BG)
    root.option_add('*TCombobox.font', FONT)
    root.option_add('*TCombobox*Listbox.background', SURFACE_2)
    root.option_add('*TCombobox*Listbox.foreground', FG)
    root.option_add('*TCombobox*Listbox.selectBackground', ACCENT)
    root.option_add('*TCombobox*Listbox.selectForeground', ACCENT_FG)
    root.option_add('*TCombobox*Listbox.borderWidth', 0)
    root.option_add('*TCombobox*Listbox.font', FONT)

    style.configure(
        '.', background=BG, foreground=FG, fieldbackground=SURFACE_2,
        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
        troughcolor=SURFACE_2, focuscolor=BG, font=FONT,
        selectbackground=ACCENT, selectforeground=ACCENT_FG,
    )

    # Frames
    style.configure('TFrame', background=BG)
    style.configure('Card.TFrame', background=SURFACE, bordercolor=BORDER, relief='solid', borderwidth=1)
    style.configure('Plain.TFrame', background=SURFACE)

    # Labels
    style.configure('TLabel', background=BG, foreground=FG)
    style.configure('Muted.TLabel', background=BG, foreground=MUTED, font=FONT_SMALL)
    style.configure('Title.TLabel', background=BG, foreground=FG, font=FONT_TITLE)
    style.configure('Version.TLabel', background=BG, foreground=MUTED, font=FONT_SMALL)
    style.configure('Card.TLabel', background=SURFACE, foreground=FG)
    style.configure('CardMuted.TLabel', background=SURFACE, foreground=MUTED, font=FONT_SMALL)
    style.configure('Section.TLabel', background=SURFACE, foreground=MUTED, font=FONT_SECTION)
    style.configure('State.TLabel', background=SURFACE, foreground=MUTED, font=FONT_STATE)
    style.configure('Metric.TLabel', background=SURFACE, foreground=FG, font=FONT_BOLD)
    style.configure('Preview.TLabel', background='#0b0e13', foreground=MUTED, font=FONT_SMALL)

    # Buttons
    style.configure(
        'TButton', background=SURFACE_2, foreground=FG, bordercolor=BORDER,
        lightcolor=SURFACE_2, darkcolor=SURFACE_2, padding=(10, 4), relief='flat',
        borderwidth=1, focuscolor=SURFACE_2,
    )
    style.map(
        'TButton',
        background=[('disabled', SURFACE), ('pressed', SURFACE_3), ('active', SURFACE_3)],
        foreground=[('disabled', MUTED)],
        bordercolor=[('active', ACCENT), ('pressed', ACCENT)],
    )
    style.configure('Small.TButton', padding=(8, 2), font=FONT_SMALL)
    style.configure(
        'Accent.TButton', background=ACCENT, foreground=ACCENT_FG, bordercolor=ACCENT,
        lightcolor=ACCENT, darkcolor=ACCENT, font=FONT_BOLD, padding=(12, 4),
    )
    style.map(
        'Accent.TButton',
        background=[('disabled', SURFACE_3), ('pressed', ACCENT_HOVER), ('active', ACCENT_HOVER)],
        foreground=[('disabled', MUTED)],
        bordercolor=[('active', ACCENT_HOVER)],
    )
    style.configure(
        'Ghost.TButton', background=BG, foreground=MUTED, bordercolor=BG,
        lightcolor=BG, darkcolor=BG, padding=(8, 3), font=FONT_SMALL,
    )
    style.map(
        'Ghost.TButton',
        background=[('active', SURFACE_2), ('pressed', SURFACE_3)],
        foreground=[('active', FG)],
        bordercolor=[('active', BORDER)],
    )

    # Inputs
    style.configure(
        'TCombobox', fieldbackground=SURFACE_2, background=SURFACE_2, foreground=FG,
        arrowcolor=MUTED, bordercolor=BORDER, lightcolor=SURFACE_2, darkcolor=SURFACE_2,
        padding=(6, 3), selectbackground=SURFACE_2, selectforeground=FG, arrowsize=12,
    )
    style.map(
        'TCombobox',
        fieldbackground=[('readonly', SURFACE_2), ('disabled', SURFACE)],
        foreground=[('disabled', MUTED)],
        arrowcolor=[('active', FG), ('pressed', ACCENT)],
        bordercolor=[('focus', ACCENT), ('active', ACCENT)],
        selectbackground=[('readonly', SURFACE_2)],
        selectforeground=[('readonly', FG)],
    )
    style.configure(
        'TCheckbutton', background=BG, foreground=MUTED, font=FONT_SMALL,
        indicatorbackground=SURFACE_2, indicatorforeground=ACCENT_FG,
        indicatormargin=(0, 0, 4, 0), padding=(2, 2),
    )
    style.map(
        'TCheckbutton',
        background=[('active', BG)],
        foreground=[('active', FG), ('selected', FG)],
        indicatorbackground=[('selected', ACCENT), ('active', SURFACE_3)],
        indicatorforeground=[('selected', ACCENT_FG)],
    )

    # Progress bar used for the boss health estimate
    style.configure(
        'Hp.Horizontal.TProgressbar', background=GOOD, troughcolor=SURFACE_2,
        bordercolor=SURFACE_2, lightcolor=GOOD, darkcolor=GOOD, thickness=8,
    )
    style.configure('TSeparator', background=BORDER)
    return style


def use_dark_titlebar(window: tk.Misc) -> None:
    """Ask Windows 10/11 for a dark title bar. Harmless no-op elsewhere."""
    if not sys.platform.startswith('win'):
        return
    try:
        import ctypes

        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        value = ctypes.c_int(1)
        for attribute in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new / old id)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd), attribute, ctypes.byref(value), ctypes.sizeof(value)
            ) == 0:
                break
    except Exception:
        pass


def prepare_window(window: tk.Misc) -> None:
    """Common look for dialogs: dark background and title bar."""
    window.configure(bg=BG)
    use_dark_titlebar(window)


def state_color(state) -> str:
    return STATE_COLORS.get(state, MUTED)
