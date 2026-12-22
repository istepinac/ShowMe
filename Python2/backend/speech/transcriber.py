"""Speech to text worker: microphone -> utterances -> speech model -> caption.

Offers the same `caption` as TranslatorWorker, so VideoServer does not care
whether the text comes from signs or from speech.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from ..translator import Caption
from .microphone import SAMPLE_RATE, Microphone
from .utterances import FINAL, UtteranceSplitter

log = logging.getLogger(__name__)

STEP_S = 0.4                 # look at the audio again after this much new sound
MIN_PARTIAL_S = 1.2          # shorter speech is too little to recognise the language, so no live text yet
SLOW_PARTIAL_S = 1.5         # if live text takes longer than this, show only finished sentences


class CaptionText:
    """Finished text plus the text still being spoken, shortened to the newest `max_chars`."""

    def __init__(self, max_chars: int):
        self.max_chars = max_chars
        self._finished = ""

    def reset(self) -> None:
        self._finished = ""

    def update(self, text: str, final: bool) -> str:
        words = f"{self._finished} {text}".split()
        while len(words) > 1 and len(" ".join(words)) > self.max_chars:
            words.pop(0)
        shown = " ".join(words)
        if final:
            self._finished = shown
        return shown


class SpeechTranscriber:
    def __init__(self, microphone: Microphone, splitter: UtteranceSplitter, make_engine: Callable[[], object],
                 max_chars: int = 84, hide_after_s: float = 5.0):
        self._microphone = microphone
        self._splitter = splitter
        self._make_engine = make_engine
        self._text = CaptionText(max_chars)
        self._hide_after = hide_after_s
        self._caption = Caption()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.ready = threading.Event()   # set once the model is loaded
        self._live_text = True
        self._slow_partials = 0
        self._thread = threading.Thread(target=self._run, name="speech", daemon=True)

    @property
    def caption(self) -> Caption:
        with self._lock:
            return self._caption

    def start(self) -> "SpeechTranscriber":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        # Loaded in this thread, so the video streams while the model is still loading.
        try:
            engine = self._make_engine()
        except Exception:
            log.exception("The speech model failed to load; video keeps running without captions")
            return
        log.info("Speech to text ready")
        self.ready.set()

        new_samples = 0
        try:
            while not self._stop.is_set():
                audio = self._microphone.read()
                if audio is None:
                    continue
                self._splitter.add(audio)
                new_samples += len(audio)
                if new_samples < STEP_S * SAMPLE_RATE:
                    continue
                new_samples = 0
                try:
                    self._step(engine)
                except Exception:
                    log.exception("Speech to text error")
                    self._stop.wait(0.5)
        finally:
            self._microphone.close()

    def _step(self, engine) -> None:
        piece = self._splitter.next()
        if piece is None:
            return
        kind, audio = piece
        final = kind == FINAL
        if not final and (not self._live_text or len(audio) < MIN_PARTIAL_S * SAMPLE_RATE):
            return

        started = time.monotonic()
        text = engine.transcribe(audio, final=final)
        took = time.monotonic() - started
        if final:
            log.info("Speech (%.1f s of audio in %.1f s): %s", len(audio) / SAMPLE_RATE, took, text)
            if took <= SLOW_PARTIAL_S:
                self._live_text = True   # it was slow only because that piece was long; try again
        else:
            self._watch_speed(took)
        if text:
            self._show(text, final)

    def _watch_speed(self, took: float) -> None:
        self._slow_partials = self._slow_partials + 1 if took > SLOW_PARTIAL_S else 0
        if self._slow_partials >= 2:
            self._live_text = False
            log.warning("Live text is too slow right now (%.1f s per update), waiting for the end of the "
                        "sentence. SHOWME_SPEECH_ENGINE=parakeet is the fastest choice.", took)

    def _show(self, text: str, final: bool) -> None:
        now = time.monotonic()
        if now - self._caption.updated_at > self._hide_after:
            self._text.reset()     # the old caption has already disappeared, start a new one
        shown = self._text.update(text, final)
        if shown != self._caption.text or now - self._caption.updated_at > self._hide_after:
            with self._lock:
                self._caption = Caption(shown, now)


def create_transcriber(microphone_device: int | str | None = None) -> SpeechTranscriber:
    from .. import config
    from .engines import create_engine
    from .utterances import silero_detector

    return SpeechTranscriber(
        Microphone(microphone_device),
        UtteranceSplitter(silero_detector, config.SPEECH_END_SILENCE_S, config.SPEECH_MAX_UTTERANCE_S),
        create_engine,
        max_chars=config.SPEECH_MAX_CHARS,
        hide_after_s=config.CAPTION_HIDE_AFTER_S,
    )
