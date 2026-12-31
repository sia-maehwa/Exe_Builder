from __future__ import annotations

import hashlib
import queue
import time
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import ImageTk

from .capture import DisplayInfo, capture_display, list_displays
from .combat import BossTemplateTracker, CombatAnalyzer, HealthBarReader
from .core import AppSettingsStore, LocalOCR, ProfileStore, app_data_dir
from .hotkeys import GlobalHotkeyManager, HotkeyConfigStore
from .hotkey_dialog import HotkeySettingsDialog

COOLDOWNS = {'맹습 (E)': 11, '낙화참 · 만개 (T)': 12}
REGIONS = {
    '보스 이름': 'boss_name',
    '보스 타이머': 'boss_timer',
    '보스 체력바 내부': 'boss_hp',
    '브라키온 외형 템플릿': 'boss_template',
}


class HunterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Brakion Hunter 0.2.0')
        self.geometry('1180x850')
        self.minsize(920, 680)
        self.store = ProfileStore(app_data_dir() / 'profiles.json')
        self.ui_settings = AppSettingsStore(app_data_dir() / 'ui_settings.json')
        self.ui_config = self.ui_settings.load()
        self.always_on_top_var = tk.BooleanVar(value=self.ui_config['always_on_top'])
        self.ocr = LocalOCR()
        self.health_reader = HealthBarReader()
        self.template_tracker = BossTemplateTracker()
        self.combat = CombatAnalyzer('브라키온')
        self.displays: list[DisplayInfo] = []
        self.display: DisplayInfo | None = None
        self.frame = None
        self.preview_ref = None
        self.cooldown_ends: dict[str, float] = {}
        self.cooldown_vars: dict[str, tk.StringVar] = {}
        self.combat_monitoring = False
        self.live = False
        self.monitor_interval_ms = 900
        self.hotkey_events = queue.Queue()
        self.hotkey_store = HotkeyConfigStore(app_data_dir() / 'hotkeys.json')
        self.hotkey_config = self.hotkey_store.load()
        self.hotkey_manager = GlobalHotkeyManager(self.hotkey_events)
        self.hotkey_ok, self.hotkey_message = self.hotkey_manager.apply(self.hotkey_config)
        self.status = tk.StringVar(value='모니터를 선택하세요.')
        self.hotkey_status = tk.StringVar(value=self.hotkey_message)
        self.timer_text = tk.StringVar(value='보스 타이머: 인식 대기')
        self.combat_state_text = tk.StringVar(value='전투 상태: 대기')
        self.combat_detail_text = tk.StringVar(value='전투 분석을 시작하면 인식 결과가 표시됩니다.')
        self.target_text = tk.StringVar(value='대상 위치: 미확인')
        self.health_text = tk.StringVar(value='보스 체력: 미측정')
        self._build()
        self.apply_always_on_top(self.always_on_top_var.get(), save=False)
        self.refresh_displays()
        self.protocol('WM_DELETE_WINDOW', self._on_close)
        self.after(250, self._tick)

    def _build(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill='both', expand=True)
        ttk.Label(root, text='BRAKION HUNTER', font=('Segoe UI', 20, 'bold')).pack(anchor='w')
        ttk.Label(root, text='LOCAL COMBAT VISION · WINDOWS 10 / 11').pack(anchor='w', pady=(0, 10))

        display_bar = ttk.Frame(root)
        display_bar.pack(fill='x', pady=4)
        self.display_var = tk.StringVar()
        self.combo = ttk.Combobox(display_bar, textvariable=self.display_var, state='readonly', width=48)
        self.combo.pack(side='left', padx=(0, 8))
        self.combo.bind('<<ComboboxSelected>>', self._select_display)
        ttk.Button(display_bar, text='모니터 새로 검색', command=self.refresh_displays).pack(side='left')
        ttk.Button(display_bar, text='화면 캡처', command=self.capture_once).pack(side='left', padx=6)
        ttk.Button(display_bar, text='실시간 미리보기', command=self.toggle_live).pack(side='left')
        ttk.Button(display_bar, text='단축키 설정', command=self.open_hotkey_settings).pack(side='left', padx=6)
        ttk.Checkbutton(
            display_bar, text='항상 위에 표시', variable=self.always_on_top_var,
            command=self.toggle_always_on_top
        ).pack(side='left', padx=6)

        self.preview = ttk.Label(root, text='화면 미리보기가 여기에 표시됩니다.', anchor='center')
        self.preview.pack(fill='both', expand=True, pady=8)

        region_bar = ttk.LabelFrame(root, text='전투 인식 영역 설정', padding=8)
        region_bar.pack(fill='x')
        for label, key in REGIONS.items():
            ttk.Button(region_bar, text=f'{label} 지정', command=lambda k=key: self.pick_region(k)).pack(side='left', padx=3, pady=2)

        combat_box = ttk.LabelFrame(root, text='브라키온 전투 분석', padding=8)
        combat_box.pack(fill='x', pady=(8, 0))
        actions = ttk.Frame(combat_box)
        actions.pack(fill='x')
        ttk.Button(actions, text='현재 화면 분석', command=self.analyze_current_frame).pack(side='left', padx=3)
        self.monitor_button = ttk.Button(actions, text='전투 감시 시작', command=self.toggle_combat_monitor)
        self.monitor_button.pack(side='left', padx=3)
        ttk.Button(actions, text='전투 상태 초기화', command=self.reset_combat).pack(side='left', padx=3)
        ttk.Label(combat_box, textvariable=self.combat_state_text, font=('Segoe UI', 15, 'bold')).pack(anchor='w', pady=(8, 2))
        ttk.Label(combat_box, textvariable=self.combat_detail_text, wraplength=1080).pack(anchor='w')
        metrics = ttk.Frame(combat_box)
        metrics.pack(fill='x', pady=(6, 0))
        ttk.Label(metrics, textvariable=self.health_text).pack(side='left', padx=(0, 20))
        ttk.Label(metrics, textvariable=self.target_text).pack(side='left', padx=(0, 20))
        ttk.Label(metrics, textvariable=self.timer_text).pack(side='left')

        skill_box = ttk.LabelFrame(root, text='스킬 쿨타임 기록', padding=8)
        skill_box.pack(fill='x', pady=(8, 0))
        for name in COOLDOWNS:
            ttk.Button(skill_box, text=f'{name} 사용 기록', command=lambda n=name: self.record_cooldown(n)).pack(side='left', padx=4)
            var = tk.StringVar(value='준비')
            self.cooldown_vars[name] = var
            ttk.Label(skill_box, textvariable=var, width=8).pack(side='left', padx=(0, 14))
        ttk.Label(root, textvariable=self.status).pack(anchor='w', pady=(8, 0))
        ttk.Label(root, textvariable=self.hotkey_status, foreground='#555').pack(anchor='w')
        ttk.Label(root, text='참고: 화면 분석은 시각적 추정입니다. 게임 내부 데이터 접근 및 게임 입력 전송은 하지 않습니다.', foreground='#666').pack(anchor='w')

    def apply_always_on_top(self, enabled: bool, save: bool = True):
        enabled = bool(enabled)
        try:
            self.attributes('-topmost', enabled)
        except tk.TclError as exc:
            self.status.set(f'항상 위에 표시 설정 실패: {exc}')
            return False
        if save:
            self.ui_config['always_on_top'] = enabled
            self.ui_settings.save(self.ui_config)
        return True

    def toggle_always_on_top(self):
        enabled = self.always_on_top_var.get()
        if self.apply_always_on_top(enabled):
            self.status.set('항상 위에 표시를 켰습니다.' if enabled else '항상 위에 표시를 껐습니다.')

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

    def _template_path(self):
        key = hashlib.sha1(self._profile_key().encode('utf-8')).hexdigest()[:16]
        folder = app_data_dir() / 'templates'
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f'{key}_brakion.png'

    def on_region_saved(self, key: str, image=None):
        if key == 'boss_template' and image is not None:
            path = self._template_path()
            image.save(path, format='PNG')
            self.template_tracker.set_template(image)
            self.status.set(f'브라키온 템플릿 저장 완료: {image.width}×{image.height}')
        else:
            self.status.set(f'{key} 인식 영역 저장 완료')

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
        image.thumbnail((1080, 500))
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

    def _load_template(self):
        path = self._template_path()
        return self.template_tracker.load(path)

    def _read_region_text(self, name: str) -> str:
        region = self.store.get_region(self._profile_key(), name)
        if region is None or self.frame is None:
            return ''
        return self.ocr.read(region.crop(self.frame))

    def analyze_current_frame(self):
        if self.frame is None:
            self.capture_once()
        if self.frame is None:
            return
        try:
            name_text = self._read_region_text('boss_name')
            timer_text = self._read_region_text('boss_timer')
            timer_seconds = None
            if timer_text:
                from .core import parse_countdown
                timer_seconds = parse_countdown(timer_text)
            self.timer_text.set(f'보스 타이머: {timer_text or "미인식"}' + (f' ({timer_seconds}초)' if timer_seconds is not None else ''))

            hp_ratio = None
            hp_region = self.store.get_region(self._profile_key(), 'boss_hp')
            if hp_region is not None:
                hp_ratio = self.health_reader.read(hp_region.crop(self.frame))
            if hp_ratio is None:
                self.health_text.set('보스 체력: 영역 미설정/판독 불가')
            else:
                self.health_text.set(f'보스 체력바 추정: {hp_ratio * 100:.1f}%')

            if self.template_tracker.template_gray is None:
                self._load_template()
            template = self.template_tracker.match(self.frame)
            result = self.combat.analyze(name_text, hp_ratio, template)
            self.combat_state_text.set(f'전투 상태: {result.state.value}')
            self.combat_detail_text.set(f'{result.recommendation}  |  {result.details}  |  이름 OCR: {name_text or "미인식"}  |  템플릿 점수: {result.template_score:.3f}')
            if template.found and template.box:
                x, y, w, h = template.box
                self.target_text.set(f'대상 위치: 중심 ({x + w // 2}, {y + h // 2}) px · 일치도 {template.score:.3f}')
            else:
                self.target_text.set('대상 위치: 템플릿 미검출')
            self.status.set('화면 전투 분석 완료')
        except Exception as exc:
            self.status.set(f'전투 분석 오류: {exc}')
            messagebox.showerror('전투 분석 오류', str(exc))

    def start_combat_monitor(self):
        if self.combat_monitoring:
            return
        self.combat_monitoring = True
        self.monitor_button.configure(text='전투 감시 중지')
        self.status.set('전투 분석 시작: 화면을 주기적으로 분석합니다.')
        self._combat_tick()

    def stop_combat_monitor(self):
        self.combat_monitoring = False
        self.monitor_button.configure(text='전투 감시 시작')
        self.status.set('전투 분석을 중지했습니다.')

    def toggle_combat_monitor(self):
        if self.combat_monitoring:
            self.stop_combat_monitor()
        else:
            self.start_combat_monitor()

    def open_hotkey_settings(self):
        HotkeySettingsDialog(self, self.hotkey_config, self.apply_hotkey_settings)

    def apply_hotkey_settings(self, config):
        ok, message = self.hotkey_manager.apply(config)
        if not ok:
            self.hotkey_status.set(f'단축키 등록 실패: {message}')
            messagebox.showerror('단축키 등록 실패', message, parent=self)
            return False
        self.hotkey_config = config
        self.hotkey_store.save(config)
        self.hotkey_status.set(message)
        self.status.set('단축키 설정을 저장했습니다.')
        return True

    def _process_hotkey_events(self):
        while True:
            try:
                action = self.hotkey_events.get_nowait()
            except queue.Empty:
                break
            if action == 'start':
                self.start_combat_monitor()
            elif action == 'stop':
                self.stop_combat_monitor()
            elif action == 'emergency':
                self.stop_combat_monitor()
                self.live = False
                self.status.set('비상 정지: 모든 화면 분석 및 미리보기를 중지했습니다.')

    def _on_close(self):
        self.combat_monitoring = False
        self.live = False
        self.hotkey_manager.stop()
        self.destroy()

    def _combat_tick(self):
        if not self.combat_monitoring or not self.display:
            return
        try:
            self.frame = capture_display(self.display)
            self._show_preview()
            self.analyze_current_frame()
        except Exception as exc:
            self.status.set(f'전투 감시 오류: {exc}')
        if self.combat_monitoring:
            self.after(self.monitor_interval_ms, self._combat_tick)

    def reset_combat(self):
        self.combat = CombatAnalyzer('브라키온')
        self.combat_state_text.set('전투 상태: 대기')
        self.combat_detail_text.set('전투 상태를 초기화했습니다.')
        self.health_text.set('보스 체력: 미측정')
        self.target_text.set('대상 위치: 미확인')
        self.status.set('전투 상태 초기화 완료')

    def record_cooldown(self, name: str):
        self.cooldown_ends[name] = time.monotonic() + COOLDOWNS[name]
        self.status.set(f'{name} 사용 시각을 기록했습니다.')

    def _tick(self):
        self._process_hotkey_events()
        now = time.monotonic()
        for name, end in self.cooldown_ends.items():
            remaining = max(0, int(end - now + 0.99))
            self.cooldown_vars[name].set('준비' if remaining == 0 else f'{remaining}초')
        self.after(250, self._tick)


def set_windows_dpi_awareness():
    import ctypes
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def main():
    set_windows_dpi_awareness()
    HunterApp().mainloop()