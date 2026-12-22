"""NVIDIA Parakeet v3 on the CPU (sherpa-onnx): several times faster than Whisper.

Used for the text that appears while somebody is still talking. It recognises
the language by itself (it cannot be told "Croatian"), so a very short piece of
speech sometimes comes out in the wrong alphabet; such text is thrown away.
"""
from __future__ import annotations

import logging
import os
import unicodedata
from pathlib import Path

import numpy as np

from .microphone import SAMPLE_RATE

log = logging.getLogger(__name__)

FILES = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")
OTHER_ALPHABETS = {"bg", "el", "mk", "ru", "sr", "uk"}  # languages not (only) written in Latin letters


def is_latin(text: str) -> bool:
    return all(unicodedata.name(c, "").startswith("LATIN") for c in text if c.isalpha())


def model_folder(model: str) -> Path:
    """A local folder, or a Hugging Face repository that is downloaded once."""
    if Path(model).is_dir():
        return Path(model)
    from huggingface_hub import snapshot_download

    return Path(snapshot_download(model, allow_patterns=list(FILES)))


class ParakeetEngine:
    def __init__(self, model: str, language: str | None):
        import sherpa_onnx

        log.info("Loading Parakeet (the first start downloads about 670 MB)")
        folder = model_folder(model)
        encoder, decoder, joiner, tokens = (str(folder / name) for name in FILES)
        self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=encoder, decoder=decoder, joiner=joiner, tokens=tokens,
            model_type="nemo_transducer", num_threads=max(1, min(4, (os.cpu_count() or 2) // 2)),
        )
        self._latin_only = language is not None and language not in OTHER_ALPHABETS
        log.info("Parakeet ready")

    def transcribe(self, audio: np.ndarray, final: bool) -> str:
        stream = self._recognizer.create_stream()
        stream.accept_waveform(SAMPLE_RATE, audio)
        self._recognizer.decode_stream(stream)
        text = stream.result.text.strip()
        return "" if self._latin_only and not is_latin(text) else text
