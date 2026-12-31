from __future__ import annotations

from dataclasses import dataclass
from PIL import Image
import mss


@dataclass(frozen=True)
class DisplayInfo:
    index: int
    name: str
    left: int
    top: int
    width: int
    height: int

    @property
    def bounds(self) -> dict[str, int]:
        return {'left': self.left, 'top': self.top, 'width': self.width, 'height': self.height}


def list_displays() -> list[DisplayInfo]:
    with mss.mss() as sct:
        displays = []
        for index, monitor in enumerate(sct.monitors[1:], start=1):
            displays.append(DisplayInfo(
                index=index, name=f'Monitor {index}',
                left=monitor['left'], top=monitor['top'],
                width=monitor['width'], height=monitor['height']
            ))
        return displays


def capture_display(display: DisplayInfo) -> Image.Image:
    with mss.mss() as sct:
        shot = sct.grab(display.bounds)
        return Image.frombytes('RGB', shot.size, shot.rgb)