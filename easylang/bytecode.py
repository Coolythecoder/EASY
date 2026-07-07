from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from . import LANGUAGE_NAME
from .errors import RuntimeError as EasyRuntimeError
from .file_types import BYTECODE_EXTENSION, BYTECODE_MAGIC


BYTECODE_VERSION = "0.1"


class OpCode(str, Enum):
    LOAD_CONST = "LOAD_CONST"
    LOAD_NAME = "LOAD_NAME"
    DEFINE_NAME = "DEFINE_NAME"
    STORE_NAME = "STORE_NAME"
    POP = "POP"
    DUP = "DUP"
    ENTER_SCOPE = "ENTER_SCOPE"
    EXIT_SCOPE = "EXIT_SCOPE"
    ADD = "ADD"
    SUBTRACT = "SUBTRACT"
    MULTIPLY = "MULTIPLY"
    DIVIDE = "DIVIDE"
    MODULO = "MODULO"
    NEGATE = "NEGATE"
    NOT = "NOT"
    TO_BOOL = "TO_BOOL"
    EQUAL = "EQUAL"
    NOT_EQUAL = "NOT_EQUAL"
    LESS = "LESS"
    LESS_EQUAL = "LESS_EQUAL"
    GREATER = "GREATER"
    GREATER_EQUAL = "GREATER_EQUAL"
    JUMP = "JUMP"
    JUMP_IF_FALSE = "JUMP_IF_FALSE"
    JUMP_IF_TRUE = "JUMP_IF_TRUE"
    CALL = "CALL"
    CALL_METHOD = "CALL_METHOD"
    RETURN = "RETURN"
    PRINT = "PRINT"
    MAKE_FUNCTION = "MAKE_FUNCTION"
    ARRAY = "ARRAY"
    STRUCT = "STRUCT"
    FIELD_GET = "FIELD_GET"
    FIELD_SET = "FIELD_SET"
    INDEX_GET = "INDEX_GET"
    INDEX_SET = "INDEX_SET"
    GET_ITER = "GET_ITER"
    ITER_NEXT = "ITER_NEXT"
    CHECK_MUTABLE = "CHECK_MUTABLE"
    HALT = "HALT"


@dataclass(frozen=True)
class Instruction:
    opcode: OpCode
    operand: Any = None
    line: int | None = None
    column: int | None = None


@dataclass
class BytecodeChunk:
    constants: list[Any] = field(default_factory=list)
    instructions: list[Instruction] = field(default_factory=list)

    def add_constant(self, value: Any) -> int:
        self.constants.append(value)
        return len(self.constants) - 1

    def emit(
        self,
        opcode: OpCode,
        operand: Any = None,
        *,
        line: int | None = None,
        column: int | None = None,
    ) -> int:
        self.instructions.append(Instruction(opcode, operand, line, column))
        return len(self.instructions) - 1

    def patch(self, index: int, operand: Any) -> None:
        instruction = self.instructions[index]
        self.instructions[index] = Instruction(
            instruction.opcode,
            operand,
            instruction.line,
            instruction.column,
        )


@dataclass(frozen=True)
class BytecodeFunction:
    name: str
    params: list[str]
    chunk: BytecodeChunk

    @property
    def arity(self) -> int:
        return len(self.params)


@dataclass(frozen=True)
class BytecodeModule:
    chunk: BytecodeChunk
    filename: str = "<stdin>"
    source_lines: list[str] = field(default_factory=list)
    has_game: bool = False
    game: dict[str, Any] = field(default_factory=dict)
    input_actions: dict[str, list[str]] = field(default_factory=dict)


def save_bytecode(module: BytecodeModule, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(module_to_json(module), indent=2), encoding="utf-8")


def load_bytecode(path: Path) -> BytecodeModule:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise EasyRuntimeError(
            f"This is not a valid {LANGUAGE_NAME} compiled file: malformed JSON ({error})."
        ) from error
    except OSError as error:
        raise EasyRuntimeError(f"Could not read bytecode file {path}: {error}") from error
    return module_from_json(data, fallback_filename=str(path))


def validate_bytecode_file(path: Path) -> None:
    load_bytecode(path)


def module_to_json(module: BytecodeModule) -> dict[str, Any]:
    return {
        "magic": BYTECODE_MAGIC,
        "version": BYTECODE_VERSION,
        "filename": module.filename,
        "source_lines": module.source_lines,
        "has_game": module.has_game,
        "game": module.game,
        "input_actions": module.input_actions,
        "constants": [_constant_to_json(value) for value in module.chunk.constants],
        "instructions": [_instruction_to_json(instruction) for instruction in module.chunk.instructions],
    }


def module_from_json(data: object, *, fallback_filename: str = "<bytecode>") -> BytecodeModule:
    if not isinstance(data, dict):
        raise EasyRuntimeError(f"This is not a valid {LANGUAGE_NAME} compiled file: expected a JSON object.")
    if data.get("magic") != BYTECODE_MAGIC:
        raise EasyRuntimeError(
            f"This is not a valid {LANGUAGE_NAME} compiled file: magic must be {BYTECODE_MAGIC}."
        )
    if "version" not in data or not isinstance(data.get("version"), str):
        raise EasyRuntimeError(f"The {LANGUAGE_NAME} compiled file is damaged or incomplete: missing version.")
    if data.get("version") != BYTECODE_VERSION:
        raise EasyRuntimeError(
            f"Unsupported {LANGUAGE_NAME} bytecode version {data.get('version')!r}; expected {BYTECODE_VERSION}."
        )

    filename = str(data.get("filename") or fallback_filename)
    source_lines = data.get("source_lines") or []
    if not isinstance(source_lines, list) or not all(isinstance(line, str) for line in source_lines):
        raise EasyRuntimeError("Invalid bytecode file: source_lines must be a list of strings.")
    game = data.get("game") or {}
    if not isinstance(game, dict):
        raise EasyRuntimeError("Invalid bytecode file: game metadata must be an object.")
    if not all(isinstance(key, str) for key in game):
        raise EasyRuntimeError("Invalid bytecode file: game metadata keys must be strings.")
    if not all(value is None or isinstance(value, (bool, int, float, str)) for value in game.values()):
        raise EasyRuntimeError("Invalid bytecode file: game metadata values must be simple JSON values.")
    input_actions = data.get("input_actions") or {}
    if not isinstance(input_actions, dict):
        raise EasyRuntimeError("Invalid bytecode file: input_actions must be an object.")
    for action, keys in input_actions.items():
        if not isinstance(action, str) or not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
            raise EasyRuntimeError("Invalid bytecode file: input_actions must map strings to lists of strings.")

    constants_data = data.get("constants")
    instructions_data = data.get("instructions")
    if not isinstance(constants_data, list):
        raise EasyRuntimeError(
            f"The {LANGUAGE_NAME} compiled file is damaged or incomplete: constants must be a list."
        )
    if not isinstance(instructions_data, list):
        raise EasyRuntimeError(
            f"The {LANGUAGE_NAME} compiled file is damaged or incomplete: instructions must be a list."
        )

    constants = [_constant_from_json(value) for value in constants_data]
    instructions = [_instruction_from_json(value) for value in instructions_data]
    chunk = BytecodeChunk(constants, instructions)
    module = BytecodeModule(
        chunk,
        filename=filename,
        source_lines=source_lines,
        has_game=bool(data.get("has_game", False)),
        game=dict(game),
        input_actions={str(action): list(keys) for action, keys in input_actions.items()},
    )
    validate_module(module)
    return module


def validate_module(module: BytecodeModule) -> None:
    _validate_chunk(module.chunk, context="module")


def _validate_chunk(chunk: BytecodeChunk, *, context: str) -> None:
    instruction_count = len(chunk.instructions)
    for index, instruction in enumerate(chunk.instructions):
        if instruction.opcode in {OpCode.LOAD_CONST, OpCode.MAKE_FUNCTION}:
            if not isinstance(instruction.operand, int):
                raise EasyRuntimeError(f"Invalid bytecode in {context}: {instruction.opcode.value} needs a constant index.")
            if instruction.operand < 0 or instruction.operand >= len(chunk.constants):
                raise EasyRuntimeError(
                    f"Invalid bytecode in {context}: constant index {instruction.operand} is out of range."
                )
            if instruction.opcode == OpCode.MAKE_FUNCTION and not isinstance(
                chunk.constants[instruction.operand],
                BytecodeFunction,
            ):
                raise EasyRuntimeError("Invalid bytecode: MAKE_FUNCTION constant must be a function.")

        if instruction.opcode in {OpCode.JUMP, OpCode.JUMP_IF_FALSE, OpCode.JUMP_IF_TRUE}:
            _validate_jump_target(instruction.operand, instruction_count, context)

        if instruction.opcode == OpCode.ITER_NEXT:
            if not isinstance(instruction.operand, list) or len(instruction.operand) != 2:
                raise EasyRuntimeError("Invalid bytecode: ITER_NEXT needs [target, name].")
            _validate_jump_target(instruction.operand[0], instruction_count, context)
            if not isinstance(instruction.operand[1], str):
                raise EasyRuntimeError("Invalid bytecode: ITER_NEXT variable name must be a string.")

        if instruction.opcode in {OpCode.CALL, OpCode.ARRAY}:
            if not isinstance(instruction.operand, int) or instruction.operand < 0:
                raise EasyRuntimeError(f"Invalid bytecode: {instruction.opcode.value} needs a non-negative count.")

        if instruction.opcode == OpCode.CALL_METHOD:
            if not isinstance(instruction.operand, list) or len(instruction.operand) != 2:
                raise EasyRuntimeError("Invalid bytecode: CALL_METHOD needs [name, arg_count].")
            if not isinstance(instruction.operand[0], str):
                raise EasyRuntimeError("Invalid bytecode: CALL_METHOD name must be a string.")
            if not isinstance(instruction.operand[1], int) or instruction.operand[1] < 0:
                raise EasyRuntimeError("Invalid bytecode: CALL_METHOD arg_count must be non-negative.")

        if instruction.opcode == OpCode.STRUCT:
            if not isinstance(instruction.operand, list) or len(instruction.operand) != 2:
                raise EasyRuntimeError("Invalid bytecode: STRUCT needs [type_name, field_names].")
            if not isinstance(instruction.operand[0], str) or not isinstance(instruction.operand[1], list):
                raise EasyRuntimeError("Invalid bytecode: STRUCT operand is malformed.")
            if not all(isinstance(name, str) for name in instruction.operand[1]):
                raise EasyRuntimeError("Invalid bytecode: STRUCT field names must be strings.")

    for constant in chunk.constants:
        if isinstance(constant, BytecodeFunction):
            _validate_chunk(constant.chunk, context=f"function {constant.name}")


def _validate_jump_target(target: object, instruction_count: int, context: str) -> None:
    if not isinstance(target, int):
        raise EasyRuntimeError(f"Invalid bytecode in {context}: jump target must be an integer.")
    if target < 0 or target > instruction_count:
        raise EasyRuntimeError(f"Invalid bytecode in {context}: jump target {target} is out of range.")


def _instruction_to_json(instruction: Instruction) -> list[Any]:
    values: list[Any] = [instruction.opcode.value]
    if instruction.operand is not None or instruction.line is not None or instruction.column is not None:
        values.append(instruction.operand)
    if instruction.line is not None or instruction.column is not None:
        values.append(instruction.line)
        values.append(instruction.column)
    return values


def _instruction_from_json(value: object) -> Instruction:
    if not isinstance(value, list) or not value:
        raise EasyRuntimeError("Invalid bytecode file: each instruction must be a non-empty list.")
    try:
        opcode = OpCode(str(value[0]))
    except ValueError as error:
        raise EasyRuntimeError(f"Invalid bytecode file: unsupported opcode {value[0]!r}.") from error
    if len(value) > 4:
        raise EasyRuntimeError("Invalid bytecode file: instruction has too many fields.")
    operand = value[1] if len(value) >= 2 else None
    line = value[2] if len(value) >= 3 else None
    column = value[3] if len(value) >= 4 else None
    if line is not None and not isinstance(line, int):
        raise EasyRuntimeError("Invalid bytecode file: instruction line must be an integer.")
    if column is not None and not isinstance(column, int):
        raise EasyRuntimeError("Invalid bytecode file: instruction column must be an integer.")
    return Instruction(opcode, operand, line, column)


def _constant_to_json(value: Any) -> Any:
    if isinstance(value, BytecodeFunction):
        return {
            "__easy_function__": True,
            "name": value.name,
            "params": value.params,
            "constants": [_constant_to_json(item) for item in value.chunk.constants],
            "instructions": [_instruction_to_json(item) for item in value.chunk.instructions],
        }
    return value


def _constant_from_json(value: Any) -> Any:
    if isinstance(value, dict) and value.get("__easy_function__") is True:
        name = value.get("name")
        params = value.get("params")
        constants = value.get("constants")
        instructions = value.get("instructions")
        if not isinstance(name, str):
            raise EasyRuntimeError("Invalid bytecode file: function name must be a string.")
        if not isinstance(params, list) or not all(isinstance(param, str) for param in params):
            raise EasyRuntimeError("Invalid bytecode file: function params must be strings.")
        if not isinstance(constants, list) or not isinstance(instructions, list):
            raise EasyRuntimeError("Invalid bytecode file: function chunk is malformed.")
        chunk = BytecodeChunk(
            [_constant_from_json(item) for item in constants],
            [_instruction_from_json(item) for item in instructions],
        )
        return BytecodeFunction(name, params, chunk)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, list):
        return [_constant_from_json(item) for item in value]
    raise EasyRuntimeError(f"Invalid bytecode file: unsupported constant {value!r}.")
