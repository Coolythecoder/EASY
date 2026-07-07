from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    package_dir = Path(__file__).resolve().parent
    project_dir = package_dir.parent
    for entry in list(sys.path):
        try:
            if Path(entry or ".").resolve() == package_dir:
                sys.path.remove(entry)
        except OSError:
            pass
    sys.path.insert(0, str(project_dir))

import argparse
import platform
import shutil
import shlex
from dataclasses import fields, is_dataclass

if __package__ in (None, ""):
    from easylang import LANGUAGE_NAME, SOURCE_EXTENSION, __version__
    from easylang.assets import format_asset_scan, scan_asset_folder, validate_asset_path
    from easylang.ast_nodes import FunctionCall, GameDeclaration, StringLiteral, VariableExpr
    from easylang.bytecode import load_bytecode, save_bytecode
    from easylang.compiler import compile_source_to_bytecode
    from easylang.compiler_config import CompilerConfig, load_config, load_project_config
    from easylang.disassembler import disassemble_file
    from easylang.errors import EasyLangError, ParserError
    from easylang.file_associations import register_file_associations
    from easylang.file_types import BYTECODE_EXTENSION, classify_easy_file
    from easylang.interpreter import Interpreter
    from easylang.importer import parse_source_with_imports
    from easylang.lexer import Lexer
    from easylang.packager import package_project
    from easylang.parser import Parser
    from easylang.templates import create_project, template_names, available_templates
    from easylang.vm import BytecodeVM
else:
    from . import LANGUAGE_NAME, SOURCE_EXTENSION, __version__
    from .assets import format_asset_scan, scan_asset_folder, validate_asset_path
    from .ast_nodes import FunctionCall, GameDeclaration, StringLiteral, VariableExpr
    from .bytecode import load_bytecode, save_bytecode
    from .compiler import compile_source_to_bytecode
    from .compiler_config import CompilerConfig, load_config, load_project_config
    from .disassembler import disassemble_file
    from .errors import EasyLangError, ParserError
    from .file_associations import register_file_associations
    from .file_types import BYTECODE_EXTENSION, classify_easy_file
    from .interpreter import Interpreter
    from .importer import parse_source_with_imports
    from .lexer import Lexer
    from .packager import package_project
    from .parser import Parser
    from .templates import create_project, template_names, available_templates
    from .vm import BytecodeVM


BUILD_DIR = Path("build")


def parse_source(source: str, filename: str = "<stdin>"):
    return parse_source_with_imports(source, filename)


def run_source(
    source: str,
    filename: str = "<stdin>",
    interpreter: Interpreter | None = None,
) -> object:
    program = parse_source(source, filename)
    if interpreter is None:
        interpreter = Interpreter(filename, source)
    else:
        interpreter.set_source(filename, source)
    return interpreter.interpret(program)


def run_file(path: Path) -> int:
    if not ensure_extension(path, SOURCE_EXTENSION):
        return 1

    source = read_source_file(path)
    if source is None:
        return 1

    try:
        run_source(source, str(path))
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


def compile_bytecode_file(
    path: Path,
    output_path: Path | None = None,
    *,
    config: CompilerConfig | None = None,
    validate_assets: bool = False,
) -> Path | None:
    if path.is_dir():
        return compile_project_bytecode_file(path, output_path)

    if not ensure_extension(path, SOURCE_EXTENSION):
        return None

    source = read_source_file(path)
    if source is None:
        return None

    try:
        config = config or load_config(path)
        program = parse_source(source, str(path))
        warn_about_bytecode_game(program)
        module = compile_source_to_bytecode(
            source,
            str(path),
            input_actions=config.input_actions,
        )
        bytecode_path = output_path or default_bytecode_path(path)
        save_bytecode(module, bytecode_path)
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return None

    print(f"{LANGUAGE_NAME} compiled {path} -> {bytecode_path}")
    return bytecode_path


def compile_file(path: Path, output_path: Path | None = None) -> int:
    return 0 if compile_bytecode_file(path, output_path) is not None else 1


def exec_bytecode_file(path: Path, *, headless: bool = False, frames: int | None = None) -> int:
    if not ensure_extension(path, BYTECODE_EXTENSION):
        return 1
    try:
        module = load_bytecode(path)
        options: dict[str, object] = {}
        if headless or frames is not None:
            options["headless"] = True
        if frames is not None:
            options["max_frames"] = frames
        BytecodeVM(bytecode_path=path, game_runtime_options=options).run(module)
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


def disassemble_bytecode_file(path: Path) -> int:
    if not ensure_extension(path, BYTECODE_EXTENSION):
        return 1
    try:
        disassemble_file(path, sys.stdout)
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


def build_file(path: Path, output_path: Path | None = None, *, verbose: bool = False) -> int:
    _ = verbose
    return compile_file(path, output_path)


def compile_project_bytecode_file(project_dir: Path, output_path: Path | None = None) -> Path | None:
    try:
        config = load_project_config(project_dir)
        entry_path = project_entry_path(config)
        bytecode_path = output_path or project_bytecode_path(config, entry_path)
        return compile_bytecode_file(
            entry_path,
            bytecode_path,
            config=config,
            validate_assets=True,
        )
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return None


def build_project(
    project_dir: Path,
    output_path: Path | None = None,
    *,
    verbose: bool = False,
) -> int:
    _ = verbose
    return compile_file(project_dir, output_path)


def doctor(start: Path | None = None) -> int:
    try:
        config = load_config(start or Path.cwd())
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return 1

    print(f"{LANGUAGE_NAME} version: {__version__}")
    print(f"Python version: {platform.python_version()}")
    print(f"OS: {platform.platform()}")
    print("Compiler backend: E@SY bytecode VM")
    print(f"Bytecode extension: {BYTECODE_EXTENSION}")
    print("Game runtime: experimental Python window runtime")
    print(f"Project config: {'detected at ' + str(config.config_path) if config.config_path else 'not detected'}")
    print(f"Configured entry file: {config.entry or 'not configured'}")
    print(f"Configured asset folder: {config.assets or 'not configured'}")
    print(asset_doctor_summary(config, start or Path.cwd()))
    print(f"Configured build folder: {config.build or default_build_dir(config)}")
    print(f"Configured output path: {config.output or 'not configured'}")
    print(
        "Configured input actions: "
        f"{', '.join(sorted(config.input_actions or {})) if config.input_actions else 'defaults'}"
    )
    print("Native C backend: removed")
    return 0


def assets_command(start: Path) -> int:
    try:
        config = load_config(start)
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return 1
    print(format_asset_scan(scan_asset_folder(config.assets)))
    print(asset_reference_summary(config, start))
    return 0


def templates_command() -> int:
    print(f"{LANGUAGE_NAME} project templates:")
    for name, spec in available_templates().items():
        print(f"  {name:<10} {spec.description}")
    return 0


def new_project_command(project: Path, *, template: str, force: bool = False) -> int:
    try:
        created = create_project(project, template=template, force=force)
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{LANGUAGE_NAME} created project {created} using template '{template}'.")
    print(f"Next: python -m easylang compile {created}")
    return 0


def dist_project(
    project_dir: Path,
    *,
    skip_build: bool = False,
    clean: bool = False,
    zip_release: bool = False,
    verbose: bool = False,
) -> int:
    try:
        result = package_project(
            project_dir,
            skip_build=skip_build,
            clean=clean,
            zip_release=zip_release,
            verbose=verbose,
        )
    except EasyLangError as error:
        print(error, file=sys.stderr)
        return 1
    for warning in result.warnings:
        print(f"{LANGUAGE_NAME} warning: {warning}", file=sys.stderr)
    print(f"{LANGUAGE_NAME} {__version__} packaged release: {result.release_root}")
    if result.zip_path is not None:
        print(f"{LANGUAGE_NAME} {__version__} packaged zip: {result.zip_path}")
    return 0


def setup_check_command(start: Path | None = None) -> int:
    from easylang.setup_check import run_setup_check

    return run_setup_check(start)


def examples_check_command(root: Path | None = None) -> int:
    from easylang.examples_check import run_examples_check

    return run_examples_check(root)


def release_check_command(root: Path | None = None) -> int:
    from easylang.release_check import run_release_check

    return run_release_check(root)


def gui(path: Path | None = None) -> int:
    try:
        from easylang.gui import launch_gui
    except ImportError as error:
        print(f"{LANGUAGE_NAME} error: GUI support is unavailable: {error}", file=sys.stderr)
        return 1
    return launch_gui(path)


def open_associated_file(path: Path) -> int:
    kind = classify_easy_file(path)
    if kind == "source":
        return gui(path)
    if kind == "bytecode":
        return exec_bytecode_file(path)
    print(
        f"{LANGUAGE_NAME} error: Expected {SOURCE_EXTENSION} or {BYTECODE_EXTENSION} file.",
        file=sys.stderr,
    )
    return 1


def register_file_types_command() -> int:
    try:
        print(register_file_associations())
    except Exception as error:
        print(f"{LANGUAGE_NAME} error: Could not register file associations: {error}", file=sys.stderr)
        return 1
    return 0


def default_bytecode_path(source_path: Path) -> Path:
    return source_path.with_suffix(BYTECODE_EXTENSION)


def default_build_bytecode_path(source_path: Path) -> Path:
    return BUILD_DIR / f"{source_path.stem}{BYTECODE_EXTENSION}"


def default_build_dir(config: CompilerConfig) -> Path:
    return config.build or ((config.project_root or Path.cwd()) / BUILD_DIR)


def project_entry_path(config: CompilerConfig) -> Path:
    if config.entry is None:
        raise EasyLangError("Project config is missing required field 'entry'.")
    if not config.entry.exists():
        raise EasyLangError(f"Entry file does not exist: {config.entry}.")
    if not ensure_extension(config.entry, SOURCE_EXTENSION):
        raise EasyLangError(f"Entry file must use the {SOURCE_EXTENSION} extension.")
    return config.entry


def project_bytecode_path(config: CompilerConfig, entry_path: Path) -> Path:
    return default_build_dir(config) / f"{entry_path.stem}{BYTECODE_EXTENSION}"


def project_output_path(config: CompilerConfig, entry_path: Path) -> Path:
    if config.output is not None and config.output.suffix.lower() == BYTECODE_EXTENSION:
        return config.output
    name = config.name or entry_path.stem
    return (config.project_root or Path.cwd()) / "dist" / f"{name}{BYTECODE_EXTENSION}"


def default_exe_path(source_path: Path) -> Path:
    return source_path.with_suffix(BYTECODE_EXTENSION)


def asset_output_prefix(config: CompilerConfig) -> str:
    return (config.assets.name if config.assets is not None else "assets") or "assets"


def copy_project_assets(config: CompilerConfig, output_path: Path) -> None:
    if config.assets is None or not config.assets.exists():
        return
    output_path.parent.mkdir(parents=True, exist_ok=True)
    destination = output_path.parent / asset_output_prefix(config)
    if destination.resolve() == config.assets.resolve():
        return
    shutil.copytree(config.assets, destination, dirs_exist_ok=True)
    print(f"{LANGUAGE_NAME} copied assets {config.assets} -> {destination}")


def warn_about_missing_assets(config: CompilerConfig, program: object) -> None:
    if config.assets is None or config.assets.exists():
        return
    references = collect_asset_references(program)
    if references:
        return
    print(
        f"{LANGUAGE_NAME} warning: Asset folder is configured but does not exist: {config.assets}",
        file=sys.stderr,
    )


def warn_about_bytecode_game(program: object) -> None:
    _ = program


def collect_asset_references(node: object) -> list[str]:
    references: list[str] = []

    def visit(value: object) -> None:
        if isinstance(value, FunctionCall) and isinstance(value.callee, VariableExpr):
            if value.callee.name == "asset" and value.arguments:
                argument = value.arguments[0]
                if isinstance(argument, StringLiteral):
                    references.append(argument.value)
        if isinstance(value, list):
            for item in value:
                visit(item)
            return
        if is_dataclass(value):
            for field in fields(value):
                visit(getattr(value, field.name))

    visit(node)
    return references


def asset_doctor_summary(config: CompilerConfig, start: Path) -> str:
    scan = scan_asset_folder(config.assets)
    lines = [
        f"Assets folder path: {config.assets or 'not configured'}",
        f"Assets folder exists: {'yes' if scan.exists else 'no'}",
        f"Supported texture files: {scan.texture_count}",
        f"Supported tilemap files: {scan.tilemap_count}",
        f"Supported font files: {scan.font_count}",
        f"Supported sound files: {scan.sound_count}",
        f"Supported music files: {scan.music_count}",
        f"Unsupported asset files: {scan.unsupported_count}",
        asset_reference_summary(config, start),
    ]
    return "\n".join(lines)


def asset_reference_summary(config: CompilerConfig, start: Path) -> str:
    program = None
    source_path = config.entry if config.entry is not None else (start if start.is_file() else None)
    if source_path is not None and source_path.exists() and source_path.suffix.lower() == SOURCE_EXTENSION:
        try:
            program = parse_source(source_path.read_text(encoding="utf-8"), str(source_path))
        except (OSError, EasyLangError):
            program = None

    references = collect_asset_references(program) if program is not None else []
    if not references:
        return "Referenced assets: none detected"

    lines = ["Referenced assets:"]
    for raw_path in references:
        try:
            relative = validate_asset_path(raw_path)
        except ValueError as error:
            lines.append(f"  {raw_path}: invalid ({error})")
            continue
        asset_path = config.assets / Path(*relative.split("/")) if config.assets is not None else None
        if asset_path is not None and asset_path.exists():
            lines.append(f"  {relative}: found")
        else:
            lines.append(f"  {relative}: missing")
    return "\n".join(lines)


def path_status(path: Path | None, required_file: str | None = None) -> str:
    if path is None:
        return "not configured"
    if not path.exists():
        return f"{path} (missing)"
    if required_file is not None and not (path / required_file).exists():
        return f"{path} (missing {required_file})"
    return f"{path} (ok)"


def ensure_extension(path: Path, extension: str) -> bool:
    if path.suffix.lower() == extension:
        return True
    print(f"{LANGUAGE_NAME} error: Only {extension} files are supported.", file=sys.stderr)
    return False


def read_source_file(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"{LANGUAGE_NAME} error: Could not read {path}: {error}", file=sys.stderr)
        return None


def repl() -> int:
    print(f"{LANGUAGE_NAME} {__version__}")
    print("Bytecode compiler language.")
    print("Commands:")
    print("  run <file.easy>")
    print("  compile <file.easy>")
    print("  exec <file.easyc>")
    print("  dis <file.easyc>")
    print("  gui")
    print("  doctor")
    print("  setup-check")
    print("  examples-check")
    print("  release-check")
    print("  assets <project-or-file>")
    print("  templates")
    print("  dist <project>")
    print("  exit")

    interpreter = Interpreter()
    buffer: list[str] = []

    while True:
        prompt = "... " if buffer else "> "
        try:
            line = input(prompt)
        except EOFError:
            if buffer:
                _run_repl_buffer(buffer, interpreter, wait_for_more=False)
            print()
            break
        except KeyboardInterrupt:
            print()
            buffer.clear()
            continue

        if not buffer and line.strip() in {"exit", "quit"}:
            break

        if not buffer and handle_repl_command(line):
            continue

        buffer.append(line)
        source = "\n".join(buffer) + "\n"

        if _open_delimiters(source) > 0:
            continue

        if _run_repl_buffer(buffer, interpreter, wait_for_more=True):
            buffer.clear()

    return 0


def handle_repl_command(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False

    try:
        parts = shlex.split(stripped)
    except ValueError as error:
        print(f"{LANGUAGE_NAME} error: {error}", file=sys.stderr)
        return True

    if not parts or parts[0] not in {
        "run",
        "compile",
        "exec",
        "dis",
        "gui",
        "doctor",
        "setup-check",
        "examples-check",
        "release-check",
        "assets",
        "templates",
        "dist",
    }:
        return False

    command = parts[0]
    if command == "gui":
        if len(parts) != 1:
            print(f"{LANGUAGE_NAME} error: Expected 'gui'.", file=sys.stderr)
        else:
            gui()
        return True

    if command == "doctor":
        if len(parts) > 2:
            print(f"{LANGUAGE_NAME} error: Expected 'doctor [project-or-file]'.", file=sys.stderr)
        else:
            doctor(Path(parts[1]) if len(parts) == 2 else None)
        return True

    if command == "setup-check":
        if len(parts) > 2:
            print(f"{LANGUAGE_NAME} error: Expected 'setup-check [project-or-file]'.", file=sys.stderr)
        else:
            setup_check_command(Path(parts[1]) if len(parts) == 2 else None)
        return True

    if command == "examples-check":
        if len(parts) != 1:
            print(f"{LANGUAGE_NAME} error: Expected 'examples-check'.", file=sys.stderr)
        else:
            examples_check_command()
        return True

    if command == "release-check":
        if len(parts) != 1:
            print(f"{LANGUAGE_NAME} error: Expected 'release-check'.", file=sys.stderr)
        else:
            release_check_command()
        return True

    if command == "assets":
        if len(parts) != 2:
            print(f"{LANGUAGE_NAME} error: Expected 'assets <project-or-file>'.", file=sys.stderr)
        else:
            assets_command(Path(parts[1]))
        return True

    if command == "templates":
        if len(parts) != 1:
            print(f"{LANGUAGE_NAME} error: Expected 'templates'.", file=sys.stderr)
        else:
            templates_command()
        return True

    if command == "dist":
        if len(parts) != 2:
            print(f"{LANGUAGE_NAME} error: Expected 'dist <project>'.", file=sys.stderr)
        else:
            dist_project(Path(parts[1]), skip_build=True)
        return True

    if len(parts) != 2:
        expected = "<file.easyc>" if command in {"exec", "dis"} else "<file.easy>"
        print(f"{LANGUAGE_NAME} error: Expected '{command} {expected}'.", file=sys.stderr)
        return True

    path = Path(parts[1])
    if command == "run":
        run_file(path)
    elif command == "compile":
        compile_file(path)
    elif command == "exec":
        exec_bytecode_file(path)
    else:
        disassemble_bytecode_file(path)
    return True


def _run_repl_buffer(
    buffer: list[str],
    interpreter: Interpreter,
    *,
    wait_for_more: bool,
) -> bool:
    source = "\n".join(buffer) + "\n"
    try:
        run_source(source, "<stdin>", interpreter)
    except ParserError as error:
        if wait_for_more and _is_incomplete_repl_input(error):
            return False
        print(error, file=sys.stderr)
    except EasyLangError as error:
        print(error, file=sys.stderr)
    return True


def _open_delimiters(source: str) -> int:
    depth = 0
    in_string = False
    escaped = False
    i = 0
    while i < len(source):
        char = source[i]
        next_char = source[i + 1] if i + 1 < len(source) else ""

        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == "/" and next_char == "/":
            while i < len(source) and source[i] != "\n":
                i += 1
            continue
        elif char == '"':
            in_string = True
        elif char in "{(":
            depth += 1
        elif char in "})":
            depth -= 1
        i += 1
    return depth


def _is_incomplete_repl_input(error: ParserError) -> bool:
    return error.message in {
        "Expected '{' after if condition.",
        "Expected '{' after while condition.",
        "Expected '{' before function body.",
        "Expected '{' after 'else'.",
        "Expected '{' after game name.",
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=LANGUAGE_NAME,
        description=f"Run, compile bytecode, execute bytecode, or launch the GUI for {LANGUAGE_NAME}.",
    )
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Interpret a .easy source file.")
    run_parser.add_argument("file", help=f"{LANGUAGE_NAME} source file ending in {SOURCE_EXTENSION}.")

    compile_parser = subparsers.add_parser("compile", help="Compile a .easy source file to bytecode.")
    compile_parser.add_argument("file", help=f"{LANGUAGE_NAME} source file ending in {SOURCE_EXTENSION}.")
    compile_parser.add_argument("-o", "--output", help=f"Output {BYTECODE_EXTENSION} file path.")

    exec_parser = subparsers.add_parser("exec", help="Run a compiled .easyc bytecode file.")
    exec_parser.add_argument("file", help=f"{LANGUAGE_NAME} bytecode file ending in {BYTECODE_EXTENSION}.")
    exec_parser.add_argument(
        "--headless",
        action="store_true",
        help="Run game bytecode without opening a window.",
    )
    exec_parser.add_argument(
        "--frames",
        type=int,
        help="Run this many game frames in headless mode.",
    )

    dis_parser = subparsers.add_parser("dis", help="Disassemble a compiled .easyc bytecode file.")
    dis_parser.add_argument("file", help=f"{LANGUAGE_NAME} bytecode file ending in {BYTECODE_EXTENSION}.")

    gui_parser = subparsers.add_parser("gui", help="Launch the E@SY GUI compiler.")
    gui_parser.add_argument(
        "file",
        nargs="?",
        help=f"Optional {SOURCE_EXTENSION} or {BYTECODE_EXTENSION} file to open.",
    )

    subparsers.add_parser("register-file-types", help="Register E@SY file associations where supported.")

    doctor_parser = subparsers.add_parser("doctor", help="Show compiler and project information.")
    doctor_parser.add_argument(
        "path",
        nargs="?",
        help="Optional project folder or .easy file to inspect.",
    )

    setup_parser = subparsers.add_parser("setup-check", help="Show beginner-friendly setup guidance.")
    setup_parser.add_argument(
        "path",
        nargs="?",
        help="Optional project folder or .easy file to inspect.",
    )

    subparsers.add_parser("examples-check", help="Verify bundled examples without external tools.")

    subparsers.add_parser("release-check", help="Run non-destructive public alpha release checks.")

    assets_parser = subparsers.add_parser("assets", help="Scan configured E@SY assets.")
    assets_parser.add_argument("path", help="Project folder or .easy file to scan.")

    new_parser = subparsers.add_parser("new", help="Create a new E@SY project from a template.")
    new_parser.add_argument("project", help="Project folder name to create.")
    new_parser.add_argument(
        "--template",
        choices=template_names(),
        default="blank",
        help="Starter template to use.",
    )
    new_parser.add_argument("--force", action="store_true", help="Overwrite starter files in an existing folder.")

    subparsers.add_parser("templates", help="List available E@SY project templates.")

    dist_parser = subparsers.add_parser("dist", help="Package a project release folder or zip.")
    dist_parser.add_argument("project", help="Project folder containing easyconfig.json.")
    dist_parser.add_argument("--zip", action="store_true", help="Also create dist/<ProjectName>-release.zip.")
    dist_parser.add_argument("--skip-build", action="store_true", help="Package an existing executable without rebuilding.")
    dist_parser.add_argument("--clean", action="store_true", help="Delete previous release output before packaging.")
    dist_parser.add_argument("-v", "--verbose", action="store_true", help="Print copied files and paths.")

    return parser


def main(argv: list[str] | None = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if len(raw_args) == 1 and not raw_args[0].startswith("-"):
        direct_path = Path(raw_args[0])
        if classify_easy_file(direct_path) is not None:
            return open_associated_file(direct_path)
    args = build_arg_parser().parse_args(raw_args)
    if args.command is None:
        return repl()
    if args.command == "run":
        return run_file(Path(args.file))
    if args.command == "compile":
        return compile_file(Path(args.file), Path(args.output) if args.output else None)
    if args.command == "exec":
        return exec_bytecode_file(Path(args.file), headless=args.headless, frames=args.frames)
    if args.command == "dis":
        return disassemble_bytecode_file(Path(args.file))
    if args.command == "gui":
        return gui(Path(args.file) if args.file else None)
    if args.command == "register-file-types":
        return register_file_types_command()
    if args.command == "doctor":
        return doctor(Path(args.path) if args.path else None)
    if args.command == "setup-check":
        return setup_check_command(Path(args.path) if args.path else None)
    if args.command == "examples-check":
        return examples_check_command()
    if args.command == "release-check":
        return release_check_command()
    if args.command == "assets":
        return assets_command(Path(args.path))
    if args.command == "new":
        return new_project_command(Path(args.project), template=args.template, force=args.force)
    if args.command == "templates":
        return templates_command()
    if args.command == "dist":
        return dist_project(
            Path(args.project),
            skip_build=args.skip_build,
            clean=args.clean,
            zip_release=args.zip,
            verbose=args.verbose,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
