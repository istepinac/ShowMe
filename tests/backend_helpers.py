"""Shared helpers for the Python2/ backend tests."""
import socket
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
PYTHON2_DIR = REPO_ROOT / "Python2"
if str(PYTHON2_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON2_DIR))

from backend.camera import Frame  # noqa: E402  (needs the path above)


class FakeCamera:
    """Stands in for backend.camera.Camera: hands out numbered frames on request."""

    def __init__(self, width=320, height=240, fps=100):
        self.width, self.height, self.interval = width, height, 1 / fps
        self.next_id = 1

    def wait_for_frame(self, after_id, timeout=1.0):
        time.sleep(self.interval)
        frame_id = max(self.next_id, after_id + 1)
        self.next_id = frame_id + 1
        image = np.full((self.height, self.width, 3), frame_id % 255, np.uint8)
        return Frame(image, frame_id, time.monotonic())


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_until(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


def write_test_video(path, frames=20, width=320, height=240, fps=30):
    """A small numbered video that cv2.VideoCapture can open instead of a webcam."""
    import cv2

    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (width, height))
    for i in range(frames):
        image = np.zeros((height, width, 3), np.uint8)
        cv2.putText(image, str(i), (20, height // 2), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 3)
        writer.write(image)
    writer.release()
    return path
