"""The real model files with the pinned TensorFlow / MediaPipe versions.

These catch dependency problems that linting cannot: a TensorFlow/Keras update
that can no longer load ideja3.h5, or a MediaPipe without `solutions`.
They are skipped where those packages are not installed.
"""
import numpy as np
import pytest

import backend_helpers  # noqa: F401  (puts Python2/ on sys.path)
from backend import config


def test_lstm_weights_load_into_the_architecture():
    pytest.importorskip("tensorflow")
    pytest.importorskip("mediapipe")  # backend.sign.lstm imports the MediaPipe features module
    from backend.sign.lstm import build_model

    model = build_model(len(config.LSTM_ACTIONS))
    model.load_weights(str(config.LSTM_WEIGHTS))
    x = np.random.default_rng(0).random((1, config.LSTM_SEQUENCE_LENGTH, config.LSTM_FEATURES), dtype=np.float32)
    probabilities = model(x, training=False).numpy()[0]

    assert probabilities.shape == (len(config.LSTM_ACTIONS),)
    assert probabilities.sum() == pytest.approx(1.0, abs=1e-4)


def test_mediapipe_features_have_the_training_layout():
    pytest.importorskip("mediapipe")
    from backend.sign.features import HolisticFeatures

    features = HolisticFeatures()
    try:
        keypoints = features.extract(np.zeros((240, 320, 3), np.uint8))
    finally:
        features.close()
    assert keypoints.shape == (config.LSTM_FEATURES,)
    assert not keypoints.any(), "nobody in an empty picture -> all zeros, as in training"


def test_lstm_translator_runs_on_frames():
    pytest.importorskip("tensorflow")
    pytest.importorskip("mediapipe")
    from backend.sign.lstm import LSTMTranslator

    translator = LSTMTranslator()
    try:
        results = [translator.process(np.zeros((240, 320, 3), np.uint8)) for _ in range(config.LSTM_SEQUENCE_LENGTH + 5)]
    finally:
        translator.close()
    assert results[: config.LSTM_SEQUENCE_LENGTH - 1] == [None] * (config.LSTM_SEQUENCE_LENGTH - 1)
