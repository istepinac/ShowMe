import time

import pytest

from backend_helpers import FakeCamera, wait_until
from backend.translator import DummyTranslator, Translator, TranslatorWorker, create_translator


class RecordingTranslator(Translator):
    name = "recording"

    def __init__(self, fail_on=()):
        self.frames = []
        self.fail_on = set(fail_on)
        self.closed = False

    def process(self, image):
        self.frames.append(int(image[0, 0, 0]))
        if len(self.frames) in self.fail_on:
            raise RuntimeError("model broke on this frame")
        return f"word{len(self.frames) // 5}" if len(self.frames) % 5 == 0 else None

    def close(self):
        self.closed = True


def test_create_translator():
    assert isinstance(create_translator("dummy"), DummyTranslator)
    with pytest.raises(ValueError):
        create_translator("no-such-model")


def test_dummy_translator_adds_a_word_every_interval(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    t = DummyTranslator()
    assert t.process(None) is None
    now[0] += 1.6
    assert t.process(None) == "hello"
    assert t.process(None) is None
    now[0] += 1.6
    assert t.process(None) == "hello this"


def test_worker_updates_the_caption_and_survives_a_failing_frame():
    translator = RecordingTranslator(fail_on={3})
    worker = TranslatorWorker(FakeCamera(), lambda: translator).start()
    try:
        assert worker.ready.wait(5)
        assert wait_until(lambda: worker.caption.text == "word2", timeout=10)
        assert worker.caption.updated_at > 0
        ids = translator.frames
        assert ids == sorted(ids), "frames must arrive in order"
    finally:
        worker.stop()
    assert translator.closed


def test_worker_keeps_running_when_the_model_cannot_load():
    def broken():
        raise FileNotFoundError("Model weights not found: missing.h5")

    worker = TranslatorWorker(FakeCamera(), broken).start()
    worker._thread.join(5)
    assert not worker._thread.is_alive()
    assert not worker.ready.is_set()
    assert worker.caption.text == ""
