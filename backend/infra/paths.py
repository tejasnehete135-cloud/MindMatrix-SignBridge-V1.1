import os
from pathlib import Path

from resource_paths import resource_path as _resource_path


def resource_path(*parts: str) -> Path:
    return _resource_path(*parts)


def app_data_dir(subdirectory: str | None = None) -> Path:
    configured = os.environ.get("SIGNBRIDGE_DATA_DIR")
    path = Path(configured).expanduser() if configured else _resource_path("data")
    if subdirectory is not None:
        if not subdirectory or Path(subdirectory).name != subdirectory:
            raise ValueError("Application data subdirectory must be a single name.")
        path = path / subdirectory

    path.mkdir(parents=True, exist_ok=True)
    return path


def samples_dir() -> Path:
    path = app_data_dir() / "samples"
    path.mkdir(parents=True, exist_ok=True)
    return path
