"""The microphone: 16 kHz mono audio, collected in the background."""
from __future__ import annotations

import logging
import queue
import time

import numpy as np

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000          # Whisper and the speech detector both expect 16 kHz
BLOCK_SIZE = SAMPLE_RATE // 10
NO_DATA_TIMEOUT_S = 3.0      # reopen the microphone after this long without audio (e.g. headset unplugged)
SILENT_WARNING_S = 5.0


class Microphone:
    """Keeps retrying when the microphone is missing, like Camera does."""

    def __init__(self, device: int | str | None = None):
        self.device = device
        self._blocks: queue.Queue[np.ndarray] = queue.Queue()
        self._stream = None
        self._retry_at = 0.0
        self._last_data_at = 0.0
        self._digital_silence = 0   # samples that were exactly 0 since the microphone was opened
        self._warned_silent = False

    def read(self, timeout: float = 0.2) -> np.ndarray | None:
        """All audio recorded since the last call, or None when there is none yet."""
        if self._stream is None and not self._open():
            time.sleep(timeout)
            return None
        try:
            blocks = [self._blocks.get(timeout=timeout)]
        except queue.Empty:
            if time.monotonic() - self._last_data_at > NO_DATA_TIMEOUT_S:
                log.warning("The microphone stopped sending audio, reopening it")
                self.close()
            return None
        while True:
            try:
                blocks.append(self._blocks.get_nowait())
            except queue.Empty:
                break
        self._last_data_at = time.monotonic()
        audio = np.concatenate(blocks)
        self._check_permission(audio)
        return audio

    def close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.close()
            except Exception:
                log.debug("Closing the microphone failed", exc_info=True)

    # --- internals -------------------------------------------------------
    def _open(self) -> bool:
        if time.monotonic() < self._retry_at:
            return False
        try:
            import sounddevice as sd  # imported here so sign mode and the tests run without PortAudio

            stream = sd.InputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK_SIZE, channels=1,
                                    dtype="float32", device=self.device, callback=self._on_audio)
            stream.start()
        except Exception as exc:
            log.warning("Could not open the microphone (%s), retrying in 2 s", exc)
            self._retry_at = time.monotonic() + 2
            return False
        self._stream = stream
        self._last_data_at = time.monotonic()
        self._digital_silence = 0
        log.info("Microphone opened")
        return True

    def _on_audio(self, indata, frames, time_info, status) -> None:
        self._blocks.put(indata[:, 0].copy())

    def _check_permission(self, audio: np.ndarray) -> None:
        # Without permission macOS does not report an error, it just delivers zeros.
        if np.any(audio):
            self._digital_silence = 0
            return
        self._digital_silence += len(audio)
        if not self._warned_silent and self._digital_silence > SILENT_WARNING_S * SAMPLE_RATE:
            self._warned_silent = True
            log.warning("The microphone sends only silence. Check the microphone permission "
                        "(macOS: System Settings > Privacy & Security > Microphone)")
