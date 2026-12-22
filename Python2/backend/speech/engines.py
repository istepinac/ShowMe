"""Which model turns speech into text.

    both      Parakeet writes while you talk, Whisper corrects the finished sentence (default)
    parakeet  only Parakeet: fastest, for slow computers
    whisper   only Whisper
"""
from __future__ import annotations

import logging
import threading
from typing import Callable

import numpy as np

from .. import config

log = logging.getLogger(__name__)


class LiveAndFinalEngine:
    """The fast engine works immediately; the accurate one joins when it has loaded."""

    def __init__(self, live, make_final: Callable[[], object]):
        self._live = live
        self._final = None
        self.final_loaded = threading.Event()   # set when loading ended, also when it failed
        threading.Thread(target=self._load, args=(make_final,), name="load-final-model", daemon=True).start()

    def _load(self, make_final: Callable[[], object]) -> None:
        try:
            self._final = make_final()
        except Exception:
            log.exception("The accurate model failed to load; continuing with the fast one only")
        self.final_loaded.set()

    def transcribe(self, audio: np.ndarray, final: bool) -> str:
        if final and self._final is not None:
            try:
                return self._final.transcribe(audio, final=True)
            except Exception:
                log.exception("The accurate model failed on this sentence, using the fast one")
        return self._live.transcribe(audio, final)


def create_engine(name: str = config.SPEECH_ENGINE):
    from .parakeet import ParakeetEngine
    from .whisper import WhisperEngine

    def whisper():
        return WhisperEngine(config.WHISPER_MODEL, config.SPEECH_LANGUAGE, config.WHISPER_DEVICE)

    if name == "whisper":
        return whisper()
    if name not in ("both", "parakeet"):
        raise ValueError(f"Unknown SHOWME_SPEECH_ENGINE {name!r} (use both, parakeet or whisper)")
    try:
        parakeet = ParakeetEngine(config.PARAKEET_MODEL, config.SPEECH_LANGUAGE)
    except Exception:
        if name == "parakeet":
            raise
        log.exception("Parakeet failed to load; using only Whisper")
        return whisper()
    return parakeet if name == "parakeet" else LiveAndFinalEngine(parakeet, whisper)
