from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


class CombatState(str, Enum):
    WAITING = '대기'
    BOSS_FOUND = '브라키온 발견'
    TRACKING = '브라키온 추적 중'
    DAMAGE_CONFIRMED = '피해 변화 확인'
    NO_DAMAGE = '체력 변화 없음'
    TARGET_LOST = '대상 탐색 필요'
    DEFEAT_SUSPECTED = '처치 가능성'


@dataclass(frozen=True)
class TemplateMatch:
    found: bool
    score: float = 0.0
    box: tuple[int, int, int, int] | None = None


@dataclass(frozen=True)
class CombatResult:
    state: CombatState
    boss_visible: bool
    name_match: bool
    template_score: float
    health_ratio: float | None
    health_delta: float | None
    recommendation: str
    details: str


class HealthBarReader:
    """Estimates left-to-right fill ratio from a tightly cropped bar interior.

    The selected region should exclude the frame, text, icons, and background.
    This is a visual estimate, not game-state access.
    """

    def __init__(self, saturation_threshold: int = 65, value_threshold: int = 55,
                 active_column_fraction: float = 0.18):
        self.saturation_threshold = saturation_threshold
        self.value_threshold = value_threshold
        self.active_column_fraction = active_column_fraction

    def read(self, image: Image.Image) -> float | None:
        rgb = np.asarray(image.convert('RGB'))
        if rgb.size == 0 or rgb.shape[1] < 8 or rgb.shape[0] < 2:
            return None
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]
        active = (sat >= self.saturation_threshold) & (val >= self.value_threshold)
        column_strength = active.mean(axis=0)
        columns = column_strength >= self.active_column_fraction
        indices = np.flatnonzero(columns)
        if len(indices) == 0:
            return 0.0
        first = int(indices[0])
        last = int(indices[-1])
        if first > image.width * 0.15:
            return None
        return float(np.clip((last + 1) / image.width, 0.0, 1.0))


class BossTemplateTracker:
    """Multi-scale template matching over visible pixels only."""

    def __init__(self, threshold: float = 0.72):
        self.threshold = threshold
        self.template_gray: np.ndarray | None = None

    def load(self, path: Path) -> bool:
        if not path.exists():
            self.template_gray = None
            return False
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None or image.shape[0] < 12 or image.shape[1] < 12:
            self.template_gray = None
            return False
        self.template_gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        return True

    def set_template(self, image: Image.Image) -> None:
        rgb = np.asarray(image.convert('RGB'))
        if rgb.shape[0] < 12 or rgb.shape[1] < 12:
            raise ValueError('템플릿 영역이 너무 작습니다. 가로·세로 12픽셀 이상으로 지정하세요.')
        self.template_gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    def match(self, image: Image.Image) -> TemplateMatch:
        if self.template_gray is None:
            return TemplateMatch(False)
        source = cv2.cvtColor(np.asarray(image.convert('RGB')), cv2.COLOR_RGB2GRAY)
        base_h, base_w = self.template_gray.shape[:2]
        best_score = -1.0
        best_box = None
        for scale in (0.80, 0.90, 1.00, 1.10, 1.20):
            width = max(12, int(base_w * scale))
            height = max(12, int(base_h * scale))
            if width >= source.shape[1] or height >= source.shape[0]:
                continue
            template = cv2.resize(self.template_gray, (width, height), interpolation=cv2.INTER_AREA)
            response = cv2.matchTemplate(source, template, cv2.TM_CCOEFF_NORMED)
            _, score, _, location = cv2.minMaxLoc(response)
            if score > best_score:
                best_score = float(score)
                best_box = (int(location[0]), int(location[1]), width, height)
        if best_box is None:
            return TemplateMatch(False)
        return TemplateMatch(best_score >= self.threshold, best_score, best_box)


class CombatAnalyzer:
    def __init__(self, expected_boss_name: str = '브라키온', damage_epsilon: float = 0.008,
                 lost_after_frames: int = 3):
        self.expected_boss_name = expected_boss_name
        self.damage_epsilon = damage_epsilon
        self.lost_after_frames = lost_after_frames
        self.previous_health: float | None = None
        self.was_visible = False
        self.missing_frames = 0
        self.last_damage_at: float | None = None
        self.last_seen_at: float | None = None

    @staticmethod
    def normalize_name(value: str) -> str:
        return ''.join(value.casefold().split()).replace('브라키온', '브라키온')

    def analyze(self, name_text: str, health_ratio: float | None,
                template: TemplateMatch | None = None, now: float | None = None) -> CombatResult:
        now = time.monotonic() if now is None else now
        name_match = self.normalize_name(self.expected_boss_name) in self.normalize_name(name_text)
        template_score = template.score if template else 0.0
        template_match = bool(template and template.found)
        visible = name_match or template_match
        delta = None
        if health_ratio is not None:
            health_ratio = float(np.clip(health_ratio, 0.0, 1.0))

        if visible:
            self.missing_frames = 0
            just_appeared = not self.was_visible
            self.was_visible = True
            self.last_seen_at = now
            if health_ratio is not None and self.previous_health is not None:
                delta = health_ratio - self.previous_health
                if delta <= -self.damage_epsilon:
                    self.last_damage_at = now
            if health_ratio is not None:
                self.previous_health = health_ratio

            if health_ratio is not None and health_ratio <= 0.02:
                state = CombatState.DEFEAT_SUSPECTED
                recommendation = '체력바가 거의 비었습니다. 처치 표시를 확인하세요.'
                details = '체력바 시각 추정치가 2% 이하입니다. 체력바 소멸만으로 처치를 확정하지 않습니다.'
            elif delta is not None and delta <= -self.damage_epsilon:
                state = CombatState.DAMAGE_CONFIRMED
                recommendation = '체력 감소가 확인됐습니다. 공격 명중 가능성이 있습니다.'
                details = f'이전 관측 대비 체력바 변화: {delta * 100:.1f}%p'
            elif just_appeared:
                state = CombatState.BOSS_FOUND
                recommendation = '브라키온 후보를 찾았습니다. 실제 모델·거리·전방 방향을 확인하세요.'
                details = '이름표 또는 저장한 화면 템플릿이 일치했습니다.'
            elif self.last_damage_at is not None and now - self.last_damage_at >= 5.0:
                state = CombatState.NO_DAMAGE
                recommendation = '최근 체력 감소가 없습니다. 사거리·방향·봉인 상태를 확인하세요.'
                details = '화면 관측만으로 빗나감 원인을 단정하지 않습니다.'
            else:
                state = CombatState.TRACKING
                recommendation = '브라키온 추적 중입니다. 돌진 사거리와 방향을 확인하세요.'
                details = '화면상 대상은 확인됐지만 2D 좌표만으로 3D 사거리를 확정할 수 없습니다.'
        else:
            if self.was_visible:
                self.missing_frames += 1
            if self.was_visible and self.missing_frames >= self.lost_after_frames:
                state = CombatState.TARGET_LOST
                recommendation = '브라키온이 화면에서 사라졌습니다. 카메라와 시야를 다시 확인하세요.'
                details = f'{self.missing_frames}회 연속 미검출. 처치로 단정하지 않습니다.'
                self.was_visible = False
                self.previous_health = None
                self.last_damage_at = None
            else:
                state = CombatState.WAITING
                recommendation = '브라키온을 탐색 중입니다. 이름표·템플릿 영역을 확인하세요.'
                details = '아직 브라키온을 확정적으로 찾지 못했습니다.'

        return CombatResult(state, visible, name_match, template_score, health_ratio, delta, recommendation, details)