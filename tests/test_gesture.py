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
    # on_toggle is zero-arg; use lambda wrapper since list.append takes one arg
    det = GestureDetector(ok_hold_ms=100, threshold=0.04, on_toggle=lambda: toggled.append(1))
    lm = _make_landmarks(_ok_positions())

    det.update(lm)
    time.sleep(0.12)
    det.update(lm)

    assert len(toggled) == 1


def test_gesture_detector_no_toggle_before_hold():
    toggled = []
    det = GestureDetector(ok_hold_ms=200, threshold=0.04, on_toggle=lambda: toggled.append(1))
    lm = _make_landmarks(_ok_positions())

    det.update(lm)
    time.sleep(0.05)
    det.update(lm)

    assert toggled == []


def test_gesture_detector_toggle_fires_once():
    toggled = []
    det = GestureDetector(ok_hold_ms=100, threshold=0.04, on_toggle=lambda: toggled.append(1))
    lm = _make_landmarks(_ok_positions())

    det.update(lm)
    time.sleep(0.15)
    det.update(lm)
    time.sleep(0.15)
    det.update(lm)

    assert len(toggled) == 1  # only one toggle per continuous hold


def test_gesture_detector_resets_when_sign_broken():
    toggled = []
    det = GestureDetector(ok_hold_ms=100, threshold=0.04, on_toggle=lambda: toggled.append(1))
    ok_lm = _make_landmarks(_ok_positions())
    no_lm = _make_landmarks({})  # all defaults — not ok sign

    det.update(ok_lm)
    time.sleep(0.05)
    det.update(no_lm)   # breaks hold
    time.sleep(0.08)
    det.update(ok_lm)   # restarted hold, not enough time

    assert toggled == []


def test_gesture_detector_retriggers_after_sign_broken_and_reformed():
    toggled = []
    det = GestureDetector(ok_hold_ms=100, threshold=0.04, on_toggle=lambda: toggled.append(1))
    ok_lm = _make_landmarks(_ok_positions())
    no_lm = _make_landmarks({})  # all defaults — not ok sign

    # First hold — fires
    det.update(ok_lm)
    time.sleep(0.12)
    det.update(ok_lm)
    assert len(toggled) == 1

    # Break the sign
    det.update(no_lm)

    # Re-form and hold again — should fire again
    det.update(ok_lm)
    time.sleep(0.12)
    det.update(ok_lm)
    assert len(toggled) == 2
