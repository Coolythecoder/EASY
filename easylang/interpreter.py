from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .ast_nodes import (
    ArrayLiteral,
    AssignStatement,
    BinaryExpr,
    BlockStatement,
    BooleanLiteral,
    BreakStatement,
    ContinueStatement,
    Expression,
    ExpressionStatement,
    FieldAccessExpr,
    FieldAssignStatement,
    ForStatement,
    FunctionCall,
    FunctionDeclaration,
    GameDeclaration,
    GroupingExpr,
    IfStatement,
    ImportStatement,
    IndexAssignStatement,
    IndexExpr,
    LetStatement,
    NullLiteral,
    NumberLiteral,
    PrintStatement,
    Program,
    ReturnStatement,
    StringLiteral,
    StructDeclaration,
    StructLiteral,
    UnaryExpr,
    VariableExpr,
    WhileStatement,
)
from .environment import Environment
from .errors import (
    NameError as EasyNameError,
    RuntimeError as EasyRuntimeError,
    TypeError as EasyTypeError,
)
from .stdlib import BuiltinFunction, make_builtins
from .token import TokenType


class ReturnSignal(Exception):
    def __init__(self, value: object, statement: ReturnStatement) -> None:
        super().__init__()
        self.value = value
        self.statement = statement


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


@dataclass
class EasyFunction:
    declaration: FunctionDeclaration
    closure: Environment

    @property
    def name(self) -> str:
        return self.declaration.name

    @property
    def arity(self) -> int:
        return len(self.declaration.params)

    def call(self, interpreter: Interpreter, args: list[object], node: object) -> object:
        environment = Environment(self.closure)
        for param, value in zip(self.declaration.params, args):
            environment.define(param.name, value)

        try:
            interpreter.execute_block(self.declaration.body.statements, environment)
        except ReturnSignal as signal:
            return signal.value
        return None

    def __repr__(self) -> str:
        return f"<fn {self.name}>"


class Interpreter:
    """Walks the AST directly and evaluates E@SY code."""

    def __init__(
        self,
        filename: str = "<stdin>",
        source: str = "",
        output: Callable[[str], None] | None = None,
        input_func: Callable[[str], str] | None = None,
    ) -> None:
        self.filename = filename
        self.source = source
        self.lines = source.splitlines()
        self.output = output or print
        self.input = input_func or input
        self.globals = Environment()
        self.environment = self.globals
        for name, value in make_builtins().items():
            self.globals.define(name, value)

    def set_source(self, filename: str, source: str) -> None:
        self.filename = filename
        self.source = source
        self.lines = source.splitlines()

    def interpret(self, program: Program) -> object:
        result = None
        try:
            for statement in program.statements:
                result = self.execute(statement)
        except ReturnSignal as signal:
            self.runtime_error(signal.statement, "Cannot return from top-level code.")
        except BreakSignal:
            self.runtime_error(program, "break can only be used inside a loop.")
        except ContinueSignal:
            self.runtime_error(program, "continue can only be used inside a loop.")
        return result

    def execute(self, statement: object) -> object:
        if isinstance(statement, LetStatement):
            value = self.evaluate(statement.initializer)
            self.environment.define(statement.name, value, is_const=statement.is_const)
            return None

        if isinstance(statement, AssignStatement):
            value = self.evaluate(statement.value)
            try:
                self.environment.assign(statement.name, value)
            except KeyError:
                self.name_error(statement, f"Undefined variable '{statement.name}'.")
            except PermissionError:
                self.runtime_error(statement, f"Cannot assign to const variable '{statement.name}'.")
            return None

        if isinstance(statement, FieldAssignStatement):
            self.ensure_mutable_target(statement.target)
            value = self.evaluate(statement.value)
            self.assign_field(statement.target, value)
            return None

        if isinstance(statement, IndexAssignStatement):
            self.ensure_mutable_target(statement.target)
            value = self.evaluate(statement.value)
            target = self.evaluate(statement.target.object_expr)
            index = self.evaluate(statement.target.index)
            if not isinstance(target, list):
                self.type_error(statement.target, "Can only index arrays.")
            if not isinstance(index, int) or isinstance(index, bool):
                self.type_error(statement.target.index, "Array index must be an integer.")
            try:
                target[index] = value
            except IndexError:
                self.runtime_error(statement.target, "Array index is out of bounds.")
            return None

        if isinstance(statement, PrintStatement):
            value = self.evaluate(statement.expression)
            try:
                callee = self.environment.get("print")
            except KeyError:
                self.name_error(statement, "Undefined variable 'print'.")
            self.call_value(callee, [value], statement)
            return None

        if isinstance(statement, ExpressionStatement):
            return self.evaluate(statement.expression)

        if isinstance(statement, BlockStatement):
            self.execute_block(statement.statements, Environment(self.environment))
            return None

        if isinstance(statement, IfStatement):
            if self.is_truthy(self.evaluate(statement.condition)):
                self.execute(statement.then_branch)
            elif statement.else_branch is not None:
                self.execute(statement.else_branch)
            return None

        if isinstance(statement, WhileStatement):
            while self.is_truthy(self.evaluate(statement.condition)):
                try:
                    self.execute(statement.body)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
            return None

        if isinstance(statement, ForStatement):
            iterable = self.evaluate(statement.iterable)
            if not isinstance(iterable, (list, range)):
                self.type_error(statement.iterable, "For loop expects an array or range(...).")
            previous = self.environment
            loop_environment = Environment(previous)
            try:
                self.environment = loop_environment
                for value in iterable:
                    if statement.variable not in loop_environment.values:
                        loop_environment.define(statement.variable, value)
                    else:
                        loop_environment.assign(statement.variable, value)
                    try:
                        self.execute(statement.body)
                    except ContinueSignal:
                        continue
                    except BreakSignal:
                        break
            finally:
                self.environment = previous
            return None

        if isinstance(statement, GameDeclaration):
            return None

        if isinstance(statement, StructDeclaration):
            return None

        if isinstance(statement, ImportStatement):
            return None

        if isinstance(statement, FunctionDeclaration):
            function = EasyFunction(statement, self.environment)
            self.environment.define(statement.name, function)
            return None

        if isinstance(statement, ReturnStatement):
            value = None if statement.value is None else self.evaluate(statement.value)
            raise ReturnSignal(value, statement)

        if isinstance(statement, BreakStatement):
            raise BreakSignal()

        if isinstance(statement, ContinueStatement):
            raise ContinueSignal()

        self.runtime_error(statement, f"Unknown statement type {type(statement).__name__}.")

    def execute_block(self, statements: list[object], environment: Environment) -> None:
        previous = self.environment
        try:
            self.environment = environment
            for statement in statements:
                self.execute(statement)
        finally:
            self.environment = previous

    def evaluate(self, expression: Expression) -> object:
        if isinstance(expression, NumberLiteral):
            return expression.value
        if isinstance(expression, StringLiteral):
            return expression.value
        if isinstance(expression, BooleanLiteral):
            return expression.value
        if isinstance(expression, NullLiteral):
            return None
        if isinstance(expression, VariableExpr):
            try:
                return self.environment.get(expression.name)
            except KeyError:
                self.name_error(expression, f"Undefined variable '{expression.name}'.")
        if isinstance(expression, FieldAccessExpr):
            value = self.evaluate(expression.object_expr)
            if isinstance(value, list) and expression.field_name == "count":
                return len(value)
            if not isinstance(value, dict):
                self.type_error(expression, "Can only access fields on structs.")
            if expression.field_name not in value:
                self.name_error(expression, f"Struct has no field '{expression.field_name}'.")
            return value[expression.field_name]
        if isinstance(expression, IndexExpr):
            value = self.evaluate(expression.object_expr)
            index = self.evaluate(expression.index)
            if not isinstance(value, list):
                self.type_error(expression, "Can only index arrays.")
            if not isinstance(index, int) or isinstance(index, bool):
                self.type_error(expression.index, "Array index must be an integer.")
            try:
                return value[index]
            except IndexError:
                self.runtime_error(expression, "Array index is out of bounds.")
        if isinstance(expression, ArrayLiteral):
            return [self.evaluate(element) for element in expression.elements]
        if isinstance(expression, StructLiteral):
            value = {"__type__": expression.type_name}
            for field in expression.fields:
                value[field.name] = self.evaluate(field.value)
            return value
        if isinstance(expression, GroupingExpr):
            return self.evaluate(expression.expression)
        if isinstance(expression, UnaryExpr):
            return self.evaluate_unary(expression)
        if isinstance(expression, BinaryExpr):
            return self.evaluate_binary(expression)
        if isinstance(expression, FunctionCall):
            return self.evaluate_call(expression)

        self.runtime_error(expression, f"Unknown expression type {type(expression).__name__}.")

    def evaluate_unary(self, expression: UnaryExpr) -> object:
        value = self.evaluate(expression.operand)
        if expression.operator == TokenType.NOT:
            return not self.is_truthy(value)
        if expression.operator == TokenType.MINUS:
            self.require_number(value, expression, "Unary '-' expects a number.")
            return -value
        self.runtime_error(expression, "Unknown unary operator.")

    def evaluate_binary(self, expression: BinaryExpr) -> object:
        if expression.operator == TokenType.OR:
            left = self.evaluate(expression.left)
            if self.is_truthy(left):
                return True
            return self.is_truthy(self.evaluate(expression.right))

        if expression.operator == TokenType.AND:
            left = self.evaluate(expression.left)
            if not self.is_truthy(left):
                return False
            return self.is_truthy(self.evaluate(expression.right))

        left = self.evaluate(expression.left)
        right = self.evaluate(expression.right)
        operator = expression.operator

        if operator == TokenType.PLUS:
            if self.is_number(left) and self.is_number(right):
                return left + right
            if isinstance(left, str) and isinstance(right, str):
                return left + right
            self.type_error(expression, "Operator '+' expects two numbers or two strings.")

        if operator == TokenType.MINUS:
            self.require_numbers(left, right, expression, "Operator '-' expects two numbers.")
            return left - right

        if operator == TokenType.STAR:
            self.require_numbers(left, right, expression, "Operator '*' expects two numbers.")
            return left * right

        if operator == TokenType.SLASH:
            self.require_numbers(left, right, expression, "Operator '/' expects two numbers.")
            if right == 0:
                self.runtime_error(expression, "Division by zero.")
            return left / right

        if operator == TokenType.PERCENT:
            self.require_numbers(left, right, expression, "Operator '%' expects two numbers.")
            if right == 0:
                self.runtime_error(expression, "Modulo by zero.")
            return left % right

        if operator in {
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
            TokenType.LESS,
            TokenType.LESS_EQUAL,
        }:
            self.require_numbers(left, right, expression, "Comparison expects two numbers.")
            if operator == TokenType.GREATER:
                return left > right
            if operator == TokenType.GREATER_EQUAL:
                return left >= right
            if operator == TokenType.LESS:
                return left < right
            return left <= right

        if operator == TokenType.EQUAL_EQUAL:
            return self.values_equal(left, right)

        if operator == TokenType.BANG_EQUAL:
            return not self.values_equal(left, right)

        self.runtime_error(expression, "Unknown binary operator.")

    def evaluate_call(self, expression: FunctionCall) -> object:
        if isinstance(expression.callee, FieldAccessExpr):
            return self.evaluate_method_call(expression)
        callee = self.evaluate(expression.callee)
        arguments = [self.evaluate(argument) for argument in expression.arguments]
        return self.call_value(callee, arguments, expression)

    def evaluate_method_call(self, expression: FunctionCall) -> object:
        callee = expression.callee
        if not isinstance(callee, FieldAccessExpr):
            self.runtime_error(expression, "Unsupported method call.")
        receiver = self.evaluate(callee.object_expr)
        if isinstance(receiver, list) and callee.field_name == "push":
            self.ensure_mutable_target(callee.object_expr)
            if len(expression.arguments) != 1:
                self.runtime_error(expression, "array.push(value) expects 1 argument.")
            receiver.append(self.evaluate(expression.arguments[0]))
            return None
        if isinstance(receiver, list) and callee.field_name == "clear":
            self.ensure_mutable_target(callee.object_expr)
            if expression.arguments:
                self.runtime_error(expression, "array.clear() expects 0 arguments.")
            receiver.clear()
            return None
        if isinstance(receiver, list) and callee.field_name == "remove_at":
            self.ensure_mutable_target(callee.object_expr)
            if len(expression.arguments) != 1:
                self.runtime_error(expression, "array.remove_at(index) expects 1 argument.")
            index = self.evaluate(expression.arguments[0])
            if not isinstance(index, int) or isinstance(index, bool):
                self.type_error(expression.arguments[0], "array.remove_at(index) expects an integer.")
            try:
                del receiver[index]
            except IndexError:
                self.runtime_error(expression, "Array index is out of bounds.")
            return None
        if isinstance(receiver, list) and callee.field_name == "is_empty":
            if expression.arguments:
                self.runtime_error(expression, "array.is_empty() expects 0 arguments.")
            return len(receiver) == 0
        self.type_error(expression, f"Unsupported method '{callee.field_name}'.")

    def call_value(self, callee: object, arguments: list[object], node: object) -> object:
        if not hasattr(callee, "call") or not hasattr(callee, "arity"):
            self.type_error(node, "Can only call functions.")

        if len(arguments) != callee.arity:
            self.runtime_error(
                node,
                f"Expected {callee.arity} argument(s) but got {len(arguments)}.",
            )

        return callee.call(self, arguments, node)

    def assign_field(self, target: FieldAccessExpr, value: object) -> None:
        receiver = self.evaluate(target.object_expr)
        if not isinstance(receiver, dict):
            self.type_error(target, "Can only assign fields on structs.")
        if target.field_name not in receiver:
            self.name_error(target, f"Struct has no field '{target.field_name}'.")
        receiver[target.field_name] = value

    def ensure_mutable_target(self, expression: Expression) -> None:
        base = self.assignment_base(expression)
        if base is None:
            return
        try:
            if self.environment.is_const(base.name):
                self.runtime_error(expression, f"Cannot modify const variable '{base.name}'.")
        except KeyError:
            return

    def assignment_base(self, expression: Expression) -> VariableExpr | None:
        if isinstance(expression, VariableExpr):
            return expression
        if isinstance(expression, (FieldAccessExpr, IndexExpr)):
            return self.assignment_base(expression.object_expr)
        return None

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

    def require_number(self, value: object, node: object, message: str) -> None:
        if not self.is_number(value):
            self.type_error(node, message)

    def require_numbers(self, left: object, right: object, node: object, message: str) -> None:
        if not self.is_number(left) or not self.is_number(right):
            self.type_error(node, message)

    def runtime_error(self, node: object, message: str) -> None:
        raise EasyRuntimeError(
            message,
            self.filename,
            getattr(node, "line", None),
            getattr(node, "column", None),
            self.source_line(getattr(node, "line", None)),
        )

    def name_error(self, node: object, message: str) -> None:
        raise EasyNameError(
            message,
            self.filename,
            getattr(node, "line", None),
            getattr(node, "column", None),
            self.source_line(getattr(node, "line", None)),
        )

    def type_error(self, node: object, message: str) -> None:
        raise EasyTypeError(
            message,
            self.filename,
            getattr(node, "line", None),
            getattr(node, "column", None),
            self.source_line(getattr(node, "line", None)),
        )

    def source_line(self, line: int | None) -> str | None:
        if line is not None and 1 <= line <= len(self.lines):
            return self.lines[line - 1]
        return None
