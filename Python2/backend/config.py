"""All ShowMe backend settings in one place.

Change values here instead of inside the modules. Paths that differ per
computer (model, Python) come from the project's root `.env` file, the same
file Electron and the old Python/ scripts read (see README "Local configuration").
"""
import os
from pathlib import Path

# repo root  (this file is <root>/Python2/backend/config.py)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_env_file(env_file: Path) -> None:
    """Read KEY=value lines from .env without overriding real environment variables.

    Same rules as Python/project_config.py, copied so Python2/ does not depend on Python/.
    """
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or not key.replace("_", "a").isalnum() or key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        os.environ[key] = value


def _project_path(variable: str, default: str) -> Path:
    """Path from .env (relative to the repo root unless absolute), or the default."""
    path = Path(os.environ.get(variable, default)).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


_load_env_file(PROJECT_ROOT / ".env")

# --- Camera --------------------------------------------------------------
CAMERA_SOURCE = 0            # webcam index, or a path to a video file (handy for testing)
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720
CAMERA_FPS = 30

# --- Output to the JS frontend ------------------------------------------
WS_HOST = "localhost"
WS_PORT = 9300               # the port room_rtc.js uses for sign translation
JPEG_QUALITY = 80
MIRROR_OUTPUT = False        # False: everyone in the call sees the real orientation and readable captions
DRAW_CAPTIONS = True         # draw the caption into the video (the call sends this picture, so others see it)
CAPTION_HIDE_AFTER_S = 5.0   # hide the caption when no new word arrived for this long

# --- Translator ----------------------------------------------------------
TRANSLATOR = "lstm"          # "lstm" (real model) or "dummy" (tests the pipeline without AI)

LSTM_WEIGHTS = _project_path("SHOWME_MODEL_PATH", "h5_files/ideja3.h5")
LSTM_ACTIONS = ["hello", "I love you", "silence", "thank you"]  # must match the order used in training
LSTM_SEQUENCE_LENGTH = 30    # frames per prediction (same as training)
LSTM_FEATURES = 1662         # keypoints per frame: pose 33*4 + face 468*3 + 2 hands 21*3
LSTM_THRESHOLD = 0.5         # minimum confidence to accept a word
LSTM_STABLE_PREDICTIONS = 10 # the same sign must win this many predictions in a row
LSTM_MAX_WORDS = 6           # words kept in the caption
IGNORED_WORDS = ["silence"]  # recognised, but never shown in the caption

# --- Speech to text (python Python2/main.py --mode speech) ----------------
# The first five can also be set per computer in .env, under the names in quotes.
SPEECH_LANGUAGE = os.environ.get("SHOWME_SPEECH_LANGUAGE") or "hr"
SPEECH_ENGINE = os.environ.get("SHOWME_SPEECH_ENGINE") or "both"   # both, parakeet, whisper (see speech/engines.py)
# For Croatian: Whisper large-v3-turbo trained further on Croatian speech (GoranS/whisper-large-v3-turbo-hr-parla).
# A model name ("large-v3-turbo", "small"), a Hugging Face repository or a folder (CTranslate2 format) works too.
WHISPER_MODEL = os.environ.get("SHOWME_WHISPER_MODEL") or (
    "e75ti/ct2-whisper-large-v3-turbo-hr-parla" if SPEECH_LANGUAGE == "hr" else "large-v3-turbo")
WHISPER_DEVICE = os.environ.get("SHOWME_WHISPER_DEVICE") or "auto"   # auto, cuda (NVIDIA), mps (Apple GPU), cpu
PARAKEET_MODEL = os.environ.get("SHOWME_PARAKEET_MODEL") or "csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
SPEECH_END_SILENCE_S = 0.6   # a pause this long ends the sentence
SPEECH_MAX_UTTERANCE_S = 8.0  # someone who never pauses is cut after this long
SPEECH_MAX_CHARS = 84        # text kept in the caption (about two lines)
