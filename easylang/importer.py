from __future__ import annotations

from pathlib import Path

from . import SOURCE_EXTENSION
from .ast_nodes import ImportStatement, Program
from .errors import EasyLangError
from .lexer import Lexer
from .parser import Parser


def parse_source_with_imports(source: str, filename: str = "<stdin>") -> Program:
    program = Parser(Lexer(source, filename).tokenize(), filename, source).parse()
    path = Path(filename)
    if filename == "<stdin>" or not path.exists():
        import_statement = first_import(program)
        if import_statement is not None:
            raise EasyLangError(
                "Imports require a saved .easy file so relative paths can be resolved.",
                filename,
                import_statement.line,
                import_statement.column,
                source_line(import_statement),
            )
        return program
    return resolve_imports(program, path)


def load_program(path: Path) -> Program:
    source = path.read_text(encoding="utf-8")
    program = Parser(Lexer(source, str(path)).tokenize(), str(path), source).parse()
    return resolve_imports(program, path)


def resolve_imports(
    program: Program,
    current_file: Path,
    *,
    loaded: set[Path] | None = None,
    stack: list[Path] | None = None,
) -> Program:
    loaded = loaded or set()
    stack = stack or []
    current_file = current_file.resolve()

    if current_file in stack:
        cycle = " -> ".join(str(path) for path in [*stack, current_file])
        raise EasyLangError(f"Import cycle detected: {cycle}.")

    stack.append(current_file)
    expanded = []
    for statement in program.statements:
        if not isinstance(statement, ImportStatement):
            expanded.append(statement)
            continue

        import_path = resolve_import_path(statement.path, current_file, statement)
        if import_path in loaded:
            continue
        loaded.add(import_path)
        imported = load_imported_program(import_path, loaded, stack)
        expanded.extend(imported.statements)

    stack.pop()
    program.statements = expanded
    return program


def load_imported_program(path: Path, loaded: set[Path], stack: list[Path]) -> Program:
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as error:
        raise EasyLangError(f"Could not read imported file {path}: {error}") from error

    program = Parser(Lexer(source, str(path)).tokenize(), str(path), source).parse()
    return resolve_imports(program, path, loaded=loaded, stack=stack)


def resolve_import_path(raw_path: str, current_file: Path, node: object) -> Path:
    path = Path(raw_path.replace("\\", "/"))
    if path.is_absolute() or any(part == ".." for part in path.parts):
        raise EasyLangError(
            "Import paths must be relative .easy files inside the project.",
            getattr(node, "filename", str(current_file)),
            getattr(node, "line", None),
            getattr(node, "column", None),
            source_line(node),
        )
    if path.suffix.lower() != SOURCE_EXTENSION:
        raise EasyLangError(
            f"Import paths must use the {SOURCE_EXTENSION} extension.",
            getattr(node, "filename", str(current_file)),
            getattr(node, "line", None),
            getattr(node, "column", None),
            source_line(node),
        )
    resolved = (current_file.parent / path).resolve()
    if not resolved.exists():
        raise EasyLangError(
            f"Imported file does not exist: {resolved}.",
            getattr(node, "filename", str(current_file)),
            getattr(node, "line", None),
            getattr(node, "column", None),
            source_line(node),
        )
    return resolved


def source_line(node: object) -> str | None:
    line = getattr(node, "line", None)
    source_lines = getattr(node, "source_lines", None)
    if line is not None and source_lines is not None and 1 <= line <= len(source_lines):
        return source_lines[line - 1]
    return None


def first_import(program: Program) -> ImportStatement | None:
    for statement in program.statements:
        if isinstance(statement, ImportStatement):
            return statement
    return None
