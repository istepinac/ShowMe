"""The current LSTM model (ideja3.h5), wrapped as a Translator.

Only inference lives here. Data collection and training belong in Python/training/.
"""
from __future__ import annotations

import logging
from collections import deque

import numpy as np

from .. import config
from ..translator import Translator
from .features import HolisticFeatures
from .sentence import SentenceBuilder

log = logging.getLogger(__name__)


def build_model(num_classes: int):
    from tensorflow.keras.layers import LSTM, Dense, Input
    from tensorflow.keras.models import Sequential

    # Same layers as in training (ideja3.h5 holds only the weights, not the architecture).
    model = Sequential()
    model.add(Input(shape=(config.LSTM_SEQUENCE_LENGTH, config.LSTM_FEATURES)))
    model.add(LSTM(64, return_sequences=True, activation="relu"))
    model.add(LSTM(128, return_sequences=True, activation="relu"))
    model.add(LSTM(64, return_sequences=False, activation="relu"))
    model.add(Dense(64, activation="relu"))
    model.add(Dense(32, activation="relu"))
    model.add(Dense(num_classes, activation="softmax"))
    return model


class LSTMTranslator(Translator):
    name = "lstm"

    def __init__(self) -> None:
        weights = config.LSTM_WEIGHTS
        if not weights.exists():
            raise FileNotFoundError(f"Model weights not found: {weights}")

        log.info("Loading LSTM model from %s", weights)
        self._model = build_model(len(config.LSTM_ACTIONS))
        self._model.load_weights(str(weights))

        self._features = HolisticFeatures()
        self._sequence: deque[np.ndarray] = deque(maxlen=config.LSTM_SEQUENCE_LENGTH)
        self._sentence = SentenceBuilder(
            config.LSTM_ACTIONS,
            threshold=config.LSTM_THRESHOLD,
            stable_predictions=config.LSTM_STABLE_PREDICTIONS,
            max_words=config.LSTM_MAX_WORDS,
            ignored_words=config.IGNORED_WORDS,
        )

    def process(self, image: np.ndarray) -> str | None:
        self._sequence.append(self._features.extract(image))
        if len(self._sequence) < self._sequence.maxlen:
            return None

        x = np.expand_dims(np.asarray(self._sequence, dtype=np.float32), axis=0)
        # Calling the model directly is much faster than model.predict() for one sample.
        probabilities = self._model(x, training=False).numpy()[0]

        if self._sentence.update(probabilities):
            return self._sentence.text
        return None

    def close(self) -> None:
        self._features.close()
