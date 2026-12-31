from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image
import numpy as np


@dataclass(frozen=True)
class NormalizedRegion:
    left: float
    top: float
    right: float
    bottom: float

    def __post_init__(self) -> None:
        values = (self.left, self.top, self.right, self.bottom)
        if any(v < 0 or v > 1 for v in values):
            raise ValueError('Region coordinates must be between 0 and 1.')
        if self.right <= self.left or self.bottom <= self.top:
            raise ValueError('Region must have positive width and height.')

    @classmethod
    def from_pixels(cls, box: tuple[int, int, int, int], size: tuple[int, int]) -> 'NormalizedRegion':
        x1, y1, x2, y2 = box
        width, height = size
        if width <= 0 or height <= 0:
            raise ValueError('Invalid image size.')
        if x1 < 0 or y1 < 0 or x2 > width or y2 > height or x2 <= x1 or y2 <= y1:
            raise ValueError('Pixel region is outside the image or empty.')
        return cls(x1 / width, y1 / height, x2 / width, y2 / height)

    def to_pixels(self, size: tuple[int, int]) -> tuple[int, int, int, int]:
        width, height = size
        x1 = max(0, min(width, round(self.left * width)))
        y1 = max(0, min(height, round(self.top * height)))
        x2 = max(0, min(width, round(self.right * width)))
        y2 = max(0, min(height, round(self.bottom * height)))
        if x2 <= x1 or y2 <= y1:
            raise ValueError('Region collapses at this resolution.')
        return x1, y1, x2, y2

    def crop(self, image: Image.Image) -> Image.Image:
        return image.crop(self.to_pixels(image.size))


def parse_countdown(text: str) -> int | None:
    cleaned = text.strip().replace('：', ':').replace(' ', '')
    match = re.search(r'(?:(\d{1,2}):(\d{1,2}))', cleaned)
    if match:
        minutes, seconds = map(int, match.groups())
        return minutes * 60 + seconds if seconds < 60 else None
    minute_match = re.search(r'(\d+)분', cleaned)
    second_match = re.search(r'(\d+)초', cleaned)
    if minute_match or second_match:
        minutes = int(minute_match.group(1)) if minute_match else 0
        seconds = int(second_match.group(1)) if second_match else 0
        return minutes * 60 + seconds
    if re.fullmatch(r'\d{1,3}', cleaned):
        return int(cleaned)
    return None


def app_data_dir() -> Path:
    root = Path(os.environ.get('LOCALAPPDATA', Path.home()))
    path = root / 'BrakionHunter'
    path.mkdir(parents=True, exist_ok=True)
    return path


class ProfileStore:
    def __init__(self, path: Path):
        self.path = path
        self.data: dict[str, Any] = {'profiles': {}}
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding='utf-8'))
                if isinstance(loaded, dict) and isinstance(loaded.get('profiles'), dict):
                    self.data = loaded
            except (OSError, json.JSONDecodeError):
                self.data = {'profiles': {}}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(self.path)

    @staticmethod
    def key(monitor_name: str, width: int, height: int, scale: float) -> str:
        return f'{monitor_name}|{width}x{height}|{scale:.2f}'

    def get_profile(self, key: str) -> dict[str, Any]:
        return self.data['profiles'].setdefault(key, {'regions': {}, 'cooldowns': {}})

    def set_region(self, key: str, name: str, region: NormalizedRegion) -> None:
        profile = self.get_profile(key)
        profile['regions'][name] = {
            'left': region.left, 'top': region.top,
            'right': region.right, 'bottom': region.bottom
        }
        self.save()

    def get_region(self, key: str, name: str) -> NormalizedRegion | None:
        raw = self.get_profile(key)['regions'].get(name)
        return NormalizedRegion(**raw) if raw else None


class AppSettingsStore:
    """Persists small UI preferences independently from monitor profiles."""

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> dict[str, Any]:
        defaults = {"always_on_top": False}
        if not self.path.exists():
            return defaults
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                return defaults
            return {"always_on_top": bool(loaded.get("always_on_top", False))}
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return defaults

    def save(self, settings: dict[str, Any]) -> None:
        payload = {"always_on_top": bool(settings.get("always_on_top", False))}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)


class LocalOCR:
    def __init__(self):
        self._engine = None

    def read(self, image: Image.Image) -> str:
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR
            self._engine = RapidOCR()
        result, _ = self._engine(np.asarray(image.convert('RGB')))
        if not result:
            return ''
        return ' '.join(str(item[1]) for item in result if len(item) > 1)