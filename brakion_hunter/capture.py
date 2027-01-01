from __future__ import annotations

from dataclasses import dataclass
import queue
import threading
from typing import Union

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


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str

    @property
    def label(self) -> str:
        return f'{self.title}  [HWND: {self.hwnd}]'


CaptureTarget = Union[DisplayInfo, WindowInfo]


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


def window_capture_supported() -> bool:
    try:
        from wgcapture import is_supported
        return bool(is_supported())
    except Exception:
        return False


def list_windows() -> list[WindowInfo]:
    try:
        from wgcapture import list_windows as enumerate_windows
    except ImportError as exc:
        raise RuntimeError('창 단위 캡처 모듈(wgcapture)이 설치되지 않았습니다.') from exc

    result = []
    for window in enumerate_windows():
        title = str(getattr(window, 'title', '')).strip()
        hwnd = int(getattr(window, 'hwnd', 0))
        if title and hwnd:
            result.append(WindowInfo(hwnd=hwnd, title=title))
    return result


def capture_display(display: DisplayInfo) -> Image.Image:
    with mss.mss() as sct:
        shot = sct.grab(display.bounds)
        return Image.frombytes('RGB', shot.size, shot.rgb)


def capture_window(window: WindowInfo) -> Image.Image:
    try:
        from wgcapture import Capturer
    except ImportError as exc:
        raise RuntimeError('창 단위 캡처 모듈(wgcapture)이 설치되지 않았습니다.') from exc

    with Capturer(window.hwnd, cursor=False, border=False) as capturer:
        pixels = capturer.grab(timeout=2.0, format='rgb')
    return Image.fromarray(pixels, mode='RGB')


def capture_target(target: CaptureTarget) -> Image.Image:
    if isinstance(target, WindowInfo):
        return capture_window(target)
    return capture_display(target)


class FrameCaptureWorker:
    """Captures only the selected window or monitor on a background thread."""

    def __init__(
        self,
        target: CaptureTarget,
        output_queue: queue.Queue,
        interval_seconds: float = 0.9,
    ):
        self.target = target
        self.output_queue = output_queue
        self.interval_seconds = max(0.05, float(interval_seconds))
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            name='BrakionHunterCapture',
            daemon=True,
        )
        self._thread.start()

    def is_alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def _publish(self, event) -> None:
        try:
            self.output_queue.put_nowait(event)
        except queue.Full:
            try:
                self.output_queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self.output_queue.put_nowait(event)
            except queue.Full:
                pass

    def _run(self) -> None:
        capturer = None
        while not self._stop_event.is_set():
            try:
                if isinstance(self.target, WindowInfo):
                    if capturer is None:
                        from wgcapture import Capturer
                        capturer = Capturer(
                            self.target.hwnd,
                            cursor=False,
                            border=False,
                        )
                    pixels = capturer.grab(timeout=1.0, format='rgb')
                    frame = Image.fromarray(pixels, mode='RGB')
                else:
                    frame = capture_display(self.target)

                self._publish(('frame', frame))
                self._stop_event.wait(self.interval_seconds)
            except Exception as exc:
                self._publish(('error', str(exc)))
                if capturer is not None:
                    try:
                        capturer.close()
                    except Exception:
                        pass
                    capturer = None
                if self._stop_event.wait(1.0):
                    break

        if capturer is not None:
            try:
                capturer.close()
            except Exception:
                pass

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        self._thread = None
