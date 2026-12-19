"""Translator slot: takes camera frames, gives back caption text.

Any model (LSTM now, I3D later) only has to implement `Translator.process()`.
`TranslatorWorker` runs it in its own thread, so the video never waits for AI.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from typing import Callable

import numpy as np

from .camera import Camera

log = logging.getLogger(__name__)


class Translator:
    """Base class for every translation model."""

    name = "base"

    def process(self, image: np.ndarray) -> str | None:
        """Look at one BGR frame (not mirrored).

        Return the full caption text when it changed, or None when nothing changed.
        """
        raise NotImplementedError

    def close(self) -> None:
        """Free the model / mediapipe resources."""


class DummyTranslator(Translator):
    """Tests the whole pipeline without any AI: adds a fake word every 1.5 s."""

    name = "dummy"
    WORDS = ["hello", "this", "is", "a", "test"]

    def __init__(self) -> None:
        self._words: list[str] = []
        self._next_at = time.monotonic() + 1.5
        self._i = 0

    def process(self, image: np.ndarray) -> str | None:
        if time.monotonic() < self._next_at:
            return None
        self._next_at = time.monotonic() + 1.5
        self._words = (self._words + [self.WORDS[self._i % len(self.WORDS)]])[-6:]
        self._i += 1
        return " ".join(self._words)


def create_translator(name: str) -> Translator:
    if name == "dummy":
        return DummyTranslator()
    if name == "lstm":
        from .sign.lstm import LSTMTranslator  # imported here so "dummy" runs without TensorFlow
        return LSTMTranslator()
    raise ValueError(f"Unknown translator {name!r} (use 'lstm' or 'dummy')")


@dataclass(frozen=True)
class Caption:
    text: str = ""
    updated_at: float = 0.0  # time.monotonic() of the last change


class TranslatorWorker:
    """Feeds the newest camera frame to the translator in a background thread."""

    def __init__(self, camera: Camera, make_translator: Callable[[], Translator]):
        self._camera = camera
        self._make_translator = make_translator
        self._caption = Caption()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.ready = threading.Event()   # set once the model is loaded
        self._thread = threading.Thread(target=self._run, name="translator", daemon=True)

    @property
    def caption(self) -> Caption:
        with self._lock:
            return self._caption

    def start(self) -> "TranslatorWorker":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        # The model is loaded inside this thread, so video starts streaming
        # immediately while TensorFlow is still loading.
        try:
            translator = self._make_translator()
        except Exception:
            log.exception("Translator failed to load; video keeps running without captions")
            return
        log.info("Translator %r ready", translator.name)
        self.ready.set()

        last_id = 0
        processed = 0
        stats_at = time.monotonic()
        try:
            while not self._stop.is_set():
                frame = self._camera.wait_for_frame(last_id, timeout=0.5)
                if frame is None:
                    continue
                last_id = frame.frame_id

                try:
                    text = translator.process(frame.image)
                except Exception:
                    log.exception("Translator error on frame %d", frame.frame_id)
                    time.sleep(0.5)
                    continue

                processed += 1
                if text is not None and text != self._caption.text:
                    with self._lock:
                        self._caption = Caption(text, time.monotonic())
                    log.info("Caption: %s", text)

                now = time.monotonic()
                if now - stats_at >= 10:
                    log.info("Translator speed: %.1f frames/s", processed / (now - stats_at))
                    processed, stats_at = 0, now
        finally:
            translator.close()
