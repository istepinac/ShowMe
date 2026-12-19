import numpy as np

import backend_helpers  # noqa: F401  (puts Python2/ on sys.path)
from backend.sign.sentence import SentenceBuilder

LABELS = ["hello", "I love you", "silence", "thank you"]


def probs(index, confidence=0.9):
    p = np.full(len(LABELS), (1 - confidence) / (len(LABELS) - 1))
    p[index] = confidence
    return p


def feed(builder, index, times, confidence=0.9):
    return [builder.update(probs(index, confidence)) for _ in range(times)]


def test_word_is_accepted_after_enough_stable_predictions():
    b = SentenceBuilder(LABELS, stable_predictions=10)
    assert feed(b, 0, 9) == [False] * 9
    assert b.update(probs(0)) is True
    assert b.text == "hello"


def test_holding_a_sign_does_not_repeat_the_word():
    b = SentenceBuilder(LABELS, stable_predictions=3)
    feed(b, 0, 30)
    assert b.text == "hello"


def test_unstable_predictions_are_not_accepted():
    # The old script checked np.unique(last_10)[0] == current, which accepted this
    # (smallest index 0 equals current 0) although the predictions did not agree.
    b = SentenceBuilder(LABELS, stable_predictions=10)
    for index in [0, 0, 0, 2, 0, 0, 0, 0, 0, 0]:
        b.update(probs(index))
    assert b.text == ""


def test_stable_word_with_larger_index_is_accepted():
    # ...and the old check rejected this one (smallest index 0 != current 3).
    b = SentenceBuilder(LABELS, stable_predictions=10)
    for index in [0] + [3] * 10:
        b.update(probs(index))
    assert b.text == "thank you"


def test_low_confidence_is_ignored():
    b = SentenceBuilder(LABELS, threshold=0.5, stable_predictions=3)
    feed(b, 0, 10, confidence=0.4)
    assert b.text == ""


def test_ignored_word_separates_repeated_signs():
    b = SentenceBuilder(LABELS, stable_predictions=3, ignored_words=["silence"])
    feed(b, 0, 3)
    feed(b, 2, 3)
    feed(b, 0, 3)
    assert b.text == "hello hello"


def test_without_ignored_words_silence_is_shown_like_the_old_script():
    b = SentenceBuilder(LABELS, stable_predictions=3)
    feed(b, 0, 3)
    feed(b, 2, 3)
    assert b.text == "hello silence"


def test_only_the_newest_words_are_kept():
    b = SentenceBuilder(LABELS, stable_predictions=1, max_words=2)
    for index in [0, 1, 3]:
        b.update(probs(index))
    assert b.text == "I love you thank you"
    assert b.words == ["I love you", "thank you"]
