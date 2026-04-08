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


def test_reload_enables_estimation(tmp_path):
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

    # Start uncalibrated
    estimator = GazeEstimator(calibration_file=cal_path)
    assert estimator.estimate(_make_face_landmarks(0.5, 0.5)) is None

    # Write calibration and reload
    _write_calibration(cal_path, iris_pts, screen_pts)
    estimator.reload(cal_path)
    result = estimator.estimate(_make_face_landmarks(0.5, 0.5))
    assert result is not None


def test_malformed_calibration_file_leaves_uncalibrated(tmp_path):
    cal_path = str(tmp_path / "bad.json")
    with open(cal_path, "w") as f:
        f.write("not valid json {{{")

    estimator = GazeEstimator(calibration_file=cal_path)
    assert estimator.estimate(_make_face_landmarks(0.5, 0.5)) is None
