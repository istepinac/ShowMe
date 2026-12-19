import os

import backend_helpers  # noqa: F401  (puts Python2/ on sys.path)
from backend import config


def test_env_file_parsing(tmp_path, monkeypatch):
    for key in ("SM_PLAIN", "SM_QUOTED", "SM_COMMENT", "SM_HASH_IN_QUOTES", "SM_EXPORTED", "SM_KEEP"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SM_KEEP", "from-environment")
    env = tmp_path / ".env"
    env.write_text(
        "# comment line\n"
        "\n"
        "SM_PLAIN=value\n"
        'SM_QUOTED="two words"\n'
        "SM_COMMENT=value # note\n"
        "SM_HASH_IN_QUOTES='a # b'\n"
        "export SM_EXPORTED=yes\n"
        "SM_KEEP=from-file\n"
        "not a setting\n"
        "BAD-NAME=x\n",
        encoding="utf-8",
    )
    config._load_env_file(env)

    assert os.environ["SM_PLAIN"] == "value"
    assert os.environ["SM_QUOTED"] == "two words"
    assert os.environ["SM_COMMENT"] == "value"
    assert os.environ["SM_HASH_IN_QUOTES"] == "a # b"
    assert os.environ["SM_EXPORTED"] == "yes"
    assert os.environ["SM_KEEP"] == "from-environment", ".env must not override the real environment"
    assert "BAD-NAME" not in os.environ


def test_missing_env_file_is_ignored(tmp_path):
    config._load_env_file(tmp_path / "does-not-exist")


def test_project_path(monkeypatch, tmp_path):
    monkeypatch.delenv("SM_PATH", raising=False)
    assert config._project_path("SM_PATH", "h5_files/x.h5") == config.PROJECT_ROOT / "h5_files" / "x.h5"
    monkeypatch.setenv("SM_PATH", "models/y.h5")
    assert config._project_path("SM_PATH", "h5_files/x.h5") == config.PROJECT_ROOT / "models" / "y.h5"
    monkeypatch.setenv("SM_PATH", str(tmp_path / "z.h5"))
    assert config._project_path("SM_PATH", "h5_files/x.h5") == tmp_path / "z.h5"


def test_project_root_and_default_model_exist():
    assert (config.PROJECT_ROOT / "Python2" / "main.py").is_file()
    assert config.LSTM_FEATURES == 33 * 4 + 468 * 3 + 2 * 21 * 3
