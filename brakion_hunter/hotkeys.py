from __future__ import annotations

import json
import os
import queue
import threading
from pathlib import Path
from typing import Any

DEFAULT_HOTKEYS = {
    "start": {"modifiers": ["ctrl", "alt"], "key": "F6"},
    "stop": {"modifiers": ["ctrl", "alt"], "key": "F7"},
    "emergency": {"modifiers": ["ctrl", "alt"], "key": "F8"},
}

MODIFIER_FLAGS = {"ctrl": 0x0002, "alt": 0x0001, "shift": 0x0004, "win": 0x0008}
KEY_CODES = {f"F{i}": 0x70 + i - 1 for i in range(1, 25)}
KEY_CODES.update({
    "PAUSE": 0x13, "INSERT": 0x2D, "DELETE": 0x2E, "HOME": 0x24, "END": 0x23,
    "PAGEUP": 0x21, "PAGEDOWN": 0x22, "SPACE": 0x20,
})

ACTIONS = ("start", "stop", "emergency")
ACTION_LABELS = {"start": "전투 분석 시작", "stop": "전투 분석 중지", "emergency": "비상 정지"}
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_NOREPEAT = 0x4000


def normalize_config(config: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    source = config or DEFAULT_HOTKEYS
    normalized: dict[str, dict[str, Any]] = {}
    for action in ACTIONS:
        raw = source.get(action, DEFAULT_HOTKEYS[action])
        modifiers = [str(value).lower() for value in raw.get("modifiers", [])]
        key = str(raw.get("key", "")).upper()
        if not modifiers or any(mod not in MODIFIER_FLAGS for mod in modifiers):
            raise ValueError(f"{ACTION_LABELS[action]}: modifier 키를 하나 이상 지정하세요.")
        if len(set(modifiers)) != len(modifiers):
            raise ValueError(f"{ACTION_LABELS[action]}: 중복 modifier가 있습니다.")
        if key not in KEY_CODES:
            raise ValueError(f"{ACTION_LABELS[action]}: 지원하지 않는 키입니다: {key}")
        normalized[action] = {"modifiers": sorted(modifiers), "key": key}
    signatures = [(tuple(value["modifiers"]), value["key"]) for value in normalized.values()]
    if len(signatures) != len(set(signatures)):
        raise ValueError("시작·중지·비상 정지 단축키는 서로 달라야 합니다.")
    return normalized


def hotkey_signature(setting: dict[str, Any]) -> str:
    names = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}
    ordered = [name for name in ("ctrl", "alt", "shift", "win") if name in setting["modifiers"]]
    return "+".join([names[name] for name in ordered] + [setting["key"]])


class HotkeyConfigStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> dict[str, dict[str, Any]]:
        if not self.path.exists():
            return normalize_config(DEFAULT_HOTKEYS)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return normalize_config(data)
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return normalize_config(DEFAULT_HOTKEYS)

    def save(self, config: dict[str, dict[str, Any]]) -> None:
        normalized = normalize_config(config)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)


class GlobalHotkeyManager:
    """Registers shortcuts for this app only; it never sends input to another app."""

    def __init__(self, event_queue: queue.Queue):
        self.event_queue = event_queue
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._ready = threading.Event()
        self._startup_error: str | None = None
        self._running = False

    def apply(self, config: dict[str, dict[str, Any]]) -> tuple[bool, str]:
        try:
            normalized = normalize_config(config)
        except ValueError as exc:
            return False, str(exc)

        self.stop()
        if os.name != "nt":
            return False, "전역 단축키는 Windows에서만 등록할 수 있습니다."

        self._ready.clear()
        self._startup_error = None
        self._running = True
        self._thread = threading.Thread(
            target=self._message_loop, args=(normalized,), daemon=True
        )
        self._thread.start()

        if not self._ready.wait(timeout=3.0):
            self.stop()
            return False, "단축키 등록 스레드가 시작되지 않았습니다."
        if self._startup_error:
            error = self._startup_error
            self.stop()
            return False, error

        descriptions = ", ".join(
            f"{ACTION_LABELS[action]}: {hotkey_signature(normalized[action])}"
            for action in ACTIONS
        )
        return True, f"전역 단축키 등록 완료 · {descriptions}"

    def _message_loop(self, config: dict[str, dict[str, Any]]) -> None:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = int(kernel32.GetCurrentThreadId())

        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0x0000)
        registered: list[int] = []
        id_to_action = {index + 1: action for index, action in enumerate(ACTIONS)}

        try:
            for hotkey_id, action in id_to_action.items():
                setting = config[action]
                modifiers = MOD_NOREPEAT
                for modifier in setting["modifiers"]:
                    modifiers |= MODIFIER_FLAGS[modifier]

                success = user32.RegisterHotKey(
                    None, hotkey_id, modifiers, KEY_CODES[setting["key"]]
                )
                if not success:
                    code = ctypes.get_last_error()
                    self._startup_error = (
                        f"{ACTION_LABELS[action]} 단축키 "
                        f"({hotkey_signature(setting)}) 등록 실패. "
                        f"다른 프로그램이 사용 중이거나 Windows 예약 조합일 수 있습니다. "
                        f"오류 코드: {code}"
                    )
                    break
                registered.append(hotkey_id)

            self._ready.set()
            if self._startup_error:
                return

            while self._running:
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result <= 0:
                    break
                if message.message == WM_HOTKEY:
                    action = id_to_action.get(int(message.wParam))
                    if action:
                        self.event_queue.put(action)
        finally:
            for hotkey_id in registered:
                user32.UnregisterHotKey(None, hotkey_id)
            self._thread_id = None
            self._running = False
            self._ready.set()

    def stop(self) -> None:
        self._running = False
        thread_id = self._thread_id
        if thread_id and os.name == "nt":
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None
        self._thread_id = None
