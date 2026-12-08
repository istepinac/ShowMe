"""Shared project configuration for Python entry points."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


def load_project_env() -> None:
    """Load the root .env file without replacing values supplied by the OS."""
    if not ENV_FILE.is_file():
        return

    for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        if not separator or not key.strip().replace("_", "a").isalnum():
            continue
        key = key.strip()
        if key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        os.environ[key] = value


def project_path(variable: str, default: str) -> Path:
    """Resolve a configured path relative to the project root unless absolute."""
    path = Path(os.environ.get(variable, default)).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


load_project_env()
