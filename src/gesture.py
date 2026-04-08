# src/gesture.py
import time
import numpy as np
from typing import Callable, Optional, Any

# MediaPipe Hands landmark indices
_THUMB_TIP   = 4
_INDEX_TIP   = 8
_MIDDLE_TIP  = 12
_RING_TIP    = 16
_PINKY_TIP   = 20
_MIDDLE_MCP  = 9
_RING_MCP    = 13
_PINKY_MCP   = 17


def is_ok_sign(landmarks: Any, threshold: float = 0.04) -> bool:
    """Return True if landmarks represent an OK hand sign.

    Args:
        landmarks: MediaPipe NormalizedLandmarkList (or compatible mock).
        threshold: Max normalised distance between thumb and index tips.
    """
    pts = landmarks.landmark

    # Thumb-index distance
    thumb = np.array([pts[_THUMB_TIP].x, pts[_THUMB_TIP].y])
    index = np.array([pts[_INDEX_TIP].x, pts[_INDEX_TIP].y])
    if np.linalg.norm(thumb - index) > threshold:
        return False

    # Middle, ring, pinky tips must be above their MCPs (smaller y)
    for tip_idx, mcp_idx in [
        (_MIDDLE_TIP, _MIDDLE_MCP),
        (_RING_TIP,   _RING_MCP),
        (_PINKY_TIP,  _PINKY_MCP),
    ]:
        if pts[tip_idx].y >= pts[mcp_idx].y:
            return False

    return True


class GestureDetector:
    def __init__(
        self,
        ok_hold_ms: int = 1000,
        threshold: float = 0.04,
        on_toggle: Optional[Callable[[], None]] = None,
    ) -> None:
        self.ok_hold_ms = ok_hold_ms
        self.threshold = threshold
        self.on_toggle = on_toggle

        self._hold_start: Optional[float] = None
        self._fired: bool = False

    def update(self, hand_landmarks: Optional[Any]) -> None:
        """Call once per frame with the first detected hand landmarks, or None."""
        now = time.monotonic()
        ok = hand_landmarks is not None and is_ok_sign(hand_landmarks, self.threshold)

        if not ok:
            self._hold_start = None
            self._fired = False
            return

        if self._hold_start is None:
            self._hold_start = now
            return

        elapsed_ms = (now - self._hold_start) * 1000
        if elapsed_ms >= self.ok_hold_ms and not self._fired:
            self._fired = True
            if self.on_toggle:
                self.on_toggle()
