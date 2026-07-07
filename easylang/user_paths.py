from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


APP_FOLDER_NAME = "E@SY"


def _home() -> Path:
    return Path(os.environ.get("USERPROFILE") or os.environ.get("HOME") or str(Path.home()))


def documents_dir() -> Path:
    override = os.environ.get("EASY_DOCUMENTS")
    if override:
        return Path(override)
    return _home() / "Documents"


def projects_dir(*, create: bool = False) -> Path:
    path = Path(os.environ.get("EASY_PROJECTS_DIR", documents_dir() / "E@SY Projects"))
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def local_app_data_dir(*, create: bool = False) -> Path:
    override = os.environ.get("EASY_APPDATA")
    if override:
        path = Path(override)
    elif os.environ.get("LOCALAPPDATA"):
        path = Path(os.environ["LOCALAPPDATA"]) / APP_FOLDER_NAME
    else:
        path = _home() / ".local" / "share" / APP_FOLDER_NAME
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def cache_dir(*, create: bool = False) -> Path:
    path = local_app_data_dir(create=create) / "cache"
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def logs_dir(*, create: bool = False) -> Path:
    path = local_app_data_dir(create=create) / "logs"
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path(*, create_parent: bool = False) -> Path:
    path = local_app_data_dir(create=create_parent) / "settings.json"
    if create_parent:
        path.parent.mkdir(parents=True, exist_ok=True)
    return path


def examples_dir(*, create: bool = False) -> Path:
    path = local_app_data_dir(create=create) / "examples"
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def load_settings() -> dict[str, Any]:
    path = settings_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(settings: dict[str, Any]) -> Path:
    path = settings_path(create_parent=True)
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    return path


def should_show_first_run() -> bool:
    return not bool(load_settings().get("first_run_seen"))


def mark_first_run_seen() -> Path:
    settings = load_settings()
    settings["first_run_seen"] = True
    return save_settings(settings)
