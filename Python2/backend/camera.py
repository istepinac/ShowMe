"""The camera: the ONLY place in ShowMe that opens cv2.VideoCapture.

It runs in its own thread and always keeps just the newest frame.
The translator and the server both read from it, at their own speed,
so a slow model never slows down the video.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

import cv2
import numpy as np

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Frame:
    image: np.ndarray   # BGR, exactly as the camera gave it (not mirrored). Treat as read-only.
    frame_id: int       # increases by 1 for every new frame
    timestamp: float    # time.monotonic() when the frame was read


class Camera:
    def __init__(self, source: int | str = 0, width: int = 1920, height: int = 1080, fps: int = 30):
        self.source = source
        self.width = width
        self.height = height
        self.fps = fps
        self._latest: Frame | None = None
        self._cond = threading.Condition()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="camera", daemon=True)

    # --- public API ------------------------------------------------------
    def start(self) -> "Camera":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        with self._cond:
            self._cond.notify_all()
        self._thread.join(timeout=3)

    def latest(self) -> Frame | None:
        with self._cond:
            return self._latest

    def wait_for_frame(self, after_id: int, timeout: float = 1.0) -> Frame | None:
        """Block until a frame newer than `after_id` exists, then return the newest one.

        Returns None on timeout or when the camera is stopping. Frames in
        between are skipped on purpose: readers always get the newest picture.
        """
        def ready() -> bool:
            return self._stop.is_set() or (self._latest is not None and self._latest.frame_id > after_id)

        with self._cond:
            self._cond.wait_for(ready, timeout)
            frame = self._latest
        if frame is None or frame.frame_id <= after_id:
            return None
        return frame

    # --- internals -------------------------------------------------------
    def _open(self) -> cv2.VideoCapture | None:
        cap = cv2.VideoCapture(self.source)
        if not cap.isOpened():
            cap.release()
            return None
        if self._is_file:
            return cap
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, self.fps)
        return cap

    @property
    def _is_file(self) -> bool:
        return isinstance(self.source, str)

    def _publish(self, image: np.ndarray, frame_id: int) -> None:
        with self._cond:
            self._latest = Frame(image, frame_id, time.monotonic())
            self._cond.notify_all()

    def _run(self) -> None:
        frame_id = 0
        while not self._stop.is_set():
            cap = self._open()
            if cap is None:
                log.warning("Could not open camera %r, retrying in 2 s", self.source)
                self._stop.wait(2)
                continue

            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            log.info("Camera %r opened at %dx%d", self.source, w, h)

            failures = 0
            while not self._stop.is_set():
                ok, image = cap.read()
                if not ok or image is None:
                    failures += 1
                    if self._is_file and failures == 1:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # loop the test video
                        continue
                    if failures >= 30:
                        log.warning("Camera %r stopped giving frames, reopening", self.source)
                        break
                    time.sleep(0.01)
                    continue

                failures = 0
                frame_id += 1
                self._publish(image, frame_id)
                if self._is_file:
                    time.sleep(1 / self.fps)  # play files at real speed

            cap.release()
        log.info("Camera stopped")
