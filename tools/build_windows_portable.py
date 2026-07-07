from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from easylang import __version__

VERSION = __version__
PORTABLE_NAME = f"EASY-v{VERSION}-windows-portable"
DIST_WINDOWS = ROOT / "dist" / "windows"
RELEASES_DIR = ROOT / "dist" / "releases"
PORTABLE_ROOT = RELEASES_DIR / PORTABLE_NAME
ZIP_PATH = RELEASES_DIR / f"{PORTABLE_NAME}.zip"


def portable_readme() -> str:
    return """E@SY Portable for Windows

How to start:
  1. Double-click E@SY Studio.exe to open the GUI.
  2. Use easy.exe from a terminal for command-line work.
  3. Run easy setup-check to check your setup.
  4. Run easy doctor for technical diagnostics.

The current compiler writes .easyc bytecode and runs it in the E@SY VM. No C
compiler or native toolchain install is required for the bytecode compiler path.
"""


def ensure_executable(source: Path, destination: Path, *, dry_run: bool) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.exists():
        shutil.copy2(source, destination)
        return
    if dry_run:
        destination.write_text(f"Dry-run placeholder for {destination.name}\n", encoding="utf-8")
        return
    raise FileNotFoundError(
        f"Missing {source}. Build executables first with: python tools/build_windows_exe.py"
    )


def copy_optional_file(name: str, destination_root: Path) -> None:
    source = ROOT / name
    if source.exists():
        shutil.copy2(source, destination_root / name)


def copy_tree_if_exists(name: str, destination_root: Path) -> None:
    source = ROOT / name
    if source.exists():
        shutil.copytree(
            source,
            destination_root / name,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "build", "dist"),
        )


def write_portable_scripts(destination_root: Path) -> None:
    scripts = destination_root / "scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    wrappers = {
        "run_gui.bat": '@echo off\r\n"%~dp0..\\E@SY Studio.exe"\r\n',
        "doctor.bat": '@echo off\r\n"%~dp0..\\easy.exe" doctor %*\r\n',
        "setup_check.bat": '@echo off\r\n"%~dp0..\\easy.exe" setup-check %*\r\n',
        "examples_check.bat": '@echo off\r\n"%~dp0..\\easy.exe" examples-check %*\r\n',
    }
    for name, text in wrappers.items():
        (scripts / name).write_text(text, encoding="utf-8")


def create_zip(source_root: Path, zip_path: Path) -> Path:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in source_root.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(source_root.parent))
    return zip_path


def build_portable_zip(*, dry_run: bool = False, clean: bool = True) -> Path:
    if clean and PORTABLE_ROOT.exists():
        shutil.rmtree(PORTABLE_ROOT)
    PORTABLE_ROOT.mkdir(parents=True, exist_ok=True)

    ensure_executable(DIST_WINDOWS / "easy.exe", PORTABLE_ROOT / "easy.exe", dry_run=dry_run)
    ensure_executable(
        DIST_WINDOWS / "E@SY Studio.exe",
        PORTABLE_ROOT / "E@SY Studio.exe",
        dry_run=dry_run,
    )

    (PORTABLE_ROOT / "README.txt").write_text(portable_readme(), encoding="utf-8")
    (PORTABLE_ROOT / "VERSION.txt").write_text(f"E@SY {VERSION}\n", encoding="utf-8")
    if (ROOT / "LICENSE").exists():
        shutil.copy2(ROOT / "LICENSE", PORTABLE_ROOT / "LICENSE.txt")
    else:
        (PORTABLE_ROOT / "LICENSE.txt").write_text("Add project licence text here.\n", encoding="utf-8")

    for name in ("CHANGELOG.md", "ROADMAP.md"):
        copy_optional_file(name, PORTABLE_ROOT)
    for name in ("docs", "examples"):
        copy_tree_if_exists(name, PORTABLE_ROOT)

    write_portable_scripts(PORTABLE_ROOT)

    ZIP_PATH.parent.mkdir(parents=True, exist_ok=True)
    create_zip(PORTABLE_ROOT, ZIP_PATH)
    print(f"Created portable folder: {PORTABLE_ROOT}")
    print(f"Created portable zip: {ZIP_PATH}")
    return ZIP_PATH


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the E@SY Windows portable ZIP.")
    parser.add_argument("--dry-run", action="store_true", help="Create placeholder exe files if PyInstaller output is missing.")
    parser.add_argument("--no-clean", action="store_true", help="Keep the existing portable folder before copying files.")
    args = parser.parse_args(argv)
    try:
        build_portable_zip(dry_run=args.dry_run, clean=not args.no_clean)
    except OSError as error:
        print(f"E@SY packaging error: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
