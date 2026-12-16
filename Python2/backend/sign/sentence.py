"""Turns a stream of model predictions into a short, stable sentence.

Model-independent, so the I3D model can reuse it later.
"""
from __future__ import annotations

from collections import deque
from typing import Iterable, Sequence

import numpy as np


class SentenceBuilder:
    def __init__(self, labels: Sequence[str], threshold: float = 0.5, stable_predictions: int = 10,
                 max_words: int = 6, ignored_words: Iterable[str] = ()):
        self.labels = list(labels)
        self.threshold = threshold
        self.max_words = max_words
        self.ignored = set(ignored_words)
        self._recent: deque[int] = deque(maxlen=stable_predictions)
        self._last_label: str | None = None
        self.words: list[str] = []

    @property
    def text(self) -> str:
        return " ".join(self.words)

    def update(self, probabilities: np.ndarray) -> bool:
        """Feed one prediction. Returns True when the sentence changed."""
        best = int(np.argmax(probabilities))
        self._recent.append(best)

        # Fix vs. the old script: it used `np.unique(predictions[-10:])[0] == best`,
        # which only checked the smallest class index, not that all 10 agreed.
        stable = len(self._recent) == self._recent.maxlen and all(p == best for p in self._recent)
        if not stable or probabilities[best] <= self.threshold:
            return False

        label = self.labels[best]
        if label == self._last_label:
            return False
        self._last_label = label        # remember "silence" too, so "hello, silence, hello" repeats the word
        if label in self.ignored:
            return False

        self.words = (self.words + [label])[-self.max_words:]
        return True
