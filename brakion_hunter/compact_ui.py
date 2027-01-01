"""Compact dark Tkinter interface for Brakion Hunter."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from PIL import ImageTk

from . import theme
from .app import COOLDOWNS, REGIONS
from .icon import render_icon

VERSION = "0.3.0"

REGION_SHORT = {
    "boss_name": "보스 이름 OCR",
    "boss_timer": "보스 타이머",
    "boss_hp": "체력바 내부",
    "boss_template": "브라키온 외형",
}


def build_compact_ui(self) -> None:
    """Build the compact interface while reusing the app's existing logic."""
    theme.apply_theme(self)
    theme.use_dark_titlebar(self)
    self.geometry("780x690")
    self.minsize(700, 620)

    def card(parent, padding=(12, 9)):
        return ttk.Frame(parent, style="Card.TFrame", padding=padding)

    root = ttk.Frame(self, padding=(12, 10, 12, 8))
    root.pack(fill="both", expand=True)

    # Header
    header = ttk.Frame(root)
    header.pack(fill="x", pady=(0, 8))
    self._header_icon = ImageTk.PhotoImage(render_icon(30))
    ttk.Label(header, image=self._header_icon).pack(side="left", padx=(0, 9))
    title_box = ttk.Frame(header)
    title_box.pack(side="left")
    title_row = ttk.Frame(title_box)
    title_row.pack(anchor="w")
    ttk.Label(title_row, text="Brakion Hunter", style="Title.TLabel").pack(side="left")
    ttk.Label(title_row, text=f"v{VERSION}", style="Version.TLabel").pack(
        side="left", padx=(6, 0), pady=(4, 0)
    )
    ttk.Label(
        title_box, text="Local combat vision · Windows 10 / 11", style="Muted.TLabel"
    ).pack(anchor="w")
    ttk.Button(
        header, text="트레이로", style="Ghost.TButton", command=self.hide_to_tray
    ).pack(side="right")
    ttk.Button(
        header, text="단축키", style="Ghost.TButton", command=self.open_hotkey_settings
    ).pack(side="right", padx=4)
    ttk.Checkbutton(
        header, text="항상 위", variable=self.always_on_top_var,
        command=self.toggle_always_on_top
    ).pack(side="right", padx=8)

    # Capture target card: only the selected target type is shown.
    target_card = card(root, padding=(10, 8))
    target_card.pack(fill="x")
    row = ttk.Frame(target_card, style="Plain.TFrame")
    row.pack(fill="x")
    self.capture_mode_combo = ttk.Combobox(
        row, textvariable=self.capture_mode_var, values=("창 단위", "모니터 전체"),
        state="readonly", width=10
    )
    self.capture_mode_combo.pack(side="left")

    holder = ttk.Frame(row, style="Plain.TFrame")
    holder.pack(side="left", fill="x", expand=True, padx=8)
    self.window_frame = ttk.Frame(holder, style="Plain.TFrame")
    self.window_var = tk.StringVar()
    self.window_combo = ttk.Combobox(
        self.window_frame, textvariable=self.window_var, state="readonly", width=10
    )
    self.window_combo.pack(fill="x", expand=True)
    self.window_combo.bind("<<ComboboxSelected>>", self._select_window)
    self.display_frame = ttk.Frame(holder, style="Plain.TFrame")
    self.display_var = tk.StringVar()
    self.combo = ttk.Combobox(
        self.display_frame, textvariable=self.display_var, state="readonly", width=10
    )
    self.combo.pack(fill="x", expand=True)
    self.combo.bind("<<ComboboxSelected>>", self._select_display)

    def update_target_row():
        if self.capture_mode_var.get() == "창 단위":
            self.display_frame.pack_forget()
            self.window_frame.pack(fill="x", expand=True)
        else:
            self.window_frame.pack_forget()
            self.display_frame.pack(fill="x", expand=True)

    self.capture_mode_combo.bind(
        "<<ComboboxSelected>>",
        lambda event: (self._capture_mode_changed(event), update_target_row()),
    )
    ttk.Button(
        row, text="새로고침", style="Small.TButton",
        command=lambda: self.refresh_windows() if self.capture_mode_var.get() == "창 단위" else self.refresh_displays(),
    ).pack(side="left")
    ttk.Button(
        row, text="캡처", style="Small.TButton", command=self.capture_once
    ).pack(side="left", padx=(6, 0))
    ttk.Button(
        row, text="미리보기", style="Small.TButton", command=self.toggle_live
    ).pack(side="left", padx=(6, 0))
    update_target_row()

    # Fixed preview area; it does not resize the main window.
    self.preview_frame = tk.Frame(
        root, bg="#0b0e13", height=190, highlightthickness=1,
        highlightbackground=theme.BORDER, highlightcolor=theme.BORDER
    )
    self.preview_frame.pack(fill="both", expand=True, pady=8)
    self.preview_frame.pack_propagate(False)
    self.preview = ttk.Label(
        self.preview_frame, style="Preview.TLabel", anchor="center",
        text="선택한 창 또는 모니터의 미리보기가 여기에 표시됩니다."
    )
    self.preview.pack(fill="both", expand=True)

    # Combat analysis card
    combat = card(root, padding=(12, 10))
    combat.pack(fill="x")
    top = ttk.Frame(combat, style="Plain.TFrame")
    top.pack(fill="x")
    self.state_label = ttk.Label(
        top, textvariable=self.combat_state_text, style="State.TLabel"
    )
    self.state_label.pack(side="left")
    self.monitor_button = ttk.Button(
        top, text="전투 감시 시작", style="Accent.TButton", command=self.toggle_combat_monitor
    )
    self.monitor_button.pack(side="right")
    ttk.Button(
        top, text="초기화", style="Small.TButton", command=self.reset_combat
    ).pack(side="right", padx=6)
    ttk.Button(
        top, text="현재 화면 분석", style="Small.TButton", command=self.analyze_current_frame
    ).pack(side="right")

    hp_row = ttk.Frame(combat, style="Plain.TFrame")
    hp_row.pack(fill="x", pady=(9, 3))
    self.hp_bar = ttk.Progressbar(
        hp_row, style="Hp.Horizontal.TProgressbar", maximum=100,
        value=0, mode="determinate"
    )
    self.hp_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))
    ttk.Label(hp_row, textvariable=self.health_text, style="Metric.TLabel").pack(side="right")

    self.combat_detail_label = ttk.Label(
        combat, textvariable=self.combat_detail_text, style="CardMuted.TLabel",
        wraplength=700, justify="left"
    )
    self.combat_detail_label.pack(anchor="w", fill="x")
    metrics = ttk.Frame(combat, style="Plain.TFrame")
    metrics.pack(fill="x", pady=(4, 0))
    ttk.Label(metrics, textvariable=self.target_text, style="CardMuted.TLabel").pack(
        side="left", padx=(0, 16)
    )
    ttk.Label(metrics, textvariable=self.timer_text, style="CardMuted.TLabel").pack(side="left")
    combat.bind(
        "<Configure>",
        lambda event: self.combat_detail_label.configure(wraplength=max(240, event.width - 32)),
    )

    # Recognition regions and skill cooldowns
    tools = card(root, padding=(12, 8))
    tools.pack(fill="x", pady=(8, 0))
    tools.columnconfigure(1, weight=1)
    ttk.Label(tools, text="인식 영역", style="Section.TLabel").grid(
        row=0, column=0, sticky="w", padx=(0, 14), pady=3
    )
    regions = ttk.Frame(tools, style="Plain.TFrame")
    regions.grid(row=0, column=1, sticky="w")
    for key in REGIONS.values():
        ttk.Button(
            regions, text=REGION_SHORT[key], style="Small.TButton",
            command=lambda region_key=key: self.pick_region(region_key),
        ).pack(side="left", padx=(0, 6))

    ttk.Label(tools, text="쿨타임 기록", style="Section.TLabel").grid(
        row=1, column=0, sticky="w", padx=(0, 14), pady=3
    )
    skills = ttk.Frame(tools, style="Plain.TFrame")
    skills.grid(row=1, column=1, sticky="w")
    for name in COOLDOWNS:
        ttk.Button(
            skills, text=name, style="Small.TButton",
            command=lambda skill=name: self.record_cooldown(skill),
        ).pack(side="left")
        var = tk.StringVar(value="준비")
        self.cooldown_vars[name] = var
        ttk.Label(
            skills, textvariable=var, width=6, style="Metric.TLabel", anchor="center"
        ).pack(side="left", padx=(4, 12))

    # Footer and status messages
    footer = ttk.Frame(root)
    footer.pack(fill="x", pady=(8, 0))
    self.status_label = ttk.Label(footer, textvariable=self.status, justify="left")
    self.status_label.pack(anchor="w", fill="x")
    ttk.Label(
        footer, textvariable=self.hotkey_status, style="Muted.TLabel"
    ).pack(anchor="w")
    self.notice_label = ttk.Label(
        footer,
        text="화면 분석은 시각적 추정이며, 게임 내부 데이터 접근이나 게임 입력 전송은 하지 않습니다.",
        style="Muted.TLabel", justify="left"
    )
    self.notice_label.pack(anchor="w", fill="x")



def install_compact_ui(app_class) -> None:
    """Install the compact builder and connect the display-only health/status meters."""
    import re
    from .combat import CombatState

    app_class._build = build_compact_ui
    original_analyze = app_class._analyze_frame
    original_reset = app_class.reset_combat

    def analyze_with_compact_meters(self, show_dialog=False):
        original_analyze(self, show_dialog=show_dialog)
        match = re.search(r"([0-9]+(?:\.[0-9]+)?)%", self.health_text.get())
        self.hp_bar.configure(value=float(match.group(1)) if match else 0)
        state_name = self.combat_state_text.get().split(":", 1)[-1].strip()
        state = next((item for item in CombatState if item.value == state_name), None)
        if state is not None:
            self.state_label.configure(foreground=theme.state_color(state))

    def reset_with_compact_meters(self):
        original_reset(self)
        self.hp_bar.configure(value=0)
        self.state_label.configure(foreground=theme.state_color(CombatState.WAITING))

    app_class._analyze_frame = analyze_with_compact_meters
    app_class.reset_combat = reset_with_compact_meters
