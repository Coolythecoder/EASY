from __future__ import annotations

import os
import sys
from pathlib import Path

from . import LANGUAGE_NAME
from .file_types import (
    BYTECODE_EXTENSION,
    BYTECODE_FILE_TYPE,
    LINUX_BYTECODE_MIME,
    LINUX_SOURCE_MIME,
    SOURCE_EXTENSION,
    SOURCE_FILE_TYPE,
    WINDOWS_BYTECODE_PROGID,
    WINDOWS_SOURCE_PROGID,
)
from .resources import resource_path


def default_app_executable() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable)
    return Path(sys.executable)


def default_icon_path() -> Path:
    return resource_path("assets/branding/easy.ico")


def source_open_command(app_executable: Path | None = None) -> str:
    executable = app_executable or default_app_executable()
    if getattr(sys, "frozen", False):
        return f'"{executable}" "%1"'
    return f'"{executable}" -m easylang "%1"'


def bytecode_open_command(app_executable: Path | None = None) -> str:
    return source_open_command(app_executable)


def register_windows_file_associations(
    *,
    app_executable: Path | None = None,
    icon_path: Path | None = None,
) -> None:
    if os.name != "nt":
        raise RuntimeError("Windows file association registration is only available on Windows.")

    import winreg

    executable = app_executable or default_app_executable()
    icon = icon_path or default_icon_path()
    source_command = source_open_command(executable)
    bytecode_command = bytecode_open_command(executable)

    _set_registry_value(winreg, rf"Software\Classes\{SOURCE_EXTENSION}", "", WINDOWS_SOURCE_PROGID)
    _set_registry_value(winreg, rf"Software\Classes\{BYTECODE_EXTENSION}", "", WINDOWS_BYTECODE_PROGID)
    _write_windows_progid(
        winreg,
        WINDOWS_SOURCE_PROGID,
        SOURCE_FILE_TYPE.description,
        source_command,
        icon,
    )
    _write_windows_progid(
        winreg,
        WINDOWS_BYTECODE_PROGID,
        BYTECODE_FILE_TYPE.description,
        bytecode_command,
        icon,
    )


def _write_windows_progid(winreg, progid: str, description: str, command: str, icon_path: Path) -> None:
    base = rf"Software\Classes\{progid}"
    _set_registry_value(winreg, base, "", description)
    _set_registry_value(winreg, base, "FriendlyTypeName", description)
    _set_registry_value(winreg, rf"{base}\DefaultIcon", "", str(icon_path))
    _set_registry_value(winreg, rf"{base}\shell\open\command", "", command)


def _set_registry_value(winreg, key_path: str, name: str, value: str) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def linux_mime_xml() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="{LINUX_SOURCE_MIME}">
    <comment>{SOURCE_FILE_TYPE.description}</comment>
    <glob pattern="*{SOURCE_EXTENSION}"/>
  </mime-type>
  <mime-type type="{LINUX_BYTECODE_MIME}">
    <comment>{BYTECODE_FILE_TYPE.description}</comment>
    <glob pattern="*{BYTECODE_EXTENSION}"/>
  </mime-type>
</mime-info>
"""


def linux_desktop_entry(executable_name: str = "easylang") -> str:
    return f"""[Desktop Entry]
Type=Application
Name={LANGUAGE_NAME} Studio
Comment=Edit and run {LANGUAGE_NAME} source and bytecode files
Exec={executable_name} %f
Icon=easylang
Terminal=false
Categories=Development;Game;
MimeType={LINUX_SOURCE_MIME};{LINUX_BYTECODE_MIME};
"""


def register_file_associations() -> str:
    if os.name == "nt":
        register_windows_file_associations()
        return f"Registered {LANGUAGE_NAME} file associations for {SOURCE_EXTENSION} and {BYTECODE_EXTENSION}."
    if sys.platform == "darwin":
        return "On macOS, E@SY file associations are handled by the packaged app bundle."
    return (
        "On Linux, install the shared MIME XML and desktop entry from packaging/linux, "
        "then run update-mime-database and update-desktop-database for the user."
    )
