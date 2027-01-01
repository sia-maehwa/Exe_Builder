from __future__ import annotations

import hashlib
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageDraw, ImageTk

from .capture import (
    DisplayInfo, WindowInfo, FrameCaptureWorker, capture_target,
    list_displays, list_windows, window_capture_supported,
)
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
        self.title('Brakion Hunter 0.3.0')
        self.geometry('1120x780')
        self.minsize(900, 640)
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
        self.window_capture_supported = window_capture_supported()
        self.capture_mode_var = tk.StringVar(value='창 단위' if self.window_capture_supported else '모니터 전체')
        self.windows: list[WindowInfo] = []
        self.selected_window: WindowInfo | None = None
        self.capture_queue = queue.Queue(maxsize=2)
        self.capture_worker: FrameCaptureWorker | None = None
        self.capture_worker_target_key = None
        self.capture_worker_interval: float | None = None
        self.capture_poll_scheduled = False
        self.tray_events = queue.Queue()
        self.tray_icon = None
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
        self.refresh_windows()
        self.protocol('WM_DELETE_WINDOW', self._on_close)
        self.after(250, self._tick)

    def _build(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill='both', expand=True)
        ttk.Label(root, text='BRAKION HUNTER', font=('Segoe UI', 20, 'bold')).pack(anchor='w')
        ttk.Label(root, text='LOCAL COMBAT VISION · WINDOWS 10 / 11').pack(anchor='w', pady=(0, 8))

        target_bar = ttk.Frame(root)
        target_bar.pack(fill='x', pady=4)
        ttk.Label(target_bar, text='캡처 방식').pack(side='left', padx=(0, 6))
        mode_values = ('창 단위', '모니터 전체')
        self.capture_mode_combo = ttk.Combobox(
            target_bar, textvariable=self.capture_mode_var, values=mode_values,
            state='readonly', width=14
        )
        self.capture_mode_combo.pack(side='left', padx=(0, 10))
        self.capture_mode_combo.bind('<<ComboboxSelected>>', self._capture_mode_changed)
        ttk.Label(target_bar, text='대상 창').pack(side='left', padx=(0, 6))
        self.window_var = tk.StringVar()
        self.window_combo = ttk.Combobox(
            target_bar, textvariable=self.window_var, state='readonly', width=46
        )
        self.window_combo.pack(side='left', padx=(0, 6))
        self.window_combo.bind('<<ComboboxSelected>>', self._select_window)
        ttk.Button(target_bar, text='창 새로 검색', command=self.refresh_windows).pack(side='left')
        ttk.Button(target_bar, text='트레이로 숨기기', command=self.hide_to_tray).pack(side='right', padx=(6, 0))

        display_bar = ttk.Frame(root)
        display_bar.pack(fill='x', pady=4)
        ttk.Label(display_bar, text='모니터').pack(side='left', padx=(0, 6))
        self.display_var = tk.StringVar()
        self.combo = ttk.Combobox(display_bar, textvariable=self.display_var, state='readonly', width=42)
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

        self.preview = ttk.Label(root, text='선택한 창 또는 모니터의 미리보기가 여기에 표시됩니다.', anchor='center')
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
        ttk.Label(combat_box, textvariable=self.combat_detail_text, wraplength=1060).pack(anchor='w')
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
        ttk.Label(
            root,
            text='화면 분석은 시각적 추정이며, 게임 내부 데이터 접근이나 게임 입력 전송은 하지 않습니다.',
            foreground='#666'
        ).pack(anchor='w')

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

    def refresh_windows(self):
        if not self.window_capture_supported:
            self.window_combo['values'] = ()
            self.window_var.set('')
            self.selected_window = None
            if self.capture_mode_var.get() == '창 단위':
                self.status.set('이 Windows 환경에서는 창 단위 캡처를 사용할 수 없습니다. 모니터 전체를 선택하세요.')
            return
        try:
            windows = [
                item for item in list_windows()
                if item.title and 'brakion hunter' not in item.title.casefold()
            ]
        except Exception as exc:
            self.windows = []
            self.selected_window = None
            self.window_combo['values'] = ()
            self.window_var.set('')
            self.status.set(f'창 목록을 가져오지 못했습니다: {exc}')
            return

        windows.sort(key=lambda item: (0 if 'roblox' in item.title.casefold() else 1, item.title.casefold()))
        previous_title = self.selected_window.title if self.selected_window else None
        self.windows = windows
        labels = [item.label for item in windows]
        self.window_combo['values'] = labels
        if not windows:
            self.selected_window = None
            self.window_var.set('')
            self.status.set('캡처할 창이 없습니다. 대상 프로그램을 실행한 뒤 창 새로 검색을 누르세요.')
            return

        index = next((i for i, item in enumerate(windows) if item.title == previous_title), 0)
        self.window_combo.current(index)
        self.selected_window = windows[index]
        if self.capture_mode_var.get() == '창 단위':
            self.status.set(f'창 선택됨: {self.selected_window.title}')

    def _select_window(self, _event=None):
        index = self.window_combo.current()
        if 0 <= index < len(self.windows):
            self.selected_window = self.windows[index]
            self.status.set(f'캡처 대상 창: {self.selected_window.title}')
            if self.live or self.combat_monitoring:
                self._ensure_capture_worker()

    def _capture_mode_changed(self, _event=None):
        if self.capture_mode_var.get() == '창 단위':
            if not self.window_capture_supported:
                self.capture_mode_var.set('모니터 전체')
                messagebox.showwarning(
                    '창 단위 캡처 미지원',
                    'Windows Graphics Capture를 사용할 수 없습니다. Windows 10 1903 이상 환경에서 다시 시도하거나 모니터 캡처를 사용하세요.',
                    parent=self
                )
                return
            if not self.windows:
                self.refresh_windows()
        self.status.set(f'캡처 방식 변경: {self.capture_mode_var.get()}')
        if self.live or self.combat_monitoring:
            self._ensure_capture_worker()



    def _profile_key(self) -> str:
        if self.capture_mode_var.get() == '창 단위':
            if not self.selected_window:
                raise RuntimeError('먼저 캡처할 창을 선택하세요.')
            if self.frame is None:
                raise RuntimeError('먼저 창 화면을 캡처하세요.')
            return self.store.key(
                f'Window:{self.selected_window.title}',
                self.frame.width,
                self.frame.height,
                1.0
            )
        if not self.display:
            raise RuntimeError('먼저 모니터를 선택하세요.')
        return self.store.key(self.display.name, self.display.width, self.display.height, 1.0)

    def _current_target(self):
        if self.capture_mode_var.get() == '창 단위':
            if not self.selected_window:
                raise RuntimeError('캡처할 창이 선택되지 않았습니다. 창 새로 검색을 눌러주세요.')
            return self.selected_window
        if not self.display:
            raise RuntimeError('먼저 모니터를 선택하세요.')
        return self.display

    def _target_key(self, target):
        if isinstance(target, WindowInfo):
            return ('window', target.hwnd)
        return ('display', target.index)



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
        try:
            self.frame = capture_target(self._current_target())
            self._show_preview()
            self.status.set(f'캡처 완료: {self.frame.width}×{self.frame.height}')
        except Exception as exc:
            self.status.set(f'캡처 오류: {exc}')
            messagebox.showerror('화면 캡처 오류', str(exc), parent=self)

    def _show_preview(self):
        if self.frame is None:
            return
        image = self.frame.copy()
        image.thumbnail((1060, 440))
        self.preview_ref = ImageTk.PhotoImage(image)
        self.preview.configure(image=self.preview_ref, text='')

    def toggle_live(self):
        self.live = not self.live
        self.status.set('실시간 미리보기 실행 중' if self.live else '실시간 미리보기 중지')
        if self.live or self.combat_monitoring:
            self._ensure_capture_worker()
        else:
            self._stop_capture_worker()

    def _ensure_capture_worker(self):
        if not (self.live or self.combat_monitoring):
            self._stop_capture_worker()
            return
        try:
            target = self._current_target()
        except Exception as exc:
            self.status.set(str(exc))
            return

        target_key = self._target_key(target)
        interval = 0.20 if self.live else self.monitor_interval_ms / 1000.0
        if self.capture_worker and (
            self.capture_worker_target_key != target_key
            or self.capture_worker_interval != interval
            or not self.capture_worker.is_alive()
        ):
            self._stop_capture_worker()

        if self.capture_worker is None:
            self.capture_worker = FrameCaptureWorker(
                target, self.capture_queue, interval_seconds=interval
            )
            self.capture_worker_target_key = target_key
            self.capture_worker_interval = interval
            self.capture_worker.start()

        if not self.capture_poll_scheduled:
            self.capture_poll_scheduled = True
            self.after(80, self._poll_capture_queue)

    def _stop_capture_worker(self):
        worker = self.capture_worker
        self.capture_worker = None
        self.capture_worker_target_key = None
        self.capture_worker_interval = None
        if worker:
            worker.stop()
        while True:
            try:
                self.capture_queue.get_nowait()
            except queue.Empty:
                break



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
        self._analyze_frame(show_dialog=True)

    def _analyze_frame(self, show_dialog=False):
        try:
            name_text = self._read_region_text('boss_name')
            timer_text = self._read_region_text('boss_timer')
            timer_seconds = None
            if timer_text:
                from .core import parse_countdown
                timer_seconds = parse_countdown(timer_text)
            self.timer_text.set(
                f'보스 타이머: {timer_text or "미인식"}'
                + (f' ({timer_seconds}초)' if timer_seconds is not None else '')
            )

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
            self.combat_detail_text.set(
                f'{result.recommendation}  |  {result.details}  |  '
                f'이름 OCR: {name_text or "미인식"}  |  템플릿 점수: {result.template_score:.3f}'
            )
            if template.found and template.box:
                x, y, w, h = template.box
                self.target_text.set(
                    f'대상 위치: 중심 ({x + w // 2}, {y + h // 2}) px · 일치도 {template.score:.3f}'
                )
            else:
                self.target_text.set('대상 위치: 템플릿 미검출')
            self.status.set('화면 전투 분석 완료')
        except Exception as exc:
            self.status.set(f'전투 분석 오류: {exc}')
            if show_dialog:
                messagebox.showerror('전투 분석 오류', str(exc), parent=self)



    def start_combat_monitor(self):
        if self.combat_monitoring:
            return
        self.combat_monitoring = True
        self.monitor_button.configure(text='전투 감시 중지')
        self.status.set('전투 분석 시작: 선택한 캡처 대상만 백그라운드에서 수집합니다.')
        self._ensure_capture_worker()

    def stop_combat_monitor(self):
        self.combat_monitoring = False
        self.monitor_button.configure(text='전투 감시 시작')
        self.status.set('전투 분석을 중지했습니다.')
        if not self.live:
            self._stop_capture_worker()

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
                self._stop_capture_worker()
                self.status.set('비상 정지: 화면 캡처·분석·미리보기를 중지했습니다.')

    def _ensure_tray(self):
        if self.tray_icon is not None:
            return
        import pystray

        icon_image = Image.new('RGBA', (64, 64), (24, 36, 54, 255))
        draw = ImageDraw.Draw(icon_image)
        draw.rounded_rectangle((7, 7, 57, 57), radius=12, fill=(48, 104, 160, 255))
        draw.text((22, 15), 'B', fill=(255, 255, 255, 255))

        self.tray_icon = pystray.Icon(
            'BrakionHunter',
            icon_image,
            'Brakion Hunter',
            menu=pystray.Menu(
                pystray.MenuItem(
                    '창 열기',
                    lambda _icon, _item: self.tray_events.put('show'),
                    default=True
                ),
                pystray.MenuItem(
                    '프로그램 종료',
                    lambda _icon, _item: self.tray_events.put('quit')
                )
            )
        )
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def hide_to_tray(self):
        try:
            self._ensure_tray()
            self.withdraw()
            self.status.set('트레이에서 실행 중입니다. 아이콘 메뉴에서 창을 다시 열 수 있습니다.')
        except Exception as exc:
            messagebox.showerror('트레이 전환 실패', str(exc), parent=self)

    def _show_from_tray(self):
        self.deiconify()
        self.lift()
        try:
            self.focus_force()
        except tk.TclError:
            pass

    def _process_tray_events(self):
        while True:
            try:
                action = self.tray_events.get_nowait()
            except queue.Empty:
                break
            if action == 'show':
                self._show_from_tray()
            elif action == 'quit':
                self._quit_app()

    def _on_close(self):
        self.hide_to_tray()

    def _quit_app(self):
        self.combat_monitoring = False
        self.live = False
        self._stop_capture_worker()
        self.hotkey_manager.stop()
        if self.tray_icon is not None:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.destroy()

    def _poll_capture_queue(self):
        self.capture_poll_scheduled = False
        latest_frame = None
        latest_error = None
        while True:
            try:
                kind, payload = self.capture_queue.get_nowait()
            except queue.Empty:
                break
            if kind == 'frame':
                latest_frame = payload
            elif kind == 'error':
                latest_error = payload

        if latest_frame is not None:
            self.frame = latest_frame
            if self.live:
                self._show_preview()
            if self.combat_monitoring:
                self._analyze_frame(show_dialog=False)
        elif latest_error:
            self.status.set(f'캡처 대기/오류: {latest_error}')

        if self.live or self.combat_monitoring:
            if self.capture_worker is not None and not self.capture_worker.is_alive():
                self.status.set('캡처 작업이 종료되었습니다. 대상을 확인한 뒤 다시 시작하세요.')
                self.capture_worker = None
                self.capture_worker_target_key = None
            self.capture_poll_scheduled = True
            self.after(100, self._poll_capture_queue)
        else:
            self._stop_capture_worker()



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
        self._process_tray_events()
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