from __future__ import annotations

import shutil
import sys
from pathlib import Path


def source_project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def bundle_root() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return source_project_root()


def app_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return source_project_root()


def resource_path(relative_path: str | Path) -> Path:
    return bundle_root() / Path(relative_path)


def app_relative_path(relative_path: str | Path) -> Path:
    return app_dir() / Path(relative_path)


def copy_resource_tree(
    relative_path: str | Path,
    destination: Path,
    *,
    overwrite: bool = False,
) -> Path:
    source = resource_path(relative_path)
    if not source.exists():
        raise FileNotFoundError(f"Bundled resource not found: {source}")
    if destination.exists() and overwrite:
        shutil.rmtree(destination)
    if source.is_dir():
        shutil.copytree(source, destination, dirs_exist_ok=True)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return destination
