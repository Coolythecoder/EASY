from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit


SOURCE_EXTENSION = ".easy"
SOURCE_MIME = "text/vnd.easylang.source; charset=utf-8"
SOURCE_MIME_BASE = "text/vnd.easylang.source"

BYTECODE_EXTENSION = ".easyc"
BYTECODE_MIME = "application/vnd.easylang.bytecode+json"
BYTECODE_MAGIC = "EASYBC"

WINDOWS_SOURCE_PROGID = "EasyLang.Source.1"
WINDOWS_BYTECODE_PROGID = "EasyLang.Bytecode.1"

MACOS_SOURCE_UTI = "com.easylang.source"
MACOS_BYTECODE_UTI = "com.easylang.bytecode"

LINUX_SOURCE_MIME = SOURCE_MIME_BASE
LINUX_BYTECODE_MIME = BYTECODE_MIME

SOURCE_FILE_DIALOG_LABEL = "E@SY Source Files"
BYTECODE_FILE_DIALOG_LABEL = "E@SY Compiled Files"


@dataclass(frozen=True)
class EasyFileType:
    extension: str
    mime: str
    description: str
    windows_progid: str
    macos_uti: str
    linux_mime: str


SOURCE_FILE_TYPE = EasyFileType(
    SOURCE_EXTENSION,
    SOURCE_MIME,
    "E@SY Source File",
    WINDOWS_SOURCE_PROGID,
    MACOS_SOURCE_UTI,
    LINUX_SOURCE_MIME,
)

BYTECODE_FILE_TYPE = EasyFileType(
    BYTECODE_EXTENSION,
    BYTECODE_MIME,
    "E@SY Compiled Game",
    WINDOWS_BYTECODE_PROGID,
    MACOS_BYTECODE_UTI,
    LINUX_BYTECODE_MIME,
)


def is_source_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() == SOURCE_EXTENSION


def is_bytecode_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() == BYTECODE_EXTENSION


def classify_easy_file(path: str | Path) -> str | None:
    if is_source_file(path):
        return "source"
    if is_bytecode_file(path):
        return "bytecode"
    return None


def open_file_dialog_filters() -> list[tuple[str, str]]:
    return [
        (f"{SOURCE_FILE_DIALOG_LABEL} (*{SOURCE_EXTENSION})", f"*{SOURCE_EXTENSION}"),
        (f"{BYTECODE_FILE_DIALOG_LABEL} (*{BYTECODE_EXTENSION})", f"*{BYTECODE_EXTENSION}"),
        ("All Files (*)", "*.*"),
    ]


def save_source_dialog_filters() -> list[tuple[str, str]]:
    return [
        (f"{SOURCE_FILE_DIALOG_LABEL} (*{SOURCE_EXTENSION})", f"*{SOURCE_EXTENSION}"),
        ("All Files (*)", "*.*"),
    ]


def content_headers_for_path(path: str | Path) -> dict[str, str]:
    url_path = unquote(urlsplit(str(path)).path)
    suffix = Path(url_path).suffix.lower()
    if suffix == SOURCE_EXTENSION:
        return {
            "Content-Type": SOURCE_MIME,
            "X-Content-Type-Options": "nosniff",
        }
    if suffix == BYTECODE_EXTENSION:
        return {
            "Content-Type": BYTECODE_MIME,
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "attachment",
        }
    return {}
