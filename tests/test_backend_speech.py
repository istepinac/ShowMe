"""Speech to text without a microphone or a Whisper model: both are replaced by fakes."""
import sys
import threading
import types

import numpy as np
import pytest

from backend_helpers import wait_until
from backend.speech import whisper
from backend.speech.engines import LiveAndFinalEngine
from backend.speech.microphone import SAMPLE_RATE, Microphone
from backend.speech.parakeet import is_latin
from backend.speech.transcriber import CaptionText, SpeechTranscriber
from backend.speech.utterances import FINAL, PARTIAL, UtteranceSplitter, silero_detector


def sound(seconds, value=0.5):
    return np.full(int(seconds * SAMPLE_RATE), value, np.float32)


def silence(seconds):
    return sound(seconds, 0.0)


def loud_parts(audio):
    """Fake speech detector: everything that is not silent is speech; gaps under 0.3 s are ignored."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], (np.abs(audio) > 0.1).astype(int), [0]])))
    spans = []
    for start, end in edges.reshape(-1, 2):
        if spans and start - spans[-1][1] < 0.3 * SAMPLE_RATE:
            spans[-1] = (spans[-1][0], int(end))
        else:
            spans.append((int(start), int(end)))
    return spans


# --- splitting into utterances -------------------------------------------
def test_silence_never_reaches_whisper_and_is_not_collected():
    splitter = UtteranceSplitter(loud_parts)
    for _ in range(100):
        splitter.add(silence(1))
        assert splitter.next() is None
    assert len(splitter._buffer) <= SAMPLE_RATE


def test_partial_while_talking_then_final_after_a_pause():
    splitter = UtteranceSplitter(loud_parts)
    splitter.add(np.concatenate([silence(1), sound(1)]))
    kind, audio = splitter.next()
    assert kind == PARTIAL
    assert len(audio) == int(1.25 * SAMPLE_RATE)  # leading silence removed except the padding

    splitter.add(silence(0.4))
    assert splitter.next()[0] == PARTIAL           # too short a pause
    splitter.add(silence(0.3))
    kind, audio = splitter.next()
    assert kind == FINAL
    assert len(audio) == int(1.5 * SAMPLE_RATE)
    assert splitter.next() is None                 # nothing is transcribed twice


def test_talking_without_a_real_pause_is_cut_at_a_short_one_and_loses_nothing():
    splitter = UtteranceSplitter(loud_parts, max_utterance_s=12)
    splitter.add(np.concatenate([sound(8), silence(0.4), sound(4, 0.7)]))
    kind, first = splitter.next()
    assert kind == FINAL
    assert len(first) == int(8.2 * SAMPLE_RATE)
    splitter.add(silence(1))
    kind, second = splitter.next()
    assert kind == FINAL
    assert np.count_nonzero(np.isclose(second, 0.7)) == 4 * SAMPLE_RATE


def test_real_speech_detector_ignores_silence_and_noise():
    pytest.importorskip("faster_whisper")
    noise = np.random.default_rng(0).normal(0, 0.01, 3 * SAMPLE_RATE).astype(np.float32)
    assert silero_detector(silence(3)) == []
    assert silero_detector(noise) == []


# --- caption text --------------------------------------------------------
def test_caption_replaces_partial_text_and_keeps_the_newest_words():
    text = CaptionText(max_chars=20)
    assert text.update("dobar", final=False) == "dobar"
    assert text.update("dobar dan", final=False) == "dobar dan"
    assert text.update("Dobar dan.", final=True) == "Dobar dan."
    assert text.update("kako", final=False) == "Dobar dan. kako"
    assert text.update("kako ste danas", final=True) == "dan. kako ste danas"


# --- the worker ----------------------------------------------------------
class FakeMicrophone:
    def __init__(self, pieces):
        self.pieces = list(pieces)
        self.closed = threading.Event()

    def read(self, timeout=0.2):
        if self.pieces:
            return self.pieces.pop(0)
        self.closed.wait(0.01)
        return None

    def close(self):
        self.closed.set()


class FakeEngine:
    def __init__(self, fail_first=False):
        self.calls = []
        self.fail_first = fail_first

    def transcribe(self, audio, final):
        self.calls.append(final)
        if self.fail_first and len(self.calls) == 1:
            raise RuntimeError("broken audio")
        return "Dobar dan." if final else "dobar"


@pytest.mark.parametrize("fail_first", [False, True])
def test_worker_turns_speech_into_a_caption(fail_first):
    microphone = FakeMicrophone([sound(0.5), sound(0.5), sound(0.5), silence(0.5), silence(0.5)])
    engine = FakeEngine(fail_first)
    worker = SpeechTranscriber(microphone, UtteranceSplitter(loud_parts), lambda: engine).start()
    try:
        assert wait_until(lambda: worker.caption.text == "Dobar dan.")
        assert worker.caption.updated_at > 0
        assert engine.calls == [False, False, True]  # no live text for the first, too short pieces
    finally:
        worker.stop()
    assert microphone.closed.is_set()


def test_worker_survives_a_model_that_cannot_load():
    def broken():
        raise RuntimeError("no internet for the first download")

    worker = SpeechTranscriber(FakeMicrophone([]), UtteranceSplitter(loud_parts), broken).start()
    worker._thread.join(5)
    assert not worker._thread.is_alive()
    assert worker.caption.text == ""


def test_slow_computer_switches_to_finished_sentences_only():
    worker = SpeechTranscriber(FakeMicrophone([]), UtteranceSplitter(loud_parts), FakeEngine)
    worker._watch_speed(2.0)
    worker._watch_speed(0.3)   # one slow run is not enough
    worker._watch_speed(2.0)
    assert worker._live_text
    worker._watch_speed(2.0)
    assert not worker._live_text

    worker._splitter.add(np.concatenate([sound(2), silence(1)]))
    worker._step(FakeEngine())   # a finished sentence that was quick turns live text on again
    assert worker._live_text


# --- microphone and device choice ----------------------------------------
def test_microphone_retries_when_there_is_none(monkeypatch):
    class NoDevice:
        def InputStream(self, **kwargs):
            raise OSError("no input device")

    monkeypatch.setitem(sys.modules, "sounddevice", NoDevice())
    microphone = Microphone()
    assert microphone.read(timeout=0.01) is None
    assert microphone.read(timeout=0.01) is None
    microphone.close()


def test_microphone_returns_everything_recorded_since_the_last_read(monkeypatch):
    class Stream:
        def __init__(self, callback, **kwargs):
            self.callback = callback

        def start(self):
            for value in (0.1, 0.2):
                self.callback(np.full((1600, 1), value, np.float32), 1600, None, None)

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "sounddevice", types.SimpleNamespace(InputStream=Stream))
    audio = Microphone().read(timeout=0.1)
    assert audio.shape == (3200,)
    assert audio[0] == np.float32(0.1) and audio[-1] == np.float32(0.2)


@pytest.mark.parametrize("cuda, system, machine, expected", [
    (1, "win32", "AMD64", ["cuda", "cpu"]),
    (0, "darwin", "arm64", ["mps", "cpu"]),
    (0, "win32", "AMD64", ["cpu"]),
])
def test_fastest_device_is_tried_first(monkeypatch, cuda, system, machine, expected):
    monkeypatch.setitem(sys.modules, "ctranslate2", types.SimpleNamespace(get_cuda_device_count=lambda: cuda))
    monkeypatch.setattr(whisper.sys, "platform", system)
    monkeypatch.setattr(whisper.platform, "machine", lambda: machine)
    assert whisper.candidate_devices("auto") == expected
    assert whisper.candidate_devices("cpu") == ["cpu"]


def test_a_gpu_that_fails_on_the_first_run_falls_back_to_the_cpu(monkeypatch):
    class Model:
        def __init__(self, name, device, compute_type):
            self.device = device
            self.model = types.SimpleNamespace(n_mels=80)

        def transcribe(self, audio, **kwargs):
            if self.device == "mps":
                raise RuntimeError("not supported on this GPU")
            segment = types.SimpleNamespace(text=" Bok ", compression_ratio=1.0)
            stuck = types.SimpleNamespace(text=" da da da da", compression_ratio=9.0)
            return iter([segment, stuck]), None

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=Model))
    engine = whisper.WhisperEngine("tiny", "hr", "mps")
    assert engine.device == "cpu"
    assert engine.transcribe(sound(1), final=True) == "Bok"


def test_v3_model_without_its_tokenizer_gets_the_right_one(monkeypatch):
    class Tokenizer:
        def __init__(self, known):
            self.known = known

        def token_to_id(self, token):
            return 1 if token in self.known else None

        @staticmethod
        def from_file(path):
            return Tokenizer({"<|yue|>"})

    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(hf_hub_download=lambda repo, name: name))
    monkeypatch.setitem(sys.modules, "tokenizers", types.SimpleNamespace(Tokenizer=Tokenizer))
    for n_mels, replaced in ((128, True), (80, False)):
        model = types.SimpleNamespace(model=types.SimpleNamespace(n_mels=n_mels), hf_tokenizer=Tokenizer(set()))
        whisper.fix_tokenizer(model)
        assert (model.hf_tokenizer.token_to_id("<|yue|>") is not None) == replaced


# --- two models together -------------------------------------------------
class Named:
    def __init__(self, name, broken=False):
        self.name, self.broken = name, broken

    def transcribe(self, audio, final):
        if self.broken:
            raise RuntimeError("model broke")
        return self.name


def test_fast_model_works_until_the_accurate_one_has_loaded():
    may_load = threading.Event()

    def slow_load():
        may_load.wait(5)
        return Named("accurate")

    engine = LiveAndFinalEngine(Named("fast"), slow_load)
    assert engine.transcribe(sound(1), final=True) == "fast"
    may_load.set()
    assert engine.final_loaded.wait(5)
    assert engine.transcribe(sound(1), final=True) == "accurate"
    assert engine.transcribe(sound(1), final=False) == "fast"


def test_fast_model_takes_over_when_the_accurate_one_fails():
    def cannot_load():
        raise OSError("no internet")

    for make_final in (cannot_load, lambda: Named("accurate", broken=True)):
        engine = LiveAndFinalEngine(Named("fast"), make_final)
        assert engine.final_loaded.wait(5)
        assert engine.transcribe(sound(1), final=True) == "fast"


def test_wrong_alphabet_is_recognised():
    assert is_latin("Čaša, đak i 3 žlice.")
    assert not is_latin("Добър ден")
