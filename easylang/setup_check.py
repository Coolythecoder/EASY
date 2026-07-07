from __future__ import annotations

import platform
import sys
from pathlib import Path
from typing import TextIO

from . import LANGUAGE_NAME
from .bytecode import BYTECODE_EXTENSION
from .compiler_config import load_config
from .errors import EasyLangError


def run_setup_check(start: Path | None = None, out: TextIO | None = None) -> int:
    stream = out or sys.stdout
    path = start or Path.cwd()

    print(f"{LANGUAGE_NAME} Setup Check", file=stream)
    print(file=stream)
    print("Python:", file=stream)
    if sys.version_info >= (3, 11):
        print(f"  OK - Python {platform.python_version()} detected.", file=stream)
    else:
        print(f"  Missing - Python 3.11+ is required, found {platform.python_version()}.", file=stream)

    try:
        config = load_config(path)
    except EasyLangError as error:
        print(file=stream)
        print("Project config:", file=stream)
        print(f"  Problem - {error}", file=stream)
        print("  Put easyconfig.json in your project root.", file=stream)
        return 1

    print(file=stream)
    print("Bytecode compiler:", file=stream)
    print(f"  OK - E@SY compiles directly to {BYTECODE_EXTENSION} bytecode.", file=stream)
    print("  OK - game bytecode can run through the experimental Python runtime.", file=stream)
    print("  OK - no C compiler or native toolchain is required for bytecode.", file=stream)

    print(file=stream)
    print("Project config:", file=stream)
    if config.config_path is None:
        print("  No easyconfig.json detected from this folder.", file=stream)
        print("  Put easyconfig.json in your project root for project builds.", file=stream)
    else:
        print(f"  OK - {config.config_path}", file=stream)

    print(file=stream)
    print("Next step:", file=stream)
    doctor_target = f" {path}" if path != Path.cwd() else ""
    print(f"  Run: python -m easylang doctor{doctor_target}", file=stream)
    return 0 if sys.version_info >= (3, 11) else 1
