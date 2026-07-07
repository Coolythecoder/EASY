from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from . import LANGUAGE_NAME
from .ast_nodes import GameDeclaration
from .compiler import compile_source_to_bytecode
from .errors import EasyLangError
from .importer import parse_source_with_imports
from .interpreter import Interpreter
from .resources import resource_path
from .vm import BytecodeVM


@dataclass(frozen=True)
class ExampleCheckResult:
    path: Path
    action: str
    ok: bool
    message: str = ""


def check_example(path: Path) -> ExampleCheckResult:
    try:
        source = path.read_text(encoding="utf-8")
        program = parse_source_with_imports(source, str(path))
        is_game = any(isinstance(statement, GameDeclaration) for statement in program.statements)
        module = compile_source_to_bytecode(source, str(path))
        if is_game:
            BytecodeVM(game_runtime_options={"headless": True, "max_frames": 1}).run(module)
            return ExampleCheckResult(path, "bytecode game runtime checked", True)

        output: list[str] = []
        Interpreter(str(path), source, output=output.append).interpret(program)
        vm_output: list[str] = []
        BytecodeVM(output=vm_output.append).run(module)
        if output != vm_output:
            return ExampleCheckResult(path, "failed", False, "interpreter and VM output differ")
        return ExampleCheckResult(path, "interpreted and bytecode executed", True)
    except (OSError, EasyLangError) as error:
        return ExampleCheckResult(path, "failed", False, str(error))


def collect_example_results(root: Path | None = None) -> list[ExampleCheckResult]:
    project_root = root or resource_path(".")
    examples_dir = project_root / "examples"
    if not examples_dir.exists():
        return [
            ExampleCheckResult(
                examples_dir,
                "failed",
                False,
                f"Examples folder does not exist: {examples_dir}",
            )
        ]
    return [check_example(path) for path in sorted(examples_dir.glob("*.easy"))]


def run_examples_check(root: Path | None = None, out: TextIO | None = None) -> int:
    import sys

    stream = out or sys.stdout
    results = collect_example_results(root)
    print(f"{LANGUAGE_NAME} Examples Check", file=stream)
    print(file=stream)
    for result in results:
        status = "OK" if result.ok else "FAIL"
        relative = result.path.name if result.path.suffix == ".easy" else str(result.path)
        line = f"[{status}] {relative} - {result.action}"
        if result.message:
            line += f": {result.message}"
        print(line, file=stream)
    passed = sum(1 for result in results if result.ok)
    total = len(results)
    print(file=stream)
    print(f"{total} examples checked, {passed} passed.", file=stream)
    return 0 if passed == total else 1
