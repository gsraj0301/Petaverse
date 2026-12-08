"""Saving and loading pets, with safe paths and corruption recovery."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .pet import Pet, SAVE_VERSION

SAVE_ENV_VAR = "PETAVERSE_SAVE_PATH"
APP_DIR_NAME = "petaverse"
SAVE_FILE_NAME = "pet.json"


def get_save_path() -> Path:
    """Return the cross-platform path to the save file.

    Honours ``PETAVERSE_SAVE_PATH`` first, then the OS user-data directory.
    """
    override = os.environ.get(SAVE_ENV_VAR)
    if override:
        return Path(override).expanduser()

    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        root = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        root = Path(xdg) if xdg else Path.home() / ".local" / "share"

    return root / APP_DIR_NAME / SAVE_FILE_NAME


def _resolve(path: str | Path | None) -> Path:
    return Path(path).expanduser() if path is not None else get_save_path()


def save_pet(pet: Pet, path: str | Path | None = None) -> Path:
    """Persist ``pet`` atomically and return the path written."""
    target = _resolve(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    payload = pet.to_dict()
    payload["version"] = SAVE_VERSION

    fd, tmp_name = tempfile.mkstemp(
        prefix=f"{target.name}.", suffix=".tmp", dir=target.parent
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

    return target


def load_pet(path: str | Path | None = None) -> Pet | None:
    """Load a pet, or return ``None`` if it does not exist or is corrupt.

    A corrupt save is renamed to a ``.corrupt-<timestamp>`` backup rather than
    deleted, so user data is never silently destroyed.
    """
    target = _resolve(path)
    if not target.exists():
        return None

    try:
        with target.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return Pet.from_dict(data)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        _backup_corrupt(target)
        return None


def _backup_corrupt(path: Path) -> Path | None:
    """Move a corrupt save aside. Returns the backup path, if any."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    backup = path.with_name(f"{path.name}.corrupt-{stamp}")
    try:
        os.replace(path, backup)
    except OSError:
        return None
    return backup
