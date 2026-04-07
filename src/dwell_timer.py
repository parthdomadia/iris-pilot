import time
from typing import Callable, Optional


class DwellTimer:
    def __init__(
        self,
        dwell_ms: int = 400,
        dead_zone_px: int = 50,
        on_focus: Optional[Callable[[int], None]] = None,
    ) -> None:
        self.dwell_ms = dwell_ms
        self.dead_zone_px = dead_zone_px
        self.on_focus = on_focus

        self._hwnd: int = 0
        self._start: float = 0.0
        self._anchor_x: int = 0
        self._anchor_y: int = 0
        self._fired: bool = False

    def update(self, hwnd: int, x: int, y: int) -> None:
        now = time.monotonic()

        if hwnd == 0:
            self._reset(hwnd, x, y, now)
            return

        if hwnd != self._hwnd:
            self._reset(hwnd, x, y, now)
            return

        dx = abs(x - self._anchor_x)
        dy = abs(y - self._anchor_y)
        if dx > self.dead_zone_px or dy > self.dead_zone_px:
            self._reset(hwnd, x, y, now)
            return

        elapsed_ms = (now - self._start) * 1000
        if elapsed_ms >= self.dwell_ms and not self._fired:
            self._fired = True
            if self.on_focus:
                self.on_focus(hwnd)

    def _reset(self, hwnd: int, x: int, y: int, now: float) -> None:
        self._hwnd = hwnd
        self._start = now
        self._anchor_x = x
        self._anchor_y = y
        self._fired = False
