from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import ImageTk

from .capture import DisplayInfo, capture_display, list_displays
from .core import LocalOCR, NormalizedRegion, ProfileStore, app_data_dir, parse_countdown

COOLDOWNS = {'맹습 (E)': 11, '낙화참 · 만개 (T)': 12}
REGIONS = {'보스 이름': 'boss_name', '보스 타이머': 'boss_timer', '보스 체력바': 'boss_hp'}


class HunterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Brakion Hunter 0.1.1')
        self.geometry('1100x760')
        self.minsize(850, 600)
        self.store = ProfileStore(app_data_dir() / 'profiles.json')
        self.ocr = LocalOCR()
        self.displays: list[DisplayInfo] = []
        self.display: DisplayInfo | None = None
        self.frame = None
        self.preview_ref = None
        self.cooldown_ends: dict[str, float] = {}
        self.status = tk.StringVar(value='모니터를 선택하세요.')
        self.timer_text = tk.StringVar(value='타이머: 인식 대기')
        self._build()
        self.refresh_displays()
        self.after(500, self._tick)

    def _build(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill='both', expand=True)
        ttk.Label(root, text='BRAKION HUNTER', font=('Segoe UI', 20, 'bold')).pack(anchor='w')
        ttk.Label(root, text='LOCAL SCREEN ANALYSIS · WINDOWS 10 / 11').pack(anchor='w', pady=(0, 10))
        bar = ttk.Frame(root)
        bar.pack(fill='x', pady=4)
        self.display_var = tk.StringVar()
        self.combo = ttk.Combobox(bar, textvariable=self.display_var, state='readonly', width=48)
        self.combo.pack(side='left', padx=(0, 8))
        self.combo.bind('<<ComboboxSelected>>', self._select_display)
        ttk.Button(bar, text='모니터 새로 검색', command=self.refresh_displays).pack(side='left')
        ttk.Button(bar, text='화면 캡처', command=self.capture_once).pack(side='left', padx=6)
        ttk.Button(bar, text='실시간 미리보기', command=self.toggle_live).pack(side='left')
        self.preview = ttk.Label(root, text='화면 미리보기가 여기에 표시됩니다.', anchor='center')
        self.preview.pack(fill='both', expand=True, pady=10)
        region_bar = ttk.LabelFrame(root, text='인식 영역 설정', padding=8)
        region_bar.pack(fill='x')
        for label, key in REGIONS.items():
            ttk.Button(region_bar, text=f'{label} 영역 지정', command=lambda k=key: self.pick_region(k)).pack(side='left', padx=4)
        ttk.Button(region_bar, text='보스 타이머 OCR', command=self.read_timer).pack(side='left', padx=4)
        ttk.Label(root, textvariable=self.timer_text, font=('Segoe UI', 14, 'bold')).pack(anchor='w', pady=8)
        skills = ttk.LabelFrame(root, text='수동 쿨타임 기록', padding=8)
        skills.pack(fill='x')
        for name in COOLDOWNS:
            ttk.Button(skills, text=f'{name} 사용 기록', command=lambda n=name: self.record_cooldown(n)).pack(side='left', padx=4)
            ttk.Label(skills, textvariable=self._cooldown_var(name)).pack(side='left', padx=(0, 12))
        ttk.Label(root, textvariable=self.status).pack(anchor='w', pady=(8, 0))

    def refresh_displays(self):
        self.displays = list_displays()
        values = [f'{d.name} · {d.width}×{d.height} · offset({d.left},{d.top})' for d in self.displays]
        self.combo['values'] = values
        if self.displays:
            self.combo.current(0)
            self._select_display()
        else:
            self.status.set('사용 가능한 모니터가 없습니다.')

    def _select_display(self, _event=None):
        index = self.combo.current()
        if 0 <= index < len(self.displays):
            self.display = self.displays[index]
            self.status.set(f'{self.display.name}: {self.display.width}×{self.display.height}')

    def _profile_key(self) -> str:
        if not self.display:
            raise RuntimeError('먼저 모니터를 선택하세요.')
        return self.store.key(self.display.name, self.display.width, self.display.height, 1.0)

    def capture_once(self):
        if not self.display:
            return
        self.frame = capture_display(self.display)
        self._show_preview()
        self.status.set(f'캡처 완료: {self.frame.width}×{self.frame.height}')

    def _show_preview(self):
        if self.frame is None:
            return
        image = self.frame.copy()
        image.thumbnail((1000, 520))
        self.preview_ref = ImageTk.PhotoImage(image)
        self.preview.configure(image=self.preview_ref, text='')

    def toggle_live(self):
        self.live = not getattr(self, 'live', False)
        self.status.set('실시간 미리보기 실행 중' if self.live else '실시간 미리보기 중지')
        if self.live:
            self._live_tick()

    def _live_tick(self):
        if not self.live or not self.display:
            return
        try:
            self.frame = capture_display(self.display)
            self._show_preview()
        except Exception as exc:
            self.status.set(f'캡처 오류: {exc}')
        self.after(700, self._live_tick)

    def pick_region(self, key: str):
        if self.frame is None:
            self.capture_once()
        if self.frame is None:
            return
        from .region_picker import RegionPicker
        RegionPicker(self, self.frame.copy(), key, self._profile_key(), self.store)

    def read_timer(self):
        if self.frame is None:
            self.capture_once()
        if self.frame is None:
            return
        region = self.store.get_region(self._profile_key(), 'boss_timer')
        if region is None:
            messagebox.showinfo('영역 미설정', '먼저 보스 타이머 영역을 지정하세요.')
            return
        try:
            text = self.ocr.read(region.crop(self.frame))
            seconds = parse_countdown(text)
            self.timer_text.set(f'인식 결과: {text or "문자 없음"} · {seconds if seconds is not None else "판독 실패"}')
        except Exception as exc:
            messagebox.showerror('OCR 오류', str(exc))

    def _cooldown_var(self, name: str):
        if not hasattr(self, 'cooldown_vars'):
            self.cooldown_vars = {}
        self.cooldown_vars[name] = tk.StringVar(value='준비')
        return self.cooldown_vars[name]

    def record_cooldown(self, name: str):
        self.cooldown_ends[name] = time.monotonic() + COOLDOWNS[name]
        self.status.set(f'{name} 사용 시각을 기록했습니다.')

    def _tick(self):
        now = time.monotonic()
        for name, end in self.cooldown_ends.items():
            remaining = max(0, int(end - now + 0.99))
            if name in getattr(self, 'cooldown_vars', {}):
                self.cooldown_vars[name].set('준비' if remaining == 0 else f'{remaining}초')
        self.after(250, self._tick)


def set_windows_dpi_awareness():
    """Make screen coordinates use physical pixels on mixed-DPI Windows displays."""
    import ctypes
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def main():
    set_windows_dpi_awareness()
    app = HunterApp()
    app.mainloop()