"""Whisper running on this computer (faster-whisper). No audio leaves the machine.

The model is downloaded once, on the first start, and then used offline.
"""
from __future__ import annotations

import logging
import platform
import sys
import time

import numpy as np

from .microphone import SAMPLE_RATE

log = logging.getLogger(__name__)

COMPUTE_TYPES = {"cuda": "float16", "mps": "float16", "cpu": "int8"}


def candidate_devices(requested: str) -> list[str]:
    """Devices to try, fastest first. The CPU is always the last resort."""
    if requested != "auto":
        return list(dict.fromkeys([requested, "cpu"]))
    devices = []
    import ctranslate2

    if ctranslate2.get_cuda_device_count() > 0:
        devices.append("cuda")       # NVIDIA: the dedicated GPU, never the integrated one
    if sys.platform == "darwin" and platform.machine() == "arm64":
        devices.append("mps")        # Apple GPU
    return devices + ["cpu"]


def fix_tokenizer(model) -> None:
    """Give large-v3 models without a tokenizer.json the right tokenizer.

    faster-whisper then silently uses the one of whisper-tiny. That one lacks a
    language ("yue"), so every control token after it is off by one and the text is wrong.
    """
    is_v3 = model.model.n_mels == 128
    if is_v3 and model.hf_tokenizer.token_to_id("<|yue|>") is None:
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        model.hf_tokenizer = Tokenizer.from_file(hf_hub_download("openai/whisper-large-v3-turbo", "tokenizer.json"))


class WhisperEngine:
    def __init__(self, model: str, language: str | None, device: str = "auto"):
        self.language = language
        self._model, self.device = self._load(model, device)

    def _load(self, name: str, requested: str):
        from faster_whisper import WhisperModel

        for noisy in ("faster_whisper", "httpx"):  # they log every single call
            logging.getLogger(noisy).setLevel(logging.WARNING)
        log.info("Loading Whisper model %r (the first start downloads it, this can take a while)", name)
        devices = candidate_devices(requested)
        for device in devices:
            try:
                model = WhisperModel(name, device=device, compute_type=COMPUTE_TYPES.get(device, "default"))
                fix_tokenizer(model)
                # Some GPU problems only show up on the first run, so try it before anyone talks.
                started = time.monotonic()
                self._run(model, np.zeros(SAMPLE_RATE, np.float32), final=False)
                log.info("Whisper runs on %s (test run %.1f s)", device, time.monotonic() - started)
                return model, device
            except Exception as exc:
                if device == devices[-1]:
                    raise
                log.warning("Whisper cannot use %s (%s), trying the next device", device, exc)
        raise RuntimeError("No device to run Whisper on")

    def transcribe(self, audio: np.ndarray, final: bool) -> str:
        return self._run(self._model, audio, final)

    def _run(self, model, audio: np.ndarray, final: bool) -> str:
        segments, _ = model.transcribe(
            audio,
            language=self.language,
            beam_size=5 if final else 1,                       # partial text: speed first
            temperature=[0.0, 0.2, 0.4] if final else 0.0,
            without_timestamps=True,                           # faster; the Croatian model is trained this way
            condition_on_previous_text=False,                  # otherwise one mistake keeps repeating
        )
        # A very high compression ratio means the model got stuck repeating the same words.
        return " ".join(s.text.strip() for s in segments if s.compression_ratio <= 2.4).strip()
