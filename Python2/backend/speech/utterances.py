"""Splits the microphone stream into utterances (pieces of speech between pauses).

Whisper invents text when it is given silence, so only audio in which the
speech detector heard a voice is ever passed on.
"""
from __future__ import annotations

from typing import Callable, Sequence

import numpy as np

from .microphone import SAMPLE_RATE

# Takes audio, returns the (start, end) sample positions that contain speech.
SpeechDetector = Callable[[np.ndarray], Sequence[tuple[int, int]]]

PARTIAL = "partial"   # the speaker is still talking
FINAL = "final"       # the utterance is over


def silero_detector(audio: np.ndarray) -> list[tuple[int, int]]:
    """Silero VAD, which ships inside faster-whisper (nothing to download)."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    options = VadOptions(min_speech_duration_ms=200, min_silence_duration_ms=300, speech_pad_ms=0)
    return [(s["start"], s["end"]) for s in get_speech_timestamps(audio, options)]


class UtteranceSplitter:
    def __init__(self, detect: SpeechDetector, end_silence_s: float = 0.6, max_utterance_s: float = 8.0,
                 padding_s: float = 0.25):
        self._detect = detect
        self._end_silence = int(end_silence_s * SAMPLE_RATE)
        self._max = int(max_utterance_s * SAMPLE_RATE)
        self._pad = int(padding_s * SAMPLE_RATE)
        self._buffer = np.zeros(0, np.float32)

    def add(self, audio: np.ndarray) -> None:
        self._buffer = np.concatenate([self._buffer, audio])

    def next(self) -> tuple[str, np.ndarray] | None:
        """(PARTIAL or FINAL, audio) when somebody is or was talking, otherwise None."""
        spans = self._detect(self._buffer) if len(self._buffer) else []
        if not spans:
            # Keep a little: the detector may need more audio to recognise the start of a word.
            self._buffer = self._buffer[-2 * self._pad:]
            return None

        start = max(0, spans[0][0] - self._pad)
        speech_end = spans[-1][1]
        if len(self._buffer) - speech_end >= self._end_silence:
            return FINAL, self._take(start, min(len(self._buffer), speech_end + self._pad))

        if len(self._buffer) - start >= self._max:
            # Somebody talks without a real pause: cut at the last short one, so no word is split.
            cut = (spans[-2][1] + spans[-1][0]) // 2 if len(spans) > 1 else len(self._buffer)
            return FINAL, self._take(start, cut)

        self._buffer = self._buffer[start:]
        return PARTIAL, self._buffer

    def _take(self, start: int, end: int) -> np.ndarray:
        audio, self._buffer = self._buffer[start:end], self._buffer[end:]
        return audio
