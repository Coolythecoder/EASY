from __future__ import annotations

from pathlib import Path
from typing import TextIO

from . import LANGUAGE_NAME
from .bytecode import BytecodeChunk, BytecodeFunction, BytecodeModule, OpCode, load_bytecode


def disassemble_file(path: Path, out: TextIO) -> None:
    module = load_bytecode(path)
    print(f"{LANGUAGE_NAME} bytecode: {path}", file=out)
    print("Version: 0.1", file=out)
    print(file=out)
    disassemble_chunk(module.chunk, out)


def disassemble_module(module: BytecodeModule, out: TextIO) -> None:
    print(f"{LANGUAGE_NAME} bytecode: {module.filename}", file=out)
    print("Version: 0.1", file=out)
    print(file=out)
    disassemble_chunk(module.chunk, out)


def disassemble_chunk(chunk: BytecodeChunk, out: TextIO, *, indent: str = "") -> None:
    for offset, instruction in enumerate(chunk.instructions):
        operand = "" if instruction.operand is None else f" {format_operand(instruction.operand)}"
        comment = instruction_comment(chunk, instruction.opcode, instruction.operand)
        suffix = f"    ; {comment}" if comment else ""
        print(f"{indent}{offset:04d} {instruction.opcode.value}{operand}{suffix}", file=out)
    for index, constant in enumerate(chunk.constants):
        if isinstance(constant, BytecodeFunction):
            print(file=out)
            print(f"{indent}; function const {index}: {constant.name}({', '.join(constant.params)})", file=out)
            disassemble_chunk(constant.chunk, out, indent=indent + "  ")


def format_operand(operand: object) -> str:
    if isinstance(operand, list):
        return "[" + ", ".join(format_operand(item) for item in operand) + "]"
    return str(operand)


def instruction_comment(chunk: BytecodeChunk, opcode: OpCode, operand: object) -> str:
    if opcode in {OpCode.LOAD_CONST, OpCode.MAKE_FUNCTION} and isinstance(operand, int):
        if 0 <= operand < len(chunk.constants):
            return repr_constant(chunk.constants[operand])
    return ""


def repr_constant(value: object) -> str:
    if isinstance(value, BytecodeFunction):
        return f"<fn {value.name}>"
    return repr(value)
