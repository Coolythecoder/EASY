from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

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
    GameSetting,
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
from .bytecode import BytecodeChunk, BytecodeFunction, BytecodeModule, OpCode
from .errors import RuntimeError as EasyRuntimeError
from .importer import parse_source_with_imports
from .token import TokenType
from .input_actions import normalize_input_actions
from .type_checker import check_ast


@dataclass(frozen=True)
class LoopContext:
    break_target: int | None
    continue_target: int
    scope_depth: int


class BytecodeCompiler:
    """Compiles the shared E@SY AST into stack-based bytecode."""

    def __init__(
        self,
        filename: str = "<stdin>",
        source: str = "",
        *,
        input_actions: dict[str, list[str]] | None = None,
    ) -> None:
        self.filename = filename
        self.source = source
        self.input_actions = input_actions
        self.chunk = BytecodeChunk()
        self.loop_stack: list[LoopContext] = []
        self.scope_depth = 0

    def compile(self, program: Program) -> BytecodeModule:
        check_ast(program, self.filename, self.source, input_actions=self.input_actions)
        has_game = any(isinstance(statement, GameDeclaration) for statement in program.statements)
        game = self.game_metadata(program)
        for statement in program.statements:
            self.compile_statement(statement)
        self.emit(OpCode.HALT)
        return BytecodeModule(
            self.chunk,
            filename=self.filename,
            source_lines=self.source.splitlines(),
            has_game=has_game,
            game=game,
            input_actions=normalize_input_actions(self.input_actions),
        )

    def game_metadata(self, program: Program) -> dict[str, object]:
        for statement in program.statements:
            if isinstance(statement, GameDeclaration):
                settings: dict[str, object] = {"name": statement.name}
                for setting in statement.settings:
                    settings[setting.name] = self.constant_game_setting(setting)
                return settings
        return {}

    def constant_game_setting(self, setting: GameSetting) -> object:
        try:
            return self.evaluate_constant(setting.value)
        except EasyRuntimeError:
            self.error(setting, f"Game setting '{setting.name}' must be a compile-time constant.")

    def evaluate_constant(self, expression: Expression) -> object:
        if isinstance(expression, NumberLiteral):
            return expression.value
        if isinstance(expression, StringLiteral):
            return expression.value
        if isinstance(expression, BooleanLiteral):
            return expression.value
        if isinstance(expression, NullLiteral):
            return None
        if isinstance(expression, GroupingExpr):
            return self.evaluate_constant(expression.expression)
        if isinstance(expression, UnaryExpr):
            value = self.evaluate_constant(expression.operand)
            if expression.operator == TokenType.MINUS and isinstance(value, (int, float)) and not isinstance(value, bool):
                return -value
            if expression.operator == TokenType.NOT and isinstance(value, bool):
                return not value
        if isinstance(expression, BinaryExpr):
            left = self.evaluate_constant(expression.left)
            right = self.evaluate_constant(expression.right)
            if expression.operator == TokenType.PLUS:
                if isinstance(left, (int, float)) and isinstance(right, (int, float)):
                    return left + right
                if isinstance(left, str) and isinstance(right, str):
                    return left + right
            if expression.operator == TokenType.MINUS and isinstance(left, (int, float)) and isinstance(right, (int, float)):
                return left - right
            if expression.operator == TokenType.STAR and isinstance(left, (int, float)) and isinstance(right, (int, float)):
                return left * right
            if expression.operator == TokenType.SLASH and isinstance(left, (int, float)) and isinstance(right, (int, float)):
                if right == 0:
                    raise EasyRuntimeError("Division by zero.")
                return left / right
        raise EasyRuntimeError("Not a constant expression.")

    def compile_statement(self, statement: object) -> None:
        if isinstance(statement, (GameDeclaration, StructDeclaration, ImportStatement)):
            return

        if isinstance(statement, LetStatement):
            self.compile_expression(statement.initializer)
            self.emit(
                OpCode.DEFINE_NAME,
                [statement.name, statement.is_const],
                node=statement,
            )
            return

        if isinstance(statement, AssignStatement):
            self.compile_expression(statement.value)
            self.emit(OpCode.STORE_NAME, statement.name, node=statement)
            return

        if isinstance(statement, FieldAssignStatement):
            self.emit_mutability_check(statement.target)
            self.compile_expression(statement.target.object_expr)
            self.compile_expression(statement.value)
            self.emit(OpCode.FIELD_SET, statement.target.field_name, node=statement)
            return

        if isinstance(statement, IndexAssignStatement):
            self.emit_mutability_check(statement.target)
            self.compile_expression(statement.target.object_expr)
            self.compile_expression(statement.target.index)
            self.compile_expression(statement.value)
            self.emit(OpCode.INDEX_SET, node=statement)
            return

        if isinstance(statement, PrintStatement):
            self.compile_expression(statement.expression)
            self.emit(OpCode.PRINT, node=statement)
            return

        if isinstance(statement, ExpressionStatement):
            self.compile_expression(statement.expression)
            self.emit(OpCode.POP, node=statement)
            return

        if isinstance(statement, BlockStatement):
            self.begin_scope(statement)
            for child in statement.statements:
                self.compile_statement(child)
            self.end_scope(statement)
            return

        if isinstance(statement, IfStatement):
            self.compile_if(statement)
            return

        if isinstance(statement, WhileStatement):
            self.compile_while(statement)
            return

        if isinstance(statement, ForStatement):
            self.compile_for(statement)
            return

        if isinstance(statement, FunctionDeclaration):
            function = self.compile_function(statement)
            index = self.chunk.add_constant(function)
            self.emit(OpCode.MAKE_FUNCTION, index, node=statement)
            self.emit(OpCode.DEFINE_NAME, [statement.name, True], node=statement)
            return

        if isinstance(statement, ReturnStatement):
            if statement.value is None:
                self.emit_constant(None, statement)
            else:
                self.compile_expression(statement.value)
            self.emit(OpCode.RETURN, node=statement)
            return

        if isinstance(statement, BreakStatement):
            if not self.loop_stack:
                self.error(statement, "break can only be used inside a loop.")
            context = self.loop_stack[-1]
            for _ in range(self.scope_depth - context.scope_depth):
                self.emit(OpCode.EXIT_SCOPE, node=statement)
            jump = self.emit(OpCode.JUMP, None, node=statement)
            self.patch_break_later(jump)
            return

        if isinstance(statement, ContinueStatement):
            if not self.loop_stack:
                self.error(statement, "continue can only be used inside a loop.")
            context = self.loop_stack[-1]
            for _ in range(self.scope_depth - context.scope_depth):
                self.emit(OpCode.EXIT_SCOPE, node=statement)
            self.emit(OpCode.JUMP, context.continue_target, node=statement)
            return

        self.error(statement, f"Cannot compile statement {type(statement).__name__}.")

    def compile_if(self, statement: IfStatement) -> None:
        self.compile_expression(statement.condition)
        self.emit(OpCode.TO_BOOL, node=statement.condition)
        false_jump = self.emit(OpCode.JUMP_IF_FALSE, None, node=statement.condition)
        self.emit(OpCode.POP, node=statement.condition)
        self.compile_statement(statement.then_branch)
        end_jump = self.emit(OpCode.JUMP, None, node=statement)
        self.patch(false_jump)
        self.emit(OpCode.POP, node=statement.condition)
        if statement.else_branch is not None:
            self.compile_statement(statement.else_branch)
        self.patch(end_jump)

    def compile_while(self, statement: WhileStatement) -> None:
        loop_start = self.current_offset()
        self.compile_expression(statement.condition)
        self.emit(OpCode.TO_BOOL, node=statement.condition)
        exit_jump = self.emit(OpCode.JUMP_IF_FALSE, None, node=statement.condition)
        self.emit(OpCode.POP, node=statement.condition)

        context = LoopContext(break_target=None, continue_target=loop_start, scope_depth=self.scope_depth)
        self.loop_stack.append(context)
        self.compile_statement(statement.body)
        breaks = self.collect_breaks_for(context)
        self.loop_stack.pop()

        self.emit(OpCode.JUMP, loop_start, node=statement)
        self.patch(exit_jump)
        self.emit(OpCode.POP, node=statement.condition)
        for jump in breaks:
            self.patch_to(jump, self.current_offset())

    def compile_for(self, statement: ForStatement) -> None:
        self.begin_scope(statement)
        self.compile_expression(statement.iterable)
        self.emit(OpCode.GET_ITER, node=statement.iterable)
        loop_start = self.current_offset()
        iter_jump = self.emit(OpCode.ITER_NEXT, [None, statement.variable], node=statement)

        context = LoopContext(break_target=None, continue_target=loop_start, scope_depth=self.scope_depth)
        self.loop_stack.append(context)
        self.compile_statement(statement.body)
        breaks = self.collect_breaks_for(context)
        self.loop_stack.pop()

        self.emit(OpCode.JUMP, loop_start, node=statement)
        self.patch_to(iter_jump, [self.current_offset(), statement.variable])
        cleanup_start = self.current_offset()
        self.emit(OpCode.POP, node=statement)
        self.end_scope(statement)
        for jump in breaks:
            self.patch_to(jump, cleanup_start)

    def compile_function(self, statement: FunctionDeclaration) -> BytecodeFunction:
        compiler = BytecodeCompiler(self.filename, self.source, input_actions=self.input_actions)
        for child in statement.body.statements:
            compiler.compile_statement(child)
        compiler.emit_constant(None, statement)
        compiler.emit(OpCode.RETURN, node=statement)
        params = [param.name for param in statement.params]
        return BytecodeFunction(statement.name, params, compiler.chunk)

    def compile_expression(self, expression: Expression) -> None:
        if isinstance(expression, NumberLiteral):
            self.emit_constant(expression.value, expression)
            return
        if isinstance(expression, StringLiteral):
            self.emit_constant(expression.value, expression)
            return
        if isinstance(expression, BooleanLiteral):
            self.emit_constant(expression.value, expression)
            return
        if isinstance(expression, NullLiteral):
            self.emit_constant(None, expression)
            return
        if isinstance(expression, VariableExpr):
            self.emit(OpCode.LOAD_NAME, expression.name, node=expression)
            return
        if isinstance(expression, GroupingExpr):
            self.compile_expression(expression.expression)
            return
        if isinstance(expression, UnaryExpr):
            self.compile_expression(expression.operand)
            if expression.operator == TokenType.NOT:
                self.emit(OpCode.NOT, node=expression)
                return
            if expression.operator == TokenType.MINUS:
                self.emit(OpCode.NEGATE, node=expression)
                return
            self.error(expression, "Unknown unary operator.")
        if isinstance(expression, BinaryExpr):
            self.compile_binary(expression)
            return
        if isinstance(expression, FunctionCall):
            self.compile_call(expression)
            return
        if isinstance(expression, FieldAccessExpr):
            self.compile_expression(expression.object_expr)
            self.emit(OpCode.FIELD_GET, expression.field_name, node=expression)
            return
        if isinstance(expression, IndexExpr):
            self.compile_expression(expression.object_expr)
            self.compile_expression(expression.index)
            self.emit(OpCode.INDEX_GET, node=expression)
            return
        if isinstance(expression, ArrayLiteral):
            for element in expression.elements:
                self.compile_expression(element)
            self.emit(OpCode.ARRAY, len(expression.elements), node=expression)
            return
        if isinstance(expression, StructLiteral):
            for field in expression.fields:
                self.compile_expression(field.value)
            self.emit(
                OpCode.STRUCT,
                [expression.type_name, [field.name for field in expression.fields]],
                node=expression,
            )
            return
        self.error(expression, f"Cannot compile expression {type(expression).__name__}.")

    def compile_binary(self, expression: BinaryExpr) -> None:
        if expression.operator == TokenType.AND:
            self.compile_expression(expression.left)
            self.emit(OpCode.TO_BOOL, node=expression.left)
            false_jump = self.emit(OpCode.JUMP_IF_FALSE, None, node=expression)
            self.emit(OpCode.POP, node=expression.left)
            self.compile_expression(expression.right)
            self.emit(OpCode.TO_BOOL, node=expression.right)
            end_jump = self.emit(OpCode.JUMP, None, node=expression)
            self.patch(false_jump)
            self.patch(end_jump)
            return

        if expression.operator == TokenType.OR:
            self.compile_expression(expression.left)
            self.emit(OpCode.TO_BOOL, node=expression.left)
            true_jump = self.emit(OpCode.JUMP_IF_TRUE, None, node=expression)
            self.emit(OpCode.POP, node=expression.left)
            self.compile_expression(expression.right)
            self.emit(OpCode.TO_BOOL, node=expression.right)
            self.patch(true_jump)
            return

        self.compile_expression(expression.left)
        self.compile_expression(expression.right)
        opcodes = {
            TokenType.PLUS: OpCode.ADD,
            TokenType.MINUS: OpCode.SUBTRACT,
            TokenType.STAR: OpCode.MULTIPLY,
            TokenType.SLASH: OpCode.DIVIDE,
            TokenType.PERCENT: OpCode.MODULO,
            TokenType.EQUAL_EQUAL: OpCode.EQUAL,
            TokenType.BANG_EQUAL: OpCode.NOT_EQUAL,
            TokenType.LESS: OpCode.LESS,
            TokenType.LESS_EQUAL: OpCode.LESS_EQUAL,
            TokenType.GREATER: OpCode.GREATER,
            TokenType.GREATER_EQUAL: OpCode.GREATER_EQUAL,
        }
        opcode = opcodes.get(expression.operator)
        if opcode is None:
            self.error(expression, "Unknown binary operator.")
        self.emit(opcode, node=expression)

    def compile_call(self, expression: FunctionCall) -> None:
        if isinstance(expression.callee, FieldAccessExpr):
            method = expression.callee.field_name
            if method in {"push", "clear", "remove_at"}:
                self.emit_mutability_check(expression.callee.object_expr)
            self.compile_expression(expression.callee.object_expr)
            for argument in expression.arguments:
                self.compile_expression(argument)
            self.emit(OpCode.CALL_METHOD, [method, len(expression.arguments)], node=expression)
            return

        self.compile_expression(expression.callee)
        for argument in expression.arguments:
            self.compile_expression(argument)
        self.emit(OpCode.CALL, len(expression.arguments), node=expression)

    def begin_scope(self, node: object) -> None:
        self.emit(OpCode.ENTER_SCOPE, node=node)
        self.scope_depth += 1

    def end_scope(self, node: object) -> None:
        self.scope_depth -= 1
        self.emit(OpCode.EXIT_SCOPE, node=node)

    def emit_mutability_check(self, expression: Expression) -> None:
        base = self.assignment_base(expression)
        if base is not None:
            self.emit(OpCode.CHECK_MUTABLE, base.name, node=expression)

    def assignment_base(self, expression: Expression) -> VariableExpr | None:
        if isinstance(expression, VariableExpr):
            return expression
        if isinstance(expression, (FieldAccessExpr, IndexExpr)):
            return self.assignment_base(expression.object_expr)
        return None

    def emit_constant(self, value: object, node: object) -> None:
        self.emit(OpCode.LOAD_CONST, self.chunk.add_constant(value), node=node)

    def emit(self, opcode: OpCode, operand: object = None, *, node: object | None = None) -> int:
        return self.chunk.emit(
            opcode,
            operand,
            line=getattr(node, "line", None),
            column=getattr(node, "column", None),
        )

    def patch(self, index: int) -> None:
        self.patch_to(index, self.current_offset())

    def patch_to(self, index: int, operand: object) -> None:
        self.chunk.patch(index, operand)

    def current_offset(self) -> int:
        return len(self.chunk.instructions)

    def patch_break_later(self, jump: int) -> None:
        if not hasattr(self, "_break_jumps"):
            self._break_jumps: dict[int, list[int]] = {}
        self._break_jumps.setdefault(id(self.loop_stack[-1]), []).append(jump)

    def collect_breaks_for(self, context: LoopContext) -> list[int]:
        jumps = getattr(self, "_break_jumps", {}).pop(id(context), [])
        return list(jumps)

    def error(self, node: object, message: str) -> None:
        raise EasyRuntimeError(
            message,
            self.filename,
            getattr(node, "line", None),
            getattr(node, "column", None),
            self.source_line(getattr(node, "line", None)),
        )

    def source_line(self, line: int | None) -> str | None:
        lines = self.source.splitlines()
        if line is not None and 1 <= line <= len(lines):
            return lines[line - 1]
        return None


def compile_ast_to_bytecode(
    program: Program,
    filename: str = "<stdin>",
    source: str = "",
    *,
    input_actions: dict[str, list[str]] | None = None,
) -> BytecodeModule:
    return BytecodeCompiler(filename, source, input_actions=input_actions).compile(program)


def compile_source_to_bytecode(
    source: str,
    filename: str = "<stdin>",
    *,
    input_actions: dict[str, list[str]] | None = None,
) -> BytecodeModule:
    program = parse_source_with_imports(source, filename)
    return compile_ast_to_bytecode(program, filename, source, input_actions=input_actions)


def compile_file_to_bytecode(
    path: Path,
    *,
    input_actions: dict[str, list[str]] | None = None,
) -> BytecodeModule:
    source = path.read_text(encoding="utf-8")
    return compile_source_to_bytecode(source, str(path), input_actions=input_actions)
