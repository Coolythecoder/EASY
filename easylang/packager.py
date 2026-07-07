from __future__ import annotations

import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from . import LANGUAGE_NAME, __version__
from .bytecode import BYTECODE_EXTENSION
from .compiler_config import CompilerConfig, load_project_config
from .errors import RuntimeError as EasyRuntimeError


BuildProjectFunc = Callable[[Path], int]


@dataclass(frozen=True)
class ReleaseResult:
    release_root: Path
    artifact: Path
    zip_path: Path | None = None
    copied: list[Path] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def executable(self) -> Path:
        return self.artifact


def package_project(
    project_dir: Path,
    *,
    build_func: BuildProjectFunc | None = None,
    skip_build: bool = False,
    clean: bool = False,
    zip_release: bool = False,
    verbose: bool = False,
) -> ReleaseResult:
    config = load_project_config(project_dir)
    project_root = config.project_root or Path(project_dir).resolve()
    entry = _entry_path(config)
    project_name = config.name or entry.stem
    output_artifact = _output_artifact_path(config, project_root, project_name)

    if not skip_build:
        if build_func is None:
            from .main import compile_project_bytecode_file

            if compile_project_bytecode_file(project_root, output_artifact) is None:
                raise EasyRuntimeError("Release packaging stopped because bytecode compilation failed.")
        else:
            result = build_func(project_root)
            if result != 0:
                raise EasyRuntimeError("Release packaging stopped because the project build failed.")

    if not output_artifact.exists():
        if skip_build:
            raise EasyRuntimeError(
                "Cannot package release because --skip-build was used and the "
                f"compiled bytecode file does not exist: {output_artifact}.\n"
                "Build the project first with:\n"
                f"  python -m easylang compile {project_root}\n"
                "or run dist without --skip-build so E@SY can build before packaging.\n"
                "If the build fails, run:\n"
                f"  python -m easylang doctor {project_root}"
            )
        raise EasyRuntimeError(
            f"Cannot package release because the compiled bytecode file does not exist: {output_artifact}."
        )

    release_root = project_root / "dist" / "release" / project_name
    zip_path = project_root / "dist" / f"{project_name}-release.zip"
    if clean:
        if release_root.exists():
            shutil.rmtree(release_root)
        if zip_path.exists():
            zip_path.unlink()

    release_root.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    warnings: list[str] = []

    release_artifact = release_root / f"{project_name}{BYTECODE_EXTENSION}"
    shutil.copy2(output_artifact, release_artifact)
    copied.append(release_artifact)
    _log(verbose, f"Copied bytecode: {release_artifact}")

    if config.assets is not None and config.assets.exists():
        assets_dest = release_root / "assets"
        shutil.copytree(config.assets, assets_dest, dirs_exist_ok=True)
        copied.append(assets_dest)
        _log(verbose, f"Copied assets: {config.assets} -> {assets_dest}")

    readme = release_root / "README.txt"
    readme.write_text(release_readme(project_name), encoding="utf-8")
    copied.append(readme)

    version_file = release_root / "VERSION.txt"
    version_file.write_text(f"{project_name}\nE@SY {__version__}\n", encoding="utf-8")
    copied.append(version_file)

    license_source = find_license_file(project_root)
    if license_source is not None:
        license_dest = release_root / "LICENSE.txt"
        shutil.copy2(license_source, license_dest)
        copied.append(license_dest)

    actual_zip_path: Path | None = None
    if zip_release:
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in release_root.rglob("*"):
                if path.is_file():
                    archive.write(path, path.relative_to(release_root.parent))
        actual_zip_path = zip_path
        _log(verbose, f"Created zip: {zip_path}")

    return ReleaseResult(
        release_root=release_root,
        artifact=release_artifact,
        zip_path=actual_zip_path,
        copied=copied,
        warnings=warnings,
    )


def release_readme(project_name: str) -> str:
    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return (
        f"{project_name}\n"
        f"Built with {LANGUAGE_NAME} {__version__}.\n"
        f"Package created: {built_at}\n\n"
        "How to run:\n"
        f"  easy.exe exec {project_name}{BYTECODE_EXTENSION}\n"
        f"  or: python -m easylang exec {project_name}{BYTECODE_EXTENSION}\n\n"
        "Keep the assets folder next to the executable.\n"
    )


def find_license_file(project_root: Path) -> Path | None:
    package_root = Path(__file__).resolve().parents[1]
    candidates = [
        project_root / "LICENSE",
        project_root / "LICENSE.txt",
        package_root / "LICENSE",
        package_root / "LICENSE.txt",
        Path.cwd() / "LICENSE",
        Path.cwd() / "LICENSE.txt",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _entry_path(config: CompilerConfig) -> Path:
    if config.entry is None:
        raise EasyRuntimeError("Project config is missing required field 'entry'.")
    return config.entry


def _output_artifact_path(config: CompilerConfig, project_root: Path, project_name: str) -> Path:
    if config.output is not None and config.output.suffix.lower() == BYTECODE_EXTENSION:
        return config.output
    return project_root / "dist" / f"{project_name}{BYTECODE_EXTENSION}"


def _log(verbose: bool, message: str) -> None:
    if verbose:
        print(message)
