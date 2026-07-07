from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .bytecode import BytecodeChunk, BytecodeFunction, BytecodeModule, Instruction, OpCode
from .environment import Environment
from .errors import (
    NameError as EasyNameError,
    RuntimeError as EasyRuntimeError,
    TypeError as EasyTypeError,
)
from .game_runtime import GameRuntime
from .stdlib import BuiltinFunction, make_builtins


@dataclass
class EasyBytecodeFunction:
    bytecode: BytecodeFunction
    closure: Environment

    @property
    def name(self) -> str:
        return self.bytecode.name

    @property
    def arity(self) -> int:
        return self.bytecode.arity

    def __repr__(self) -> str:
        return f"<fn {self.name}>"


@dataclass
class CallFrame:
    chunk: BytecodeChunk
    ip: int
    environment: Environment


class BytecodeVM:
    """Stack-based virtual machine for compiled E@SY bytecode."""

    def __init__(
        self,
        *,
        output: Callable[[str], None] | None = None,
        input_func: Callable[[str], str] | None = None,
        allow_game_programs: bool = True,
        game_runtime_factory: Callable[[BytecodeModule], GameRuntime] | None = None,
        game_runtime_options: dict[str, object] | None = None,
        bytecode_path: Path | None = None,
    ) -> None:
        self.output = output or print
        self.input = input_func or input
        self.allow_game_programs = allow_game_programs
        self.game_runtime_factory = game_runtime_factory
        self.game_runtime_options = game_runtime_options or {}
        self.bytecode_path = bytecode_path
        self.game_runtime: GameRuntime | None = None
        self.stack: list[object] = []
        self.frames: list[CallFrame] = []
        self.globals = Environment()
        self.environment = self.globals
        self.chunk = BytecodeChunk()
        self.ip = 0
        self.module: BytecodeModule | None = None
        self.current_instruction: Instruction | None = None
        self.define_standard_builtins()

    def define_standard_builtins(self) -> None:
        for name, value in make_builtins().items():
            self.globals.define(name, value)

    def run(self, module: BytecodeModule) -> object:
        if module.has_game and not self.allow_game_programs:
            raise EasyRuntimeError(
                "Bytecode game runtime is disabled for this VM instance."
            )
        self.globals = Environment()
        self.environment = self.globals
        self.define_standard_builtins()
        if module.has_game:
            self.game_runtime = self.create_game_runtime(module)
            for name, value in self.game_runtime.make_builtins().items():
                self.globals.define(name, value)
        else:
            self.game_runtime = None
        self.module = module
        self.chunk = module.chunk
        self.ip = 0
        self.stack.clear()
        self.frames.clear()
        self.environment = self.globals
        result = self.run_loop()
        if module.has_game and self.game_runtime is not None:
            return self.game_runtime.run(self)
        return result

    def create_game_runtime(self, module: BytecodeModule) -> GameRuntime:
        if self.game_runtime_factory is not None:
            return self.game_runtime_factory(module)
        return GameRuntime(
            module,
            bytecode_path=self.bytecode_path,
            output=self.output,
            **self.game_runtime_options,
        )

    def run_loop(self, *, stop_frame_depth: int | None = None) -> object:
        while True:
            if self.ip < 0 or self.ip >= len(self.chunk.instructions):
                self.runtime_error("Instruction pointer moved outside the bytecode.")
            instruction = self.chunk.instructions[self.ip]
            self.current_instruction = instruction
            self.ip += 1
            opcode = instruction.opcode
            operand = instruction.operand

            if opcode == OpCode.LOAD_CONST:
                self.push(self.chunk.constants[int(operand)])
            elif opcode == OpCode.LOAD_NAME:
                self.push(self.get_name(str(operand)))
            elif opcode == OpCode.DEFINE_NAME:
                name, is_const = operand
                self.environment.define(str(name), self.pop(), is_const=bool(is_const))
            elif opcode == OpCode.STORE_NAME:
                self.assign_name(str(operand), self.pop())
            elif opcode == OpCode.POP:
                self.pop()
            elif opcode == OpCode.DUP:
                self.push(self.peek())
            elif opcode == OpCode.ENTER_SCOPE:
                self.environment = Environment(self.environment)
            elif opcode == OpCode.EXIT_SCOPE:
                if self.environment.parent is None:
                    self.runtime_error("Cannot exit the global scope.")
                self.environment = self.environment.parent
            elif opcode == OpCode.ADD:
                self.binary_add()
            elif opcode == OpCode.SUBTRACT:
                self.binary_number(lambda left, right: left - right, "Operator '-' expects two numbers.")
            elif opcode == OpCode.MULTIPLY:
                self.binary_number(lambda left, right: left * right, "Operator '*' expects two numbers.")
            elif opcode == OpCode.DIVIDE:
                self.binary_divide()
            elif opcode == OpCode.MODULO:
                self.binary_modulo()
            elif opcode == OpCode.NEGATE:
                value = self.pop()
                self.require_number(value, "Unary '-' expects a number.")
                self.push(-value)
            elif opcode == OpCode.NOT:
                self.push(not self.is_truthy(self.pop()))
            elif opcode == OpCode.TO_BOOL:
                self.push(self.is_truthy(self.pop()))
            elif opcode == OpCode.EQUAL:
                right = self.pop()
                left = self.pop()
                self.push(self.values_equal(left, right))
            elif opcode == OpCode.NOT_EQUAL:
                right = self.pop()
                left = self.pop()
                self.push(not self.values_equal(left, right))
            elif opcode == OpCode.LESS:
                self.binary_compare(lambda left, right: left < right)
            elif opcode == OpCode.LESS_EQUAL:
                self.binary_compare(lambda left, right: left <= right)
            elif opcode == OpCode.GREATER:
                self.binary_compare(lambda left, right: left > right)
            elif opcode == OpCode.GREATER_EQUAL:
                self.binary_compare(lambda left, right: left >= right)
            elif opcode == OpCode.JUMP:
                self.jump(int(operand))
            elif opcode == OpCode.JUMP_IF_FALSE:
                if not self.is_truthy(self.peek()):
                    self.jump(int(operand))
            elif opcode == OpCode.JUMP_IF_TRUE:
                if self.is_truthy(self.peek()):
                    self.jump(int(operand))
            elif opcode == OpCode.CALL:
                self.call(int(operand))
            elif opcode == OpCode.CALL_METHOD:
                name, arity = operand
                self.call_method(str(name), int(arity))
            elif opcode == OpCode.RETURN:
                self.return_from_function()
                if stop_frame_depth is not None and len(self.frames) == stop_frame_depth:
                    return self.pop()
            elif opcode == OpCode.PRINT:
                self.output(self.stringify(self.pop()))
                self.push(None)
            elif opcode == OpCode.MAKE_FUNCTION:
                constant = self.chunk.constants[int(operand)]
                if not isinstance(constant, BytecodeFunction):
                    self.runtime_error("MAKE_FUNCTION constant was not a function.")
                self.push(EasyBytecodeFunction(constant, self.environment))
            elif opcode == OpCode.ARRAY:
                self.make_array(int(operand))
            elif opcode == OpCode.STRUCT:
                type_name, field_names = operand
                self.make_struct(str(type_name), [str(name) for name in field_names])
            elif opcode == OpCode.FIELD_GET:
                self.get_field(str(operand))
            elif opcode == OpCode.FIELD_SET:
                self.set_field(str(operand))
            elif opcode == OpCode.INDEX_GET:
                self.get_index()
            elif opcode == OpCode.INDEX_SET:
                self.set_index()
            elif opcode == OpCode.GET_ITER:
                self.get_iter()
            elif opcode == OpCode.ITER_NEXT:
                target, name = operand
                self.iter_next(int(target), str(name))
            elif opcode == OpCode.CHECK_MUTABLE:
                self.check_mutable(str(operand))
            elif opcode == OpCode.HALT:
                return self.stack[-1] if self.stack else None
            else:
                self.runtime_error(f"Unsupported opcode {opcode}.")

    def has_function(self, name: str) -> bool:
        try:
            return isinstance(self.globals.get(name), EasyBytecodeFunction)
        except KeyError:
            return False

    def scene_names(self) -> list[str]:
        names: list[str] = []
        for name, value in self.globals.values.items():
            if not isinstance(value, EasyBytecodeFunction) or not name.endswith("_update"):
                continue
            scene = name.removesuffix("_update")
            if self.has_function(f"{scene}_draw"):
                names.append(scene)
        return names

    def call_function_if_defined(self, name: str, args: list[object]) -> object | None:
        if not self.has_function(name):
            return None
        return self.call_function_by_name(name, args)

    def call_function_by_name(self, name: str, args: list[object]) -> object:
        try:
            function = self.globals.get(name)
        except KeyError:
            self.name_error(f"Undefined function '{name}'.")
        if not isinstance(function, EasyBytecodeFunction):
            self.type_error(f"'{name}' is not a function.")
        return self.call_function_value(function, args)

    def call_function_value(self, function: EasyBytecodeFunction, args: list[object]) -> object:
        if len(args) != function.arity:
            self.runtime_error(f"Expected {function.arity} argument(s) but got {len(args)}.")
        target_frame_depth = len(self.frames)
        frame = CallFrame(self.chunk, self.ip, self.environment)
        self.frames.append(frame)
        self.chunk = function.bytecode.chunk
        self.ip = 0
        local = Environment(function.closure)
        for name, value in zip(function.bytecode.params, args):
            local.define(name, value)
        self.environment = local
        return self.run_loop(stop_frame_depth=target_frame_depth)

    def call(self, arity: int) -> None:
        args = [self.pop() for _ in range(arity)]
        args.reverse()
        callee = self.pop()
        if isinstance(callee, BuiltinFunction):
            if len(args) != callee.arity:
                self.runtime_error(f"Expected {callee.arity} argument(s) but got {len(args)}.")
            self.push(callee.call(self, args, self.current_instruction))
            return
        if isinstance(callee, EasyBytecodeFunction):
            if len(args) != callee.arity:
                self.runtime_error(f"Expected {callee.arity} argument(s) but got {len(args)}.")
            frame = CallFrame(self.chunk, self.ip, self.environment)
            self.frames.append(frame)
            self.chunk = callee.bytecode.chunk
            self.ip = 0
            local = Environment(callee.closure)
            for name, value in zip(callee.bytecode.params, args):
                local.define(name, value)
            self.environment = local
            return
        self.type_error("Can only call functions.")

    def return_from_function(self) -> None:
        value = self.pop()
        if not self.frames:
            self.runtime_error("Cannot return from top-level code.")
        frame = self.frames.pop()
        self.chunk = frame.chunk
        self.ip = frame.ip
        self.environment = frame.environment
        self.push(value)

    def call_method(self, name: str, arity: int) -> None:
        args = [self.pop() for _ in range(arity)]
        args.reverse()
        receiver = self.pop()
        if isinstance(receiver, list) and name == "push":
            if arity != 1:
                self.runtime_error("array.push(value) expects 1 argument.")
            receiver.append(args[0])
            self.push(None)
            return
        if isinstance(receiver, list) and name == "clear":
            if arity != 0:
                self.runtime_error("array.clear() expects 0 arguments.")
            receiver.clear()
            self.push(None)
            return
        if isinstance(receiver, list) and name == "remove_at":
            if arity != 1:
                self.runtime_error("array.remove_at(index) expects 1 argument.")
            index = args[0]
            if not isinstance(index, int) or isinstance(index, bool):
                self.type_error("array.remove_at(index) expects an integer.")
            try:
                del receiver[index]
            except IndexError:
                self.runtime_error("Array index is out of bounds.")
            self.push(None)
            return
        if isinstance(receiver, list) and name == "is_empty":
            if arity != 0:
                self.runtime_error("array.is_empty() expects 0 arguments.")
            self.push(len(receiver) == 0)
            return
        self.type_error(f"Unsupported method '{name}'.")

    def make_array(self, count: int) -> None:
        values = [self.pop() for _ in range(count)]
        values.reverse()
        self.push(values)

    def make_struct(self, type_name: str, field_names: list[str]) -> None:
        values = [self.pop() for _ in range(len(field_names))]
        values.reverse()
        value = {"__type__": type_name}
        for name, field_value in zip(field_names, values):
            value[name] = field_value
        self.push(value)

    def get_field(self, name: str) -> None:
        value = self.pop()
        if isinstance(value, list) and name == "count":
            self.push(len(value))
            return
        if not isinstance(value, dict):
            self.type_error("Can only access fields on structs.")
        if name not in value:
            self.name_error(f"Struct has no field '{name}'.")
        self.push(value[name])

    def set_field(self, name: str) -> None:
        value = self.pop()
        receiver = self.pop()
        if not isinstance(receiver, dict):
            self.type_error("Can only assign fields on structs.")
        if name not in receiver:
            self.name_error(f"Struct has no field '{name}'.")
        receiver[name] = value

    def get_index(self) -> None:
        index = self.pop()
        value = self.pop()
        if not isinstance(value, list):
            self.type_error("Can only index arrays.")
        if not isinstance(index, int) or isinstance(index, bool):
            self.type_error("Array index must be an integer.")
        try:
            self.push(value[index])
        except IndexError:
            self.runtime_error("Array index is out of bounds.")

    def set_index(self) -> None:
        value = self.pop()
        index = self.pop()
        target = self.pop()
        if not isinstance(target, list):
            self.type_error("Can only index arrays.")
        if not isinstance(index, int) or isinstance(index, bool):
            self.type_error("Array index must be an integer.")
        try:
            target[index] = value
        except IndexError:
            self.runtime_error("Array index is out of bounds.")

    def get_iter(self) -> None:
        value = self.pop()
        if not isinstance(value, (list, range)):
            self.type_error("For loop expects an array or range(...).")
        self.push(iter(value))

    def iter_next(self, target: int, name: str) -> None:
        iterator = self.peek()
        try:
            value = next(iterator)
        except StopIteration:
            self.jump(target)
            return
        if name in self.environment.values:
            self.environment.assign(name, value)
        else:
            self.environment.define(name, value)

    def check_mutable(self, name: str) -> None:
        try:
            if self.environment.is_const(name):
                self.runtime_error(f"Cannot modify const variable '{name}'.")
        except KeyError:
            return

    def binary_add(self) -> None:
        right = self.pop()
        left = self.pop()
        if self.is_number(left) and self.is_number(right):
            self.push(left + right)
            return
        if isinstance(left, str) and isinstance(right, str):
            self.push(left + right)
            return
        self.type_error("Operator '+' expects two numbers or two strings.")

    def binary_number(self, operation: Callable[[object, object], object], message: str) -> None:
        right = self.pop()
        left = self.pop()
        self.require_numbers(left, right, message)
        self.push(operation(left, right))

    def binary_divide(self) -> None:
        right = self.pop()
        left = self.pop()
        self.require_numbers(left, right, "Operator '/' expects two numbers.")
        if right == 0:
            self.runtime_error("Division by zero.")
        self.push(left / right)

    def binary_modulo(self) -> None:
        right = self.pop()
        left = self.pop()
        self.require_numbers(left, right, "Operator '%' expects two numbers.")
        if right == 0:
            self.runtime_error("Modulo by zero.")
        self.push(left % right)

    def binary_compare(self, operation: Callable[[object, object], bool]) -> None:
        right = self.pop()
        left = self.pop()
        self.require_numbers(left, right, "Comparison expects two numbers.")
        self.push(operation(left, right))

    def push(self, value: object) -> None:
        self.stack.append(value)

    def pop(self) -> object:
        if not self.stack:
            self.runtime_error("Stack underflow.")
        return self.stack.pop()

    def peek(self) -> object:
        if not self.stack:
            self.runtime_error("Stack underflow.")
        return self.stack[-1]

    def jump(self, target: int) -> None:
        if target < 0 or target > len(self.chunk.instructions):
            self.runtime_error(f"Invalid jump target {target}.")
        self.ip = target

    def get_name(self, name: str) -> object:
        try:
            return self.environment.get(name)
        except KeyError:
            self.name_error(f"Undefined variable '{name}'.")

    def assign_name(self, name: str, value: object) -> None:
        try:
            self.environment.assign(name, value)
        except KeyError:
            self.name_error(f"Undefined variable '{name}'.")
        except PermissionError:
            self.runtime_error(f"Cannot assign to const variable '{name}'.")

    def stringify(self, value: object) -> str:
        if value is None:
            return "null"
        if value is True:
            return "true"
        if value is False:
            return "false"
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        if isinstance(value, list):
            return "[" + ", ".join(self.stringify(item) for item in value) + "]"
        if isinstance(value, dict) and "__type__" in value:
            fields = [
                f"{key} = {self.stringify(field_value)}"
                for key, field_value in value.items()
                if key != "__type__"
            ]
            return f"{value['__type__']} {{ " + ", ".join(fields) + " }"
        return str(value)

    def is_truthy(self, value: object) -> bool:
        if value is None or value is False:
            return False
        if self.is_number(value):
            return value != 0
        if isinstance(value, str):
            return value != ""
        return True

    def values_equal(self, left: object, right: object) -> bool:
        if left is None or right is None:
            return left is None and right is None
        if isinstance(left, bool) or isinstance(right, bool):
            return isinstance(left, bool) and isinstance(right, bool) and left == right
        if self.is_number(left) and self.is_number(right):
            return left == right
        if type(left) is not type(right):
            return False
        return left == right

    def is_number(self, value: object) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    def require_number(self, value: object, message: str) -> None:
        if not self.is_number(value):
            self.type_error(message)

    def require_numbers(self, left: object, right: object, message: str) -> None:
        if not self.is_number(left) or not self.is_number(right):
            self.type_error(message)

    def runtime_error(self, message: str) -> None:
        raise EasyRuntimeError(
            message,
            self.filename,
            self.line,
            self.column,
            self.source_line(self.line),
        )

    def name_error(self, message: str) -> None:
        raise EasyNameError(
            message,
            self.filename,
            self.line,
            self.column,
            self.source_line(self.line),
        )

    def type_error(self, node_or_message: object, message: str | None = None) -> None:
        text = str(node_or_message) if message is None else message
        raise EasyTypeError(
            text,
            self.filename,
            self.line,
            self.column,
            self.source_line(self.line),
        )

    @property
    def filename(self) -> str:
        return self.module.filename if self.module is not None else "<bytecode>"

    @property
    def line(self) -> int | None:
        return self.current_instruction.line if self.current_instruction is not None else None

    @property
    def column(self) -> int | None:
        return self.current_instruction.column if self.current_instruction is not None else None

    def source_line(self, line: int | None) -> str | None:
        if self.module is None or line is None:
            return None
        if 1 <= line <= len(self.module.source_lines):
            return self.module.source_lines[line - 1]
        return None
