# src/gaze.py
import json
import logging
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
        try:
            with open(path) as f:
                data = json.load(f)
            src = np.array(data["iris_points"], dtype=np.float32)
            dst = np.array(data["screen_points"], dtype=np.float32)
            h, _ = cv2.findHomography(src, dst, cv2.RANSAC)
            if h is None:
                raise ValueError("findHomography returned None — calibration data may be degenerate")
            self._homography = h
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logging.warning("GazeEstimator: ignoring bad calibration file %s: %s", path, exc)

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
