from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
from PIL import ImageTk

from . import theme
from .core import NormalizedRegion, ProfileStore


class RegionPicker(tk.Toplevel):
    def __init__(self, master, image, key: str, profile_key: str, store: ProfileStore):
        super().__init__(master)
        theme.prepare_window(self)
        self.title(f'인식 영역 지정: {key}')
        self.transient(master)
        self.grab_set()
        self.key = key
        self.profile_key = profile_key
        self.store = store
        self.source_image = image.copy()
        self.original_size = image.size
        self.scale = min(960 / image.width, 560 / image.height, 1.0)
        display_image = image.resize((int(image.width * self.scale), int(image.height * self.scale)))
        self.photo = ImageTk.PhotoImage(display_image)
        ttk.Label(
            self,
            text='마우스로 영역을 드래그한 뒤 저장하세요. 체력바는 테두리와 글자를 제외한 내부 색상 영역을 선택하세요.',
            style='Muted.TLabel', wraplength=max(320, display_image.width), justify='left'
        ).pack(anchor='w', padx=10, pady=(10, 6))
        self.canvas = tk.Canvas(
            self, width=display_image.width, height=display_image.height, cursor='crosshair',
            bg='#0b0e13', highlightthickness=1, highlightbackground=theme.BORDER
        )
        self.canvas.pack(padx=10, pady=4)
        self.canvas.create_image(0, 0, image=self.photo, anchor='nw')
        self.start = None
        self.rect = None
        self.box = None
        self.canvas.bind('<ButtonPress-1>', self._down)
        self.canvas.bind('<B1-Motion>', self._drag)
        self.canvas.bind('<ButtonRelease-1>', self._up)
        buttons = ttk.Frame(self)
        buttons.pack(fill='x', padx=10, pady=(6, 10))
        ttk.Button(buttons, text='저장', style='Accent.TButton', command=self._save).pack(side='right')
        ttk.Button(buttons, text='취소', style='Small.TButton', command=self.destroy).pack(side='right', padx=6)

    def _down(self, event):
        self.start = (event.x, event.y)
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(event.x, event.y, event.x, event.y, outline=theme.ACCENT, width=2)

    def _drag(self, event):
        if self.start and self.rect:
            self.canvas.coords(self.rect, *self.start, event.x, event.y)

    def _up(self, event):
        if not self.start:
            return
        x1, y1 = self.start
        self.box = (round(min(x1, event.x) / self.scale), round(min(y1, event.y) / self.scale),
                    round(max(x1, event.x) / self.scale), round(max(y1, event.y) / self.scale))

    def _save(self):
        try:
            region = NormalizedRegion.from_pixels(self.box, self.original_size)
            self.store.set_region(self.profile_key, self.key, region)
            cropped = region.crop(self.source_image)
            self.master.on_region_saved(self.key, cropped)
            self.destroy()
        except (TypeError, ValueError) as exc:
            messagebox.showerror('영역 저장 실패', str(exc), parent=self)