"""MediaPipe Holistic keypoints, exactly as used for training (1662 values per frame)."""
from __future__ import annotations

import cv2
import numpy as np
try:
    from mediapipe import solutions
except ImportError as exc:  # mediapipe 0.10.30+ no longer ships mp.solutions
    raise ImportError(
        "This MediaPipe version has no 'solutions' (Holistic). "
        "Install the version from Python2/requirements.txt: pip install mediapipe==0.10.21"
    ) from exc

mp_holistic = solutions.holistic


def extract_keypoints(results) -> np.ndarray:
    pose = (np.array([[p.x, p.y, p.z, p.visibility] for p in results.pose_landmarks.landmark]).flatten()
            if results.pose_landmarks else np.zeros(33 * 4))
    face = (np.array([[p.x, p.y, p.z] for p in results.face_landmarks.landmark]).flatten()
            if results.face_landmarks else np.zeros(468 * 3))
    lh = (np.array([[p.x, p.y, p.z] for p in results.left_hand_landmarks.landmark]).flatten()
          if results.left_hand_landmarks else np.zeros(21 * 3))
    rh = (np.array([[p.x, p.y, p.z] for p in results.right_hand_landmarks.landmark]).flatten()
          if results.right_hand_landmarks else np.zeros(21 * 3))
    return np.concatenate([pose, face, lh, rh])


class HolisticFeatures:
    def __init__(self, min_detection_confidence: float = 0.5, min_tracking_confidence: float = 0.5):
        self._holistic = mp_holistic.Holistic(
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def extract(self, bgr_image: np.ndarray) -> np.ndarray:
        rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self._holistic.process(rgb)
        return extract_keypoints(results)

    def close(self) -> None:
        self._holistic.close()
