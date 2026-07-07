from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol


class InterpreterProtocol(Protocol):
    def stringify(self, value: object) -> str: ...
    def type_error(self, node: object, message: str) -> None: ...


BuiltinCallable = Callable[[InterpreterProtocol, list[object], object], object]


@dataclass(frozen=True)
class BuiltinFunction:
    name: str
    arity: int
    function: BuiltinCallable

    def call(self, interpreter: InterpreterProtocol, args: list[object], node: object) -> object:
        return self.function(interpreter, args, node)

    def __repr__(self) -> str:
        return f"<builtin {self.name}>"


def make_builtins() -> dict[str, BuiltinFunction]:
    return {
        "print": BuiltinFunction("print", 1, _print),
        "asset": BuiltinFunction("asset", 1, _asset),
        "input": BuiltinFunction("input", 1, _input),
        "len": BuiltinFunction("len", 1, _len),
        "range": BuiltinFunction("range", 2, _range),
        "rand_int": BuiltinFunction("rand_int", 2, _rand_int),
        "rand_float": BuiltinFunction("rand_float", 2, _rand_float),
        "str": BuiltinFunction("str", 1, _str),
        "num": BuiltinFunction("num", 1, _num),
        "type": BuiltinFunction("type", 1, _type),
        "save_int": BuiltinFunction("save_int", 2, _save_int),
        "load_int": BuiltinFunction("load_int", 2, _load_int),
        "save_float": BuiltinFunction("save_float", 2, _save_float),
        "load_float": BuiltinFunction("load_float", 2, _load_float),
        "save_text": BuiltinFunction("save_text", 2, _save_text),
        "load_text": BuiltinFunction("load_text", 2, _load_text),
    }


def _print(interpreter: InterpreterProtocol, args: list[object], node: object) -> None:
    interpreter.output(interpreter.stringify(args[0]))
    return None


def _asset(interpreter: InterpreterProtocol, args: list[object], node: object) -> str:
    value = args[0]
    if isinstance(value, str):
        normalized = value.replace("\\", "/")
        parts = [part for part in normalized.split("/") if part not in {"", "."}]
        if normalized.startswith("/") or any(part == ".." for part in parts) or (
            parts and ":" in parts[0]
        ):
            interpreter.type_error(
                node,
                "asset(path) must be a relative path inside the asset folder.",
            )
        return "assets/" + "/".join(parts)
    interpreter.type_error(node, "asset(path) expects a string.")


def _input(interpreter: InterpreterProtocol, args: list[object], node: object) -> str:
    return interpreter.input(interpreter.stringify(args[0]))


def _len(interpreter: InterpreterProtocol, args: list[object], node: object) -> int:
    value = args[0]
    if isinstance(value, (str, list)):
        return len(value)
    interpreter.type_error(node, "len(value) expects a string or array.")


def _range(interpreter: InterpreterProtocol, args: list[object], node: object) -> range:
    start, end = args
    if isinstance(start, int) and not isinstance(start, bool) and isinstance(end, int) and not isinstance(end, bool):
        return range(start, end)
    interpreter.type_error(node, "range(start, end) expects two integers.")


def _rand_int(interpreter: InterpreterProtocol, args: list[object], node: object) -> int:
    start, end = args
    if isinstance(start, int) and not isinstance(start, bool) and isinstance(end, int) and not isinstance(end, bool):
        return random.randint(start, end)
    interpreter.type_error(node, "rand_int(start, end) expects two integers.")


def _rand_float(interpreter: InterpreterProtocol, args: list[object], node: object) -> float:
    start, end = args
    if _is_number(start) and _is_number(end):
        return random.uniform(float(start), float(end))
    interpreter.type_error(node, "rand_float(start, end) expects two numbers.")


def _str(interpreter: InterpreterProtocol, args: list[object], node: object) -> str:
    return interpreter.stringify(args[0])


def _num(interpreter: InterpreterProtocol, args: list[object], node: object) -> int | float:
    value = args[0]
    if _is_number(value):
        return value
    if isinstance(value, str):
        text = value.strip()
        try:
            return float(text) if "." in text else int(text)
        except ValueError:
            interpreter.type_error(node, f"Cannot convert {value!r} to a number.")
    interpreter.type_error(node, "num(value) expects a string or number.")


def _type(interpreter: InterpreterProtocol, args: list[object], node: object) -> str:
    value = args[0]
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if _is_number(value):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict) and "__type__" in value:
        return str(value["__type__"])
    if isinstance(value, BuiltinFunction):
        return "builtin"
    return "function"


def _save_int(interpreter: InterpreterProtocol, args: list[object], node: object) -> None:
    path, value = args
    if not isinstance(value, int) or isinstance(value, bool):
        interpreter.type_error(node, "save_int(path, value) expects an integer value.")
    _write_save_text(interpreter, node, path, str(value))
    return None


def _load_int(interpreter: InterpreterProtocol, args: list[object], node: object) -> int:
    path, default = args
    if not isinstance(default, int) or isinstance(default, bool):
        interpreter.type_error(node, "load_int(path, default) expects an integer default.")
    text = _read_save_text(interpreter, node, path)
    if text is None:
        return default
    try:
        return int(text.strip())
    except ValueError:
        return default


def _save_float(interpreter: InterpreterProtocol, args: list[object], node: object) -> None:
    path, value = args
    if not _is_number(value):
        interpreter.type_error(node, "save_float(path, value) expects a number value.")
    _write_save_text(interpreter, node, path, str(float(value)))
    return None


def _load_float(interpreter: InterpreterProtocol, args: list[object], node: object) -> float:
    path, default = args
    if not _is_number(default):
        interpreter.type_error(node, "load_float(path, default) expects a number default.")
    text = _read_save_text(interpreter, node, path)
    if text is None:
        return float(default)
    try:
        return float(text.strip())
    except ValueError:
        return float(default)


def _save_text(interpreter: InterpreterProtocol, args: list[object], node: object) -> None:
    path, value = args
    if not isinstance(value, str):
        interpreter.type_error(node, "save_text(path, value) expects a string value.")
    _write_save_text(interpreter, node, path, value)
    return None


def _load_text(interpreter: InterpreterProtocol, args: list[object], node: object) -> str:
    path, default = args
    if not isinstance(default, str):
        interpreter.type_error(node, "load_text(path, default) expects a string default.")
    text = _read_save_text(interpreter, node, path)
    return default if text is None else text


def _safe_save_path(interpreter: InterpreterProtocol, node: object, value: object) -> Path:
    if not isinstance(value, str):
        interpreter.type_error(node, "Save path must be a string.")
    normalized = value.replace("\\", "/")
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    if (
        not normalized
        or normalized.startswith("/")
        or normalized.startswith("\\")
        or any(part == ".." for part in parts)
        or (parts and ":" in parts[0])
    ):
        interpreter.type_error(node, "Save paths must be relative and must not contain '../' or absolute paths.")
    return Path(*parts)


def _write_save_text(
    interpreter: InterpreterProtocol,
    node: object,
    raw_path: object,
    text: str,
) -> None:
    path = _safe_save_path(interpreter, node, raw_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _read_save_text(
    interpreter: InterpreterProtocol,
    node: object,
    raw_path: object,
) -> str | None:
    path = _safe_save_path(interpreter, node, raw_path)
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as error:
        interpreter.type_error(node, f"Could not read save file {path}: {error}")


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)
