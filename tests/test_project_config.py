import sys
from pathlib import Path

PYTHON_DIR = Path(__file__).resolve().parents[1] / "Python"
sys.path.insert(0, str(PYTHON_DIR))

from project_config import PROJECT_ROOT, project_path


def test_project_path_uses_project_root_by_default():
    result = project_path("SHOWME_TEST_PATH", "data/example")
    assert result == PROJECT_ROOT / "data" / "example"


def test_project_path_resolves_relative_environment_value(monkeypatch):
    monkeypatch.setenv("SHOWME_TEST_PATH", "custom/data")
    result = project_path("SHOWME_TEST_PATH", "data/example")
    assert result == PROJECT_ROOT / "custom" / "data"


def test_project_path_preserves_absolute_environment_value(monkeypatch, tmp_path):
    monkeypatch.setenv("SHOWME_TEST_PATH", str(tmp_path))
    result = project_path("SHOWME_TEST_PATH", "data/example")
    assert result == tmp_path
