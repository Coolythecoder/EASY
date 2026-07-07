from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST_WINDOWS = ROOT / "dist" / "windows"
WORK_PATH = ROOT / "build" / "pyinstaller"
SPECS = [
    ROOT / "packaging" / "pyinstaller" / "easy_cli.spec",
    ROOT / "packaging" / "pyinstaller" / "easy_studio.spec",
]
ICON_PATH = ROOT / "assets" / "branding" / "easy.ico"


def package_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def pyinstaller_available() -> bool:
    return package_available("PyInstaller")


def build_windows_executables(*, clean: bool = False) -> int:
    if not pyinstaller_available():
        print("PyInstaller is not installed.")
        print("Install it with:")
        print("pip install -r requirements-dev.txt")
        return 1
    if not package_available("customtkinter"):
        print("CustomTkinter is not installed.")
        print("Install it with:")
        print("pip install -r requirements-dev.txt")
        return 1

    if not ICON_PATH.exists():
        print(f"Warning: icon not found, building without custom icon: {ICON_PATH}")

    DIST_WINDOWS.mkdir(parents=True, exist_ok=True)
    WORK_PATH.mkdir(parents=True, exist_ok=True)

    for spec in SPECS:
        command = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--distpath",
            str(DIST_WINDOWS),
            "--workpath",
            str(WORK_PATH),
        ]
        if clean:
            command.append("--clean")
        command.append(str(spec))
        print("Running:", " ".join(command))
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode != 0:
            return result.returncode
    print(f"Built Windows executables in {DIST_WINDOWS}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build easy.exe and E@SY Studio.exe with PyInstaller.")
    parser.add_argument("--clean", action="store_true", help="Ask PyInstaller to clean cached build files.")
    args = parser.parse_args(argv)
    return build_windows_executables(clean=args.clean)


if __name__ == "__main__":
    raise SystemExit(main())
