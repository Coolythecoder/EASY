from __future__ import annotations

import argparse
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    ROOT / "build" / "pyinstaller",
    ROOT / "dist" / "windows",
    ROOT / "dist" / "releases",
]


def clean_build_artifacts(*, dry_run: bool = False) -> int:
    for target in TARGETS:
        resolved = target.resolve()
        if ROOT.resolve() not in resolved.parents and resolved != ROOT.resolve():
            print(f"Refusing to remove path outside project: {resolved}")
            return 1
        if not target.exists():
            continue
        if dry_run:
            print(f"Would remove {target}")
        else:
            shutil.rmtree(target)
            print(f"Removed {target}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Remove E@SY Windows packaging build artifacts.")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be removed.")
    args = parser.parse_args(argv)
    return clean_build_artifacts(dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
