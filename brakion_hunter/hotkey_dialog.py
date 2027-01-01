from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox

from . import theme
from .hotkeys import ACTIONS, ACTION_LABELS, DEFAULT_HOTKEYS, normalize_config

MODIFIER_CHOICES = [
    "Ctrl+Alt", "Ctrl+Shift", "Alt+Shift", "Ctrl+Alt+Shift",
    "Ctrl+Win", "Alt+Win", "Ctrl+Shift+Win", "Ctrl+Alt+Win",
]
KEY_CHOICES = [f"F{i}" for i in range(1, 25)] + [
    "PAUSE", "INSERT", "DELETE", "HOME", "END", "PAGEUP", "PAGEDOWN", "SPACE"
]


class HotkeySettingsDialog(tk.Toplevel):
    def __init__(self, master, current, on_save):
        super().__init__(master)
        theme.prepare_window(self)
        self.title("전역 단축키 설정")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.on_save = on_save
        self.vars = {}

        try:
            current = normalize_config(current)
        except ValueError:
            current = normalize_config(DEFAULT_HOTKEYS)

        root = ttk.Frame(self, padding=(16, 14, 16, 14))
        root.pack(fill="both", expand=True)
        ttk.Label(
            root, text="프로그램 동작 단축키", style="Title.TLabel"
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        for column, heading in enumerate(("동작", "수식 키", "기능 키")):
            ttk.Label(root, text=heading, style="Muted.TLabel").grid(
                row=1, column=column, sticky="w", padx=4
            )

        for row, action in enumerate(ACTIONS, start=2):
            setting = current[action]
            modifier_text = "+".join(
                name.title()
                for name in ("ctrl", "alt", "shift", "win")
                if name in setting["modifiers"]
            )
            if modifier_text not in MODIFIER_CHOICES:
                modifier_text = "Ctrl+Alt"

            modifier_var = tk.StringVar(value=modifier_text)
            key_var = tk.StringVar(value=setting["key"])
            self.vars[action] = (modifier_var, key_var)

            ttk.Label(root, text=ACTION_LABELS[action], width=18).grid(
                row=row, column=0, sticky="w", padx=4, pady=4
            )
            ttk.Combobox(
                root, textvariable=modifier_var, values=MODIFIER_CHOICES,
                state="readonly", width=18
            ).grid(row=row, column=1, padx=4, pady=4)
            ttk.Combobox(
                root, textvariable=key_var, values=KEY_CHOICES,
                state="readonly", width=12
            ).grid(row=row, column=2, padx=4, pady=4)

        ttk.Label(
            root, text="예: Ctrl+Alt+F6으로 시작, Ctrl+Alt+F7로 중지.", style="Muted.TLabel"
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(10, 2))
        ttk.Label(
            root, text="등록에 실패하면 다른 프로그램과 겹치지 않는 조합으로 변경하세요.",
            style="Muted.TLabel"
        ).grid(row=6, column=0, columnspan=3, sticky="w")

        buttons = ttk.Frame(root)
        buttons.grid(row=7, column=0, columnspan=3, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="기본값 복원", style="Small.TButton", command=self.restore_defaults).pack(side="left", padx=4)
        ttk.Button(buttons, text="취소", style="Small.TButton", command=self.destroy).pack(side="left", padx=4)
        ttk.Button(buttons, text="저장 및 등록", style="Accent.TButton", command=self.save).pack(side="left", padx=4)

    def restore_defaults(self):
        for action in ACTIONS:
            setting = DEFAULT_HOTKEYS[action]
            modifiers = "+".join(
                name.title()
                for name in ("ctrl", "alt", "shift", "win")
                if name in setting["modifiers"]
            )
            self.vars[action][0].set(modifiers)
            self.vars[action][1].set(setting["key"])

    def save(self):
        config = {}
        for action, (modifier_var, key_var) in self.vars.items():
            modifiers = [part.lower() for part in modifier_var.get().split("+") if part]
            config[action] = {"modifiers": modifiers, "key": key_var.get()}

        try:
            normalized = normalize_config(config)
        except ValueError as exc:
            messagebox.showerror("설정 확인", str(exc), parent=self)
            return

        if self.on_save(normalized):
            self.destroy()
