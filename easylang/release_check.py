from __future__ import annotations

import importlib
import io
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, TextIO

from . import LANGUAGE_NAME, __version__
from .compiler import compile_source_to_bytecode
from .compiler_config import load_config
from .errors import EasyLangError
from .examples_check import collect_example_results
from .importer import parse_source_with_imports
from .packager import package_project
from .templates import create_project, template_names
from .vm import BytecodeVM


@dataclass(frozen=True)
class ReleaseCheckItem:
    status: str
    name: str
    message: str = ""


def run_release_check(root: Path | None = None, out: TextIO | None = None) -> int:
    stream = out or sys.stdout
    project_root = root or Path.cwd()
    items = collect_release_check_items(project_root)

    print(f"{LANGUAGE_NAME} Release Check {__version__}", file=stream)
    print(file=stream)
    for item in items:
        line = f"[{item.status}] {item.name}"
        if item.message:
            line += f" - {item.message}"
        print(line, file=stream)

    failures = [item for item in items if item.status == "FAIL"]
    warnings = [item for item in items if item.status == "WARN"]
    print(file=stream)
    print("Result:", file=stream)
    if failures:
        print("Not ready for public alpha testing. Fix failed checks first.", file=stream)
        return 1
    if warnings:
        print("Ready for public alpha testing with warnings.", file=stream)
    else:
        print("Ready for public alpha testing.", file=stream)
    return 0


def collect_release_check_items(root: Path) -> list[ReleaseCheckItem]:
    checks: list[Callable[[Path], ReleaseCheckItem]] = [
        check_python_version,
        check_package_imports,
        check_docs_found,
        check_examples_found,
        check_tests_found,
        check_easyconfig_json,
        check_templates_work,
        check_gui_imports,
        check_bytecode_generation,
        check_template_project_bytecode_generation,
        check_vm_execution,
        check_packaging_dry_run,
        check_doctor_data,
        check_readme_alpha_warning,
        check_release_files,
        check_windows_distribution_files,
    ]
    return [check(root) for check in checks]


def ok(name: str, message: str = "") -> ReleaseCheckItem:
    return ReleaseCheckItem("OK", name, message)


def warn(name: str, message: str = "") -> ReleaseCheckItem:
    return ReleaseCheckItem("WARN", name, message)


def fail(name: str, message: str = "") -> ReleaseCheckItem:
    return ReleaseCheckItem("FAIL", name, message)


def check_python_version(_root: Path) -> ReleaseCheckItem:
    if sys.version_info >= (3, 11):
        return ok("Python version", f"{sys.version_info.major}.{sys.version_info.minor}")
    return fail("Python version", "Python 3.11+ is required.")


def check_package_imports(_root: Path) -> ReleaseCheckItem:
    modules = [
        "easylang",
        "easylang.lexer",
        "easylang.parser",
        "easylang.type_checker",
        "easylang.bytecode",
        "easylang.compiler",
        "easylang.vm",
        "easylang.game_runtime",
        "easylang.disassembler",
        "easylang.packager",
        "easylang.resources",
        "easylang.user_paths",
    ]
    if not getattr(sys, "frozen", False):
        modules.extend(["easylang.cli_entry", "easylang.gui_entry"])
    try:
        for module in modules:
            importlib.import_module(module)
    except Exception as error:
        return fail("Package imports", str(error))
    return ok("Package imports")


def check_docs_found(root: Path) -> ReleaseCheckItem:
    required = [
        root / "README.md",
        root / "docs" / "getting-started.md",
        root / "docs" / "language-basics.md",
        root / "docs" / "file-types.md",
        root / "docs" / "iana-media-type-registration.md",
        root / "docs" / "making-games.md",
        root / "docs" / "projects-gui-builds.md",
        root / "docs" / "compiler-tour.md",
        root / "docs" / "troubleshooting.md",
        root / "docs" / "releasing-your-game.md",
        root / "docs" / "public-alpha-notes.md",
        root / "docs" / "showcase-easy-dodge.md",
        root / "docs" / "installing-easy.md",
        root / "docs" / "windows-portable-build.md",
        root / "docs" / "windows-file-association.md",
    ]
    missing = [path.name for path in required if not path.exists()]
    if missing:
        return fail("Docs found", "Missing: " + ", ".join(missing))
    return ok("Docs found")


def check_examples_found(root: Path) -> ReleaseCheckItem:
    examples = root / "examples"
    required = [
        "hello.easy",
        "moving_square.easy",
        "simple_shooter.easy",
        "animation_demo.easy",
        "input_actions_demo.easy",
        "save_data_demo.easy",
        "v05_features.easy",
        "easy_dodge.easy",
    ]
    missing = [name for name in required if not (examples / name).exists()]
    if missing:
        return fail("Examples found", "Missing: " + ", ".join(missing))
    return ok("Examples found")


def check_tests_found(root: Path) -> ReleaseCheckItem:
    return ok("Tests folder") if (root / "tests").exists() else fail("Tests folder", "tests/ missing")


def check_easyconfig_json(root: Path) -> ReleaseCheckItem:
    configs = [root / "easyconfig.json", root / "showcase" / "easy_dodge" / "easyconfig.json"]
    try:
        for config in configs:
            if config.exists():
                data = json.loads(config.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    return fail("easyconfig JSON", f"{config} must contain an object")
    except (OSError, json.JSONDecodeError) as error:
        return fail("easyconfig JSON", str(error))
    return ok("easyconfig JSON")


def check_templates_work(_root: Path) -> ReleaseCheckItem:
    names = template_names()
    if {"blank", "sprite", "shooter", "platformer"} <= set(names):
        return ok("Templates work", ", ".join(names))
    return fail("Templates work", "Expected blank, sprite, shooter, and platformer.")


def check_gui_imports(_root: Path) -> ReleaseCheckItem:
    try:
        importlib.import_module("easylang.gui")
    except Exception as error:
        return fail("GUI imports", str(error))
    return ok("GUI imports")


def check_bytecode_generation(root: Path) -> ReleaseCheckItem:
    results = collect_example_results(root)
    failed = [result for result in results if not result.ok]
    if failed:
        return fail("Bytecode generation works", failed[0].message)
    return ok("Bytecode generation works", f"{len(results)} examples checked")


def check_template_project_bytecode_generation(_root: Path) -> ReleaseCheckItem:
    try:
        with tempfile.TemporaryDirectory() as directory:
            temp_root = Path(directory)
            for template in template_names():
                project = temp_root / f"{template.title()}Game"
                create_project(project, template=template)
                source_path = project / "main.easy"
                source = source_path.read_text(encoding="utf-8")
                program = parse_source_with_imports(source, str(source_path))
                _ = program
                compile_source_to_bytecode(source, str(source_path))
    except Exception as error:
        return fail("Template projects compile to bytecode", str(error))
    return ok("Template projects compile to bytecode")


def check_vm_execution(_root: Path) -> ReleaseCheckItem:
    try:
        output: list[str] = []
        module = compile_source_to_bytecode('print("ok")\n', "release-check.easy")
        BytecodeVM(output=output.append).run(module)
    except Exception as error:
        return fail("Bytecode VM executes", str(error))
    if output != ["ok"]:
        return fail("Bytecode VM executes", f"unexpected output: {output!r}")
    return ok("Bytecode VM executes")


def check_packaging_dry_run(_root: Path) -> ReleaseCheckItem:
    try:
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "PackageDryRun"
            create_project(project, template="sprite")
            output = project / "dist" / "PackageDryRun.easyc"
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text("fake exe", encoding="utf-8")
            package_project(project, skip_build=True)
    except Exception as error:
        return fail("Packaging dry-run works", str(error))
    return ok("Packaging dry-run works")


def check_doctor_data(root: Path) -> ReleaseCheckItem:
    try:
        load_config(root)
    except EasyLangError as error:
        return fail("Doctor data", str(error))
    return ok("Doctor data")


def check_readme_alpha_warning(root: Path) -> ReleaseCheckItem:
    try:
        text = (root / "README.md").read_text(encoding="utf-8").lower()
    except OSError as error:
        return fail("README alpha warning", str(error))
    if "experimental alpha software" in text and "syntax and project files may change" in text:
        return ok("README alpha warning")
    return fail("README alpha warning", "README must clearly state alpha status.")


def check_release_files(root: Path) -> ReleaseCheckItem:
    required = ["CHANGELOG.md", "ROADMAP.md", "LICENSE", "CONTRIBUTING.md", "requirements-dev.txt"]
    missing = [name for name in required if not (root / name).exists()]
    if missing:
        return fail("Release docs", "Missing: " + ", ".join(missing))
    return ok("Release docs")


def check_windows_distribution_files(root: Path) -> ReleaseCheckItem:
    required = [
        root / "tools" / "build_windows_exe.py",
        root / "tools" / "build_windows_portable.py",
        root / "tools" / "clean_build_artifacts.py",
        root / "packaging" / "pyinstaller" / "easy_cli.spec",
        root / "packaging" / "pyinstaller" / "easy_studio.spec",
        root / "packaging" / "inno" / "easy_setup.iss",
        root / "packaging" / "linux" / "easylang.xml",
        root / "packaging" / "linux" / "easylang.desktop",
        root / "packaging" / "macos" / "Info.plist",
        root / "scripts" / "build_windows_exe.bat",
        root / "scripts" / "build_windows_portable.bat",
        root / "scripts" / "setup_check.bat",
        root / "scripts" / "examples_check.bat",
    ]
    missing = [str(path.relative_to(root)) for path in required if not path.exists()]
    if missing:
        return fail("Windows distribution files", "Missing: " + ", ".join(missing))
    return ok("Windows distribution files")


def capture_release_check(root: Path) -> tuple[int, str]:
    output = io.StringIO()
    code = run_release_check(root, output)
    return code, output.getvalue()
