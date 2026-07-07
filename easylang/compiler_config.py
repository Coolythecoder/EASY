from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import RuntimeError as EasyRuntimeError
from .input_actions import normalize_input_actions


CONFIG_FILENAME = "easyconfig.json"
SUPPORTED_CONFIG_FIELDS = {
    "name",
    "entry",
    "output",
    "assets",
    "build",
    "input_actions",
}


@dataclass(frozen=True)
class CompilerConfig:
    name: str | None = None
    entry: Path | None = None
    output: Path | None = None
    assets: Path | None = None
    build: Path | None = None
    input_actions: dict[str, list[str]] | None = None
    config_path: Path | None = None
    project_root: Path | None = None


def load_config(start: Path | None = None) -> CompilerConfig:
    config_path = find_config(start or Path.cwd())
    data: dict[str, Any] = {}
    if config_path is not None:
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except OSError as error:
            raise EasyRuntimeError(f"Could not read {config_path}: {error}") from error
        except json.JSONDecodeError as error:
            raise EasyRuntimeError(f"Invalid {CONFIG_FILENAME}: {error.msg}") from error
        if not isinstance(data, dict):
            raise EasyRuntimeError(f"{CONFIG_FILENAME} must contain a JSON object.")
        unsupported = sorted(set(data) - SUPPORTED_CONFIG_FIELDS)
        if unsupported:
            fields = ", ".join(unsupported)
            raise EasyRuntimeError(f"Unsupported {CONFIG_FILENAME} field(s): {fields}.")

    project_root = config_path.parent if config_path is not None else None
    name = _optional_string(data, "name")
    entry = _optional_path(data, "entry", project_root)
    output = _optional_path(data, "output", project_root)
    assets = _optional_path(data, "assets", project_root)
    build = _optional_path(data, "build", project_root)
    input_actions = normalize_input_actions(data.get("input_actions"))

    return CompilerConfig(
        name=name,
        entry=entry,
        output=output,
        assets=assets,
        build=build,
        input_actions=input_actions,
        config_path=config_path,
        project_root=project_root,
    )


def load_project_config(project_dir: Path) -> CompilerConfig:
    config_path = project_dir.resolve() / CONFIG_FILENAME
    if not config_path.exists():
        raise EasyRuntimeError(
            f"Missing {CONFIG_FILENAME} in project folder {project_dir}."
        )
    return load_config(config_path)


def find_config(start: Path) -> Path | None:
    current = start.resolve()
    if current.is_file():
        current = current.parent

    while True:
        candidate = current / CONFIG_FILENAME
        if candidate.exists():
            return candidate
        if current.parent == current:
            return None
        current = current.parent


def _optional_string(data: dict[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise EasyRuntimeError(f"{CONFIG_FILENAME} field '{key}' must be a string.")
    return value


def _optional_path(data: dict[str, Any], key: str, root: Path | None) -> Path | None:
    value = data.get(key)
    return _optional_path_value(value, root, key)


def _optional_path_value(
    value: Any,
    root: Path | None,
    key: str | None = None,
) -> Path | None:
    if value is None:
        return None
    if not isinstance(value, str):
        if key is None:
            raise EasyRuntimeError(f"{CONFIG_FILENAME} path fields must be strings.")
        raise EasyRuntimeError(f"{CONFIG_FILENAME} field '{key}' must be a string path.")
    path = Path(value)
    if not path.is_absolute() and root is not None:
        path = root / path
    return path
