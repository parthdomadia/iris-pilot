# iris-pilot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Windows tray utility that auto-focuses whichever window the user gazes at (webcam-based, 400ms dwell) and toggles on/off with an OK hand sign.

**Architecture:** Single Python process — OpenCV grabs frames at 30fps, MediaPipe runs Face Mesh (gaze) and Hands (gesture) on each frame, a dwell timer fires Win32 focus events when gaze stabilises on a window, pystray manages the tray icon. All inference is local/CPU, no network calls.

**Tech Stack:** Python 3.11+, mediapipe ≥ 0.10, opencv-python ≥ 4.9, pywin32 ≥ 306, pystray, Pillow, numpy, tomllib (stdlib)

---

## File Map

| File | Responsibility |
|---|---|
| `main.py` | Entry point — wires all components, starts frame loop |
| `config.toml` | User-editable settings (dwell_ms, dead_zone_px, etc.) |
| `src/__init__.py` | Empty |
| `src/capture.py` | OpenCV webcam frame acquisition |
| `src/gaze.py` | MediaPipe Face Mesh → iris landmark → screen XY via homography |
| `src/gesture.py` | MediaPipe Hands → OK sign detection + hold timer |
| `src/calibration.py` | 9-point fullscreen calibration wizard, writes calibration.json |
| `src/window_resolver.py` | Win32 WindowFromPoint → top-level HWND + exclusion filter |
| `src/dwell_timer.py` | Dwell state machine — fires focus event after threshold |
| `src/focus_controller.py` | Win32 AttachThreadInput + SetFocus |
| `src/tray.py` | pystray icon, menu, active/paused state |
| `tests/test_dwell_timer.py` | Unit tests for dwell logic |
| `tests/test_gesture.py` | Unit tests for OK sign detection |
| `tests/test_gaze.py` | Unit tests for homography mapping |
| `tests/test_window_resolver.py` | Unit tests for HWND filtering |
| `requirements.txt` | Pinned dependencies |

---

## Task 1: Project Scaffold

**Files:**
- Create: `requirements.txt`
- Create: `config.toml`
- Create: `src/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Write requirements.txt**

```
mediapipe>=0.10.0
opencv-python>=4.9.0
pywin32>=306
pystray>=0.19.0
Pillow>=10.0.0
numpy>=1.26.0
pytest>=8.0.0
```

- [ ] **Step 2: Write config.toml**

```toml
[gaze]
dwell_ms = 400
dead_zone_px = 50
webcam_index = 0

[gesture]
ok_hold_ms = 1000
ok_threshold = 0.04

[app]
start_paused = false
calibration_file = "calibration.json"

[excluded_windows]
titles = ["Task Manager", "iris-pilot"]
```

- [ ] **Step 3: Create src/__init__.py and tests/__init__.py**

Both files are empty. Create them so Python treats the directories as packages.

- [ ] **Step 4: Write tests/conftest.py**

```python
# tests/conftest.py
# Shared fixtures live here as needed — empty for now.
```

- [ ] **Step 5: Install dependencies**

```bash
cd c:/Users/parth/code_master/iris-pilot
pip install -r requirements.txt
```

Expected: all packages install without error.

- [ ] **Step 6: Commit**

```bash
git init
git add requirements.txt config.toml src/__init__.py tests/__init__.py tests/conftest.py
git commit -m "chore: project scaffold"
```

---

## Task 2: Dwell Timer

**Files:**
- Create: `src/dwell_timer.py`
- Create: `tests/test_dwell_timer.py`

The dwell timer tracks which window the gaze is currently on. When gaze stays on the same window for `dwell_ms` milliseconds, it fires a focus callback. It resets when the window changes or when gaze moves more than `dead_zone_px` pixels (prevents border jitter between two windows from triggering focus).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_dwell_timer.py
import time
import pytest
from src.dwell_timer import DwellTimer


def test_no_fire_before_dwell():
    fired = []
    t = DwellTimer(dwell_ms=200, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.05)
    t.update(hwnd=1, x=100, y=100)
    assert fired == []


def test_fires_after_dwell():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.15)
    t.update(hwnd=1, x=100, y=100)
    assert fired == [1]


def test_fires_only_once_per_window():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.15)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.15)
    t.update(hwnd=1, x=100, y=100)
    assert fired == [1]


def test_resets_on_window_change():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.15)
    t.update(hwnd=2, x=200, y=200)  # window changed — reset
    time.sleep(0.05)
    t.update(hwnd=2, x=200, y=200)
    assert fired == []  # not enough dwell on window 2 yet


def test_small_movement_does_not_reset():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.06)
    t.update(hwnd=1, x=110, y=105)  # 14px move — within dead zone
    time.sleep(0.06)
    t.update(hwnd=1, x=110, y=105)
    assert fired == [1]


def test_large_movement_resets_dwell():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.06)
    t.update(hwnd=1, x=200, y=100)  # 100px move — outside dead zone
    time.sleep(0.06)
    t.update(hwnd=1, x=200, y=100)
    assert fired == []  # timer was reset, not enough dwell


def test_hwnd_zero_never_fires():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=0, x=0, y=0)
    time.sleep(0.15)
    t.update(hwnd=0, x=0, y=0)
    assert fired == []
```

- [ ] **Step 2: Run tests to confirm they all fail**

```bash
pytest tests/test_dwell_timer.py -v
```

Expected: `ModuleNotFoundError: No module named 'src.dwell_timer'`

- [ ] **Step 3: Implement DwellTimer**

```python
# src/dwell_timer.py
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
```

- [ ] **Step 4: Run tests to confirm they all pass**

```bash
pytest tests/test_dwell_timer.py -v
```

Expected: 7 tests PASSED.

- [ ] **Step 5: Commit**

```bash
git add src/dwell_timer.py tests/test_dwell_timer.py
git commit -m "feat: dwell timer with dead-zone and single-fire logic"
```

---

## Task 3: Gesture Detector (OK Sign)

**Files:**
- Create: `src/gesture.py`
- Create: `tests/test_gesture.py`

Detects the OK sign from MediaPipe Hands landmarks. Landmark indices: thumb tip=4, index tip=8, middle tip=12, ring tip=16, pinky tip=20, middle MCP=9, ring MCP=13, pinky MCP=17. OK sign = thumb-index distance < threshold AND middle/ring/pinky tips above their MCP joints (smaller y in image coords). Also tracks a hold timer — fires toggle after `ok_hold_ms`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_gesture.py
import time
import pytest
from unittest.mock import MagicMock
from src.gesture import is_ok_sign, GestureDetector


def _make_landmarks(positions: dict[int, tuple[float, float]]) -> MagicMock:
    """Build a mock MediaPipe NormalizedLandmarkList from {index: (x, y)}."""
    landmark_list = MagicMock()
    landmarks = []
    for i in range(21):
        lm = MagicMock()
        x, y = positions.get(i, (0.5, 0.5))
        lm.x = x
        lm.y = y
        landmarks.append(lm)
    landmark_list.landmark = landmarks
    return landmark_list


def _ok_positions() -> dict[int, tuple[float, float]]:
    """Positions that form a clear OK sign."""
    return {
        4: (0.50, 0.50),   # thumb tip
        8: (0.51, 0.50),   # index tip — very close to thumb
        # Extended fingers: tips above (lower y value) their MCPs
        9:  (0.60, 0.60),  # middle MCP
        12: (0.60, 0.40),  # middle tip — above MCP
        13: (0.65, 0.62),  # ring MCP
        16: (0.65, 0.42),  # ring tip — above MCP
        17: (0.70, 0.64),  # pinky MCP
        20: (0.70, 0.44),  # pinky tip — above MCP
    }


def test_ok_sign_detected():
    lm = _make_landmarks(_ok_positions())
    assert is_ok_sign(lm, threshold=0.04) is True


def test_ok_sign_not_detected_fingers_closed():
    pos = _ok_positions()
    # Close middle finger (tip below MCP)
    pos[12] = (0.60, 0.80)
    lm = _make_landmarks(pos)
    assert is_ok_sign(lm, threshold=0.04) is False


def test_ok_sign_not_detected_thumb_far():
    pos = _ok_positions()
    pos[4] = (0.30, 0.50)  # thumb far from index
    lm = _make_landmarks(pos)
    assert is_ok_sign(lm, threshold=0.04) is False


def test_gesture_detector_toggle_after_hold():
    toggled = []
    det = GestureDetector(ok_hold_ms=100, threshold=0.04, on_toggle=toggled.append)
    lm = _make_landmarks(_ok_positions())

    det.update(lm)
    time.sleep(0.12)
    det.update(lm)

    assert len(toggled) == 1


def test_gesture_detector_no_toggle_before_hold():
    toggled = []
    det = GestureDetector(ok_hold_ms=200, threshold=0.04, on_toggle=toggled.append)
    lm = _make_landmarks(_ok_positions())

    det.update(lm)
    time.sleep(0.05)
    det.update(lm)

    assert toggled == []


def test_gesture_detector_toggle_fires_once():
    toggled = []
    det = GestureDetector(ok_hold_ms=100, threshold=0.04, on_toggle=toggled.append)
    lm = _make_landmarks(_ok_positions())

    det.update(lm)
    time.sleep(0.15)
    det.update(lm)
    time.sleep(0.15)
    det.update(lm)

    assert len(toggled) == 1  # only one toggle per continuous hold


def test_gesture_detector_resets_when_sign_broken():
    toggled = []
    det = GestureDetector(ok_hold_ms=100, threshold=0.04, on_toggle=toggled.append)
    ok_lm = _make_landmarks(_ok_positions())
    no_lm = _make_landmarks({})  # all defaults — not ok sign

    det.update(ok_lm)
    time.sleep(0.05)
    det.update(no_lm)   # breaks hold
    time.sleep(0.08)
    det.update(ok_lm)   # restarted hold, not enough time

    assert toggled == []
```

- [ ] **Step 2: Run tests to confirm they all fail**

```bash
pytest tests/test_gesture.py -v
```

Expected: `ModuleNotFoundError: No module named 'src.gesture'`

- [ ] **Step 3: Implement gesture.py**

```python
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
```

- [ ] **Step 4: Run tests to confirm they all pass**

```bash
pytest tests/test_gesture.py -v
```

Expected: 7 tests PASSED.

- [ ] **Step 5: Commit**

```bash
git add src/gesture.py tests/test_gesture.py
git commit -m "feat: OK sign gesture detector with hold timer"
```

---

## Task 4: Gaze Estimator

**Files:**
- Create: `src/gaze.py`
- Create: `tests/test_gaze.py`

Takes MediaPipe Face Mesh landmarks, extracts the left iris center (landmark 468), and maps it to screen coordinates via a pre-computed OpenCV homography. If no calibration is loaded, returns `None`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_gaze.py
import json
import numpy as np
import pytest
import tempfile
import os
from unittest.mock import MagicMock
from src.gaze import GazeEstimator


def _make_face_landmarks(iris_x: float, iris_y: float) -> MagicMock:
    """Mock Face Mesh result with iris center at (iris_x, iris_y)."""
    face = MagicMock()
    landmarks = [MagicMock() for _ in range(478)]
    landmarks[468].x = iris_x
    landmarks[468].y = iris_y
    face.landmark = landmarks
    return face


def _write_calibration(path: str, iris_pts: list, screen_pts: list) -> None:
    with open(path, "w") as f:
        json.dump({"iris_points": iris_pts, "screen_points": screen_pts}, f)


def test_returns_none_without_calibration(tmp_path):
    estimator = GazeEstimator(calibration_file=str(tmp_path / "missing.json"))
    face = _make_face_landmarks(0.5, 0.5)
    assert estimator.estimate(face) is None


def test_maps_known_point_accurately(tmp_path):
    # Build a trivial calibration: identity-like mapping from 9 points
    # iris space [0..1] x [0..1] → screen space [0..1920] x [0..1080]
    iris_pts = [
        [0.1, 0.1], [0.5, 0.1], [0.9, 0.1],
        [0.1, 0.5], [0.5, 0.5], [0.9, 0.5],
        [0.1, 0.9], [0.5, 0.9], [0.9, 0.9],
    ]
    screen_pts = [
        [192, 108],  [960, 108],  [1728, 108],
        [192, 540],  [960, 540],  [1728, 540],
        [192, 972],  [960, 972],  [1728, 972],
    ]
    cal_path = str(tmp_path / "calibration.json")
    _write_calibration(cal_path, iris_pts, screen_pts)

    estimator = GazeEstimator(calibration_file=cal_path)
    face = _make_face_landmarks(0.5, 0.5)  # center point
    x, y = estimator.estimate(face)

    assert abs(x - 960) < 5
    assert abs(y - 540) < 5


def test_returns_int_coordinates(tmp_path):
    iris_pts = [
        [0.1, 0.1], [0.5, 0.1], [0.9, 0.1],
        [0.1, 0.5], [0.5, 0.5], [0.9, 0.5],
        [0.1, 0.9], [0.5, 0.9], [0.9, 0.9],
    ]
    screen_pts = [
        [192, 108],  [960, 108],  [1728, 108],
        [192, 540],  [960, 540],  [1728, 540],
        [192, 972],  [960, 972],  [1728, 972],
    ]
    cal_path = str(tmp_path / "calibration.json")
    _write_calibration(cal_path, iris_pts, screen_pts)

    estimator = GazeEstimator(calibration_file=cal_path)
    result = estimator.estimate(_make_face_landmarks(0.3, 0.7))
    assert isinstance(result[0], int)
    assert isinstance(result[1], int)
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_gaze.py -v
```

Expected: `ModuleNotFoundError: No module named 'src.gaze'`

- [ ] **Step 3: Implement gaze.py**

```python
# src/gaze.py
import json
from pathlib import Path
from typing import Optional, Any

import cv2
import numpy as np

# MediaPipe Face Mesh landmark index for left iris center
_LEFT_IRIS_CENTER = 468


class GazeEstimator:
    def __init__(self, calibration_file: str = "calibration.json") -> None:
        self._homography: Optional[np.ndarray] = None
        cal_path = Path(calibration_file)
        if cal_path.exists():
            self._load(cal_path)

    def _load(self, path: Path) -> None:
        with open(path) as f:
            data = json.load(f)
        src = np.array(data["iris_points"], dtype=np.float32)
        dst = np.array(data["screen_points"], dtype=np.float32)
        self._homography, _ = cv2.findHomography(src, dst, cv2.RANSAC)

    def reload(self, calibration_file: str) -> None:
        """Reload calibration from disk (called after calibration wizard)."""
        self._homography = None
        path = Path(calibration_file)
        if path.exists():
            self._load(path)

    def estimate(self, face_landmarks: Any) -> Optional[tuple[int, int]]:
        """Map iris center landmark to virtual screen coordinates.

        Returns (x, y) in Windows virtual screen space, or None if not calibrated.
        """
        if self._homography is None:
            return None

        lm = face_landmarks.landmark[_LEFT_IRIS_CENTER]
        pt = np.array([[[lm.x, lm.y]]], dtype=np.float32)
        out = cv2.perspectiveTransform(pt, self._homography)
        x, y = out[0][0]
        return int(x), int(y)
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
pytest tests/test_gaze.py -v
```

Expected: 3 tests PASSED.

- [ ] **Step 5: Commit**

```bash
git add src/gaze.py tests/test_gaze.py
git commit -m "feat: gaze estimator with homography calibration mapping"
```

---

## Task 5: Window Resolver

**Files:**
- Create: `src/window_resolver.py`
- Create: `tests/test_window_resolver.py`

Wraps Win32 `WindowFromPoint` + `GetAncestor` to find the top-level window at a screen coordinate. Filters out HWND=0, the desktop, the taskbar, and any window whose title matches the exclusion list.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_window_resolver.py
from unittest.mock import patch, MagicMock
from src.window_resolver import WindowResolver


def test_returns_zero_for_desktop(monkeypatch):
    resolver = WindowResolver(excluded_titles=["Task Manager"])

    # Simulate WindowFromPoint returning HWND=1 but GetWindowText returns "Program Manager"
    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=1), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=1), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value="Program Manager"):
        assert resolver.resolve(100, 100) == 0


def test_returns_zero_for_taskbar(monkeypatch):
    resolver = WindowResolver(excluded_titles=[])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=2), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=2), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value=""):
        # Taskbar has empty title — treat as excluded
        # The real check is class name "Shell_TrayWnd" but we test title="" → 0
        assert resolver.resolve(100, 100) == 0


def test_returns_zero_for_null_hwnd():
    resolver = WindowResolver(excluded_titles=[])
    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=0):
        assert resolver.resolve(100, 100) == 0


def test_returns_hwnd_for_normal_window():
    resolver = WindowResolver(excluded_titles=["Task Manager"])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=42), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=42), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value="Visual Studio Code"):
        assert resolver.resolve(500, 300) == 42


def test_excludes_title_match():
    resolver = WindowResolver(excluded_titles=["Task Manager"])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=99), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=99), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value="Windows Task Manager"):
        assert resolver.resolve(500, 300) == 0  # "task manager" partial match


def test_exclusion_is_case_insensitive():
    resolver = WindowResolver(excluded_titles=["task manager"])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=99), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=99), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value="TASK MANAGER"):
        assert resolver.resolve(500, 300) == 0
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_window_resolver.py -v
```

Expected: `ModuleNotFoundError: No module named 'src.window_resolver'`

- [ ] **Step 3: Implement window_resolver.py**

```python
# src/window_resolver.py
from typing import List

import win32con
import win32gui

# Windows desktop window title
_DESKTOP_TITLES = {"program manager", ""}


class WindowResolver:
    def __init__(self, excluded_titles: List[str]) -> None:
        self._excluded = [t.lower() for t in excluded_titles]

    def resolve(self, x: int, y: int) -> int:
        """Return top-level HWND at virtual screen coordinate (x, y), or 0 if excluded."""
        hwnd = win32gui.WindowFromPoint((x, y))
        if not hwnd:
            return 0

        # Walk up to top-level window
        hwnd = win32gui.GetAncestor(hwnd, win32con.GA_ROOT)
        if not hwnd:
            return 0

        title = win32gui.GetWindowText(hwnd).lower()

        if title in _DESKTOP_TITLES:
            return 0

        for excluded in self._excluded:
            if excluded in title:
                return 0

        return hwnd
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_window_resolver.py -v
```

Expected: 6 tests PASSED.

- [ ] **Step 5: Commit**

```bash
git add src/window_resolver.py tests/test_window_resolver.py
git commit -m "feat: window resolver with exclusion filter"
```

---

## Task 6: Focus Controller

**Files:**
- Create: `src/focus_controller.py`

Gives keyboard focus to a window by HWND without raising it. Uses the `AttachThreadInput` trick required to bypass Windows' focus-steal protection. No unit tests — Win32 calls can't be meaningfully mocked at the level of actual window focus behaviour. Verified manually in Task 10.

- [ ] **Step 1: Implement focus_controller.py**

```python
# src/focus_controller.py
import ctypes
import win32api
import win32con
import win32gui


def set_focus(hwnd: int) -> bool:
    """Give keyboard focus to hwnd without changing Z-order.

    Uses AttachThreadInput to bypass Windows focus-steal protection.
    Returns True on success.
    """
    if not hwnd:
        return False

    try:
        foreground_hwnd = win32gui.GetForegroundWindow()
        if foreground_hwnd == hwnd:
            return True  # already focused

        current_tid = win32api.GetCurrentThreadId()
        foreground_tid = win32api.GetWindowThreadProcessId(foreground_hwnd)[0]
        target_tid = win32api.GetWindowThreadProcessId(hwnd)[0]

        attached_fg = False
        attached_tgt = False

        try:
            if foreground_tid and foreground_tid != current_tid:
                ctypes.windll.user32.AttachThreadInput(current_tid, foreground_tid, True)
                attached_fg = True

            if target_tid and target_tid != current_tid and target_tid != foreground_tid:
                ctypes.windll.user32.AttachThreadInput(current_tid, target_tid, True)
                attached_tgt = True

            ctypes.windll.user32.SetFocus(hwnd)
            return True

        finally:
            if attached_fg:
                ctypes.windll.user32.AttachThreadInput(current_tid, foreground_tid, False)
            if attached_tgt:
                ctypes.windll.user32.AttachThreadInput(current_tid, target_tid, False)

    except Exception:
        return False
```

- [ ] **Step 2: Commit**

```bash
git add src/focus_controller.py
git commit -m "feat: win32 focus controller using AttachThreadInput"
```

---

## Task 7: Webcam Capture

**Files:**
- Create: `src/capture.py`

Manages the OpenCV VideoCapture lifecycle. Yields frames as numpy arrays. Designed to be run in a background thread.

- [ ] **Step 1: Implement capture.py**

```python
# src/capture.py
from typing import Generator, Optional
import cv2
import numpy as np


class WebcamCapture:
    def __init__(self, device_index: int = 0) -> None:
        self._index = device_index
        self._cap: Optional[cv2.VideoCapture] = None

    def open(self) -> None:
        self._cap = cv2.VideoCapture(self._index)
        if not self._cap.isOpened():
            raise RuntimeError(f"Cannot open webcam at index {self._index}")
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self._cap.set(cv2.CAP_PROP_FPS, 30)

    def read(self) -> Optional[np.ndarray]:
        """Read one frame. Returns None on failure."""
        if self._cap is None:
            return None
        ok, frame = self._cap.read()
        return frame if ok else None

    def release(self) -> None:
        if self._cap:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> "WebcamCapture":
        self.open()
        return self

    def __exit__(self, *_) -> None:
        self.release()
```

- [ ] **Step 2: Commit**

```bash
git add src/capture.py
git commit -m "feat: webcam capture wrapper"
```

---

## Task 8: Calibration Wizard

**Files:**
- Create: `src/calibration.py`

Displays a fullscreen dark overlay using OpenCV. Shows 9 calibration dots in sequence across the full virtual desktop. Records the iris landmark position when the user gazes at each dot for 1.5s. Writes `calibration.json`.

- [ ] **Step 1: Implement calibration.py**

```python
# src/calibration.py
import json
import time
from pathlib import Path
from typing import Optional, Any

import cv2
import mediapipe as mp
import numpy as np


# 9 relative calibration points as fractions of virtual screen size
_CAL_POINTS = [
    (0.1, 0.1), (0.5, 0.1), (0.9, 0.1),
    (0.1, 0.5), (0.5, 0.5), (0.9, 0.5),
    (0.1, 0.9), (0.5, 0.9), (0.9, 0.9),
]
_DWELL_SEC = 1.5
_LEFT_IRIS = 468


def run_calibration(
    cap,
    screen_width: int,
    screen_height: int,
    output_path: str = "calibration.json",
) -> None:
    """Run the 9-point calibration wizard.

    Args:
        cap: An open WebcamCapture instance.
        screen_width: Virtual screen width in pixels.
        screen_height: Virtual screen height in pixels.
        output_path: Where to write calibration.json.
    """
    mp_face = mp.solutions.face_mesh
    face_mesh = mp_face.FaceMesh(
        refine_landmarks=True,
        max_num_faces=1,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    iris_pts = []
    screen_pts = []

    overlay = np.zeros((screen_height, screen_width, 3), dtype=np.uint8)
    cv2.namedWindow("iris-pilot calibration", cv2.WND_PROP_FULLSCREEN)
    cv2.setWindowProperty(
        "iris-pilot calibration",
        cv2.WND_PROP_FULLSCREEN,
        cv2.WINDOW_FULLSCREEN,
    )

    try:
        for rel_x, rel_y in _CAL_POINTS:
            sx = int(rel_x * screen_width)
            sy = int(rel_y * screen_height)

            dot_start: Optional[float] = None
            collected_iris: list[tuple[float, float]] = []

            while True:
                frame = cap.read()
                if frame is None:
                    continue

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = face_mesh.process(rgb)

                display = overlay.copy()
                cv2.circle(display, (sx, sy), 20, (255, 255, 255), -1)

                if results.multi_face_landmarks:
                    lm = results.multi_face_landmarks[0].landmark[_LEFT_IRIS]
                    iris_x, iris_y = lm.x, lm.y

                    if dot_start is None:
                        dot_start = time.monotonic()

                    elapsed = time.monotonic() - dot_start
                    collected_iris.append((iris_x, iris_y))

                    # Progress arc
                    progress = min(elapsed / _DWELL_SEC, 1.0)
                    angle = int(progress * 360)
                    cv2.ellipse(display, (sx, sy), (30, 30), -90, 0, angle, (0, 200, 100), 4)

                    if elapsed >= _DWELL_SEC:
                        avg = np.mean(collected_iris, axis=0)
                        iris_pts.append(avg.tolist())
                        screen_pts.append([sx, sy])
                        # Flash dot green
                        cv2.circle(display, (sx, sy), 20, (0, 255, 0), -1)
                        cv2.imshow("iris-pilot calibration", display)
                        cv2.waitKey(300)
                        break
                else:
                    dot_start = None
                    collected_iris.clear()

                cv2.imshow("iris-pilot calibration", display)
                if cv2.waitKey(1) == 27:  # ESC cancels
                    return

    finally:
        cv2.destroyWindow("iris-pilot calibration")
        face_mesh.close()

    with open(output_path, "w") as f:
        json.dump({"iris_points": iris_pts, "screen_points": screen_pts}, f, indent=2)
```

- [ ] **Step 2: Commit**

```bash
git add src/calibration.py
git commit -m "feat: 9-point calibration wizard with progress arc"
```

---

## Task 9: System Tray

**Files:**
- Create: `src/tray.py`
- Create: `assets/icon_active.png`
- Create: `assets/icon_paused.png`

pystray tray icon. Green = active, grey = paused. Menu: Calibrate / Settings / Quit. Left-click toggles state. Runs in its own thread.

- [ ] **Step 1: Generate tray icons programmatically**

```python
# Run this once to generate the icon files — paste into a Python shell
from PIL import Image, ImageDraw

def make_icon(color: tuple, path: str) -> None:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([8, 8, 56, 56], fill=color)
    # Pupil
    draw.ellipse([22, 22, 42, 42], fill=(0, 0, 0, 200))
    img.save(path)

make_icon((40, 200, 80, 255),  "assets/icon_active.png")
make_icon((130, 130, 130, 255), "assets/icon_paused.png")
```

Run that in a Python shell from `c:/Users/parth/code_master/iris-pilot/`.

- [ ] **Step 2: Implement tray.py**

```python
# src/tray.py
import threading
from typing import Callable, Optional

import pystray
from PIL import Image


class TrayApp:
    def __init__(
        self,
        on_calibrate: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._on_calibrate = on_calibrate
        self._on_quit = on_quit
        self._active = True
        self._icon: Optional[pystray.Icon] = None
        self._toggle_cb: Optional[Callable[[], None]] = None

    def set_toggle_callback(self, cb: Callable[[], None]) -> None:
        self._toggle_cb = cb

    def _icon_image(self) -> Image.Image:
        path = "assets/icon_active.png" if self._active else "assets/icon_paused.png"
        return Image.open(path)

    def _build_menu(self) -> pystray.Menu:
        return pystray.Menu(
            pystray.MenuItem(
                lambda _: "Pause" if self._active else "Resume",
                lambda: self._toggle(),
                default=True,
            ),
            pystray.MenuItem("Calibrate", lambda: self._on_calibrate()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda: self._quit()),
        )

    def _toggle(self) -> None:
        self._active = not self._active
        if self._icon:
            self._icon.icon = self._icon_image()
            tooltip = "iris-pilot — active" if self._active else "iris-pilot — paused"
            self._icon.title = tooltip
        if self._toggle_cb:
            self._toggle_cb()

    def set_active(self, active: bool) -> None:
        """Called from gesture detector to sync tray state."""
        if self._active != active:
            self._active = active
            if self._icon:
                self._icon.icon = self._icon_image()

    def _quit(self) -> None:
        if self._icon:
            self._icon.stop()
        self._on_quit()

    def run(self) -> None:
        """Block and run the tray icon (call in main thread or dedicated thread)."""
        self._icon = pystray.Icon(
            name="iris-pilot",
            icon=self._icon_image(),
            title="iris-pilot — active",
            menu=self._build_menu(),
        )
        self._icon.run()
```

- [ ] **Step 3: Commit**

```bash
git add src/tray.py assets/icon_active.png assets/icon_paused.png
git commit -m "feat: system tray with active/paused icons and menu"
```

---

## Task 10: Main Integration

**Files:**
- Create: `main.py`

Wires all components. Frame loop runs on the main thread. Tray runs in a daemon thread. Gesture detector toggles `is_active` flag, which gates focus events.

- [ ] **Step 1: Implement main.py**

```python
# main.py
import sys
import threading
import time
import tomllib
from pathlib import Path

import ctypes
import mediapipe as mp
import win32api

from src.capture import WebcamCapture
from src.calibration import run_calibration
from src.dwell_timer import DwellTimer
from src.focus_controller import set_focus
from src.gaze import GazeEstimator
from src.gesture import GestureDetector
from src.tray import TrayApp
from src.window_resolver import WindowResolver


def load_config(path: str = "config.toml") -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def get_virtual_screen_size() -> tuple[int, int]:
    user32 = ctypes.windll.user32
    w = user32.GetSystemMetrics(78)   # SM_CXVIRTUALSCREEN
    h = user32.GetSystemMetrics(79)   # SM_CYVIRTUALSCREEN
    return w, h


def main() -> None:
    cfg = load_config()

    screen_w, screen_h = get_virtual_screen_size()
    cal_file = cfg["app"]["calibration_file"]

    gaze_estimator = GazeEstimator(calibration_file=cal_file)
    window_resolver = WindowResolver(
        excluded_titles=cfg["excluded_windows"]["titles"]
    )
    dwell_timer = DwellTimer(
        dwell_ms=cfg["gaze"]["dwell_ms"],
        dead_zone_px=cfg["gaze"]["dead_zone_px"],
    )

    is_active = not cfg["app"]["start_paused"]

    def on_focus(hwnd: int) -> None:
        if is_active:
            set_focus(hwnd)

    dwell_timer.on_focus = on_focus

    def on_toggle() -> None:
        nonlocal is_active
        is_active = not is_active
        tray.set_active(is_active)

    gesture_detector = GestureDetector(
        ok_hold_ms=cfg["gesture"]["ok_hold_ms"],
        threshold=cfg["gesture"]["ok_threshold"],
        on_toggle=on_toggle,
    )

    def on_calibrate() -> None:
        with WebcamCapture(cfg["gaze"]["webcam_index"]) as cap:
            run_calibration(cap, screen_w, screen_h, output_path=cal_file)
        gaze_estimator.reload(cal_file)

    def on_quit() -> None:
        sys.exit(0)

    tray = TrayApp(on_calibrate=on_calibrate, on_quit=on_quit)

    # Prompt calibration on first run
    if not Path(cal_file).exists():
        threading.Thread(target=on_calibrate, daemon=True).start()

    # MediaPipe setup
    mp_face = mp.solutions.face_mesh
    mp_hands = mp.solutions.hands

    face_mesh = mp_face.FaceMesh(
        refine_landmarks=True,
        max_num_faces=1,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    hands = mp_hands.Hands(
        max_num_hands=1,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.5,
    )

    def frame_loop() -> None:
        with WebcamCapture(cfg["gaze"]["webcam_index"]) as cap:
            import cv2
            while True:
                frame = cap.read()
                if frame is None:
                    time.sleep(0.01)
                    continue

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False

                face_results = face_mesh.process(rgb)
                hand_results = hands.process(rgb)

                # Gesture detection (always active, even when paused — needed to resume)
                hand_lm = None
                if hand_results.multi_hand_landmarks:
                    hand_lm = hand_results.multi_hand_landmarks[0]
                gesture_detector.update(hand_lm)

                # Gaze + focus (only when active)
                if is_active and face_results.multi_face_landmarks:
                    face_lm = face_results.multi_face_landmarks[0]
                    coord = gaze_estimator.estimate(face_lm)
                    if coord:
                        x, y = coord
                        hwnd = window_resolver.resolve(x, y)
                        dwell_timer.update(hwnd, x, y)

    # Frame loop in background thread, tray blocks main thread
    threading.Thread(target=frame_loop, daemon=True).start()
    tray.run()  # blocks


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run the full test suite**

```bash
pytest tests/ -v
```

Expected: All tests PASS (dwell_timer, gesture, gaze, window_resolver suites).

- [ ] **Step 3: Launch the app**

```bash
python main.py
```

Expected: Tray icon appears. If no `calibration.json` exists, calibration wizard launches automatically.

- [ ] **Step 4: Manual verification**

1. Complete calibration (or run Calibrate from tray if already calibrated)
2. Open 3 windows side by side (e.g., browser, Notepad, terminal)
3. Look at Notepad for ~500ms → it receives keyboard focus (you can type without clicking)
4. Look at browser → browser receives keyboard focus
5. Make OK sign toward webcam, hold 1 second → tray icon turns grey, focus stops switching
6. OK sign again → tray icon turns green, focus switching resumes

- [ ] **Step 5: Commit**

```bash
git add main.py
git commit -m "feat: main integration — frame loop + tray wiring"
```

---

## Verification Checklist

- [ ] `pytest tests/ -v` — all tests green
- [ ] `python main.py` — tray icon appears without error
- [ ] Calibration wizard completes and writes `calibration.json`
- [ ] Gazing at a window for 400ms gives it keyboard focus without raising it
- [ ] Gaze within same window does not repeatedly re-fire focus
- [ ] OK sign held 1s toggles active state (icon changes colour)
- [ ] Second OK sign restores active state
- [ ] Taskbar / desktop never gets focus
- [ ] Windows in `excluded_windows.titles` are never focused
- [ ] `config.toml` edits take effect without restart (hot-reload via mtime check — optional stretch)
