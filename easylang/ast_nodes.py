from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .token import TokenType


@dataclass
class Program:
    statements: list[Statement]


@dataclass(kw_only=True)
class Node:
    line: int
    column: int


class Statement(Node):
    pass


class Expression(Node):
    pass


@dataclass
class NumberLiteral(Expression):
    value: int | float


@dataclass
class StringLiteral(Expression):
    value: str


@dataclass
class BooleanLiteral(Expression):
    value: bool


@dataclass
class NullLiteral(Expression):
    value: None = None


@dataclass
class VariableExpr(Expression):
    name: str


@dataclass
class FieldAccessExpr(Expression):
    object_expr: Expression
    field_name: str


@dataclass
class IndexExpr(Expression):
    object_expr: Expression
    index: Expression


@dataclass
class BinaryExpr(Expression):
    left: Expression
    operator: TokenType
    right: Expression


@dataclass
class UnaryExpr(Expression):
    operator: TokenType
    operand: Expression


@dataclass
class GroupingExpr(Expression):
    expression: Expression


@dataclass
class FunctionCall(Expression):
    callee: Expression
    arguments: list[Expression]


@dataclass
class ArrayLiteral(Expression):
    elements: list[Expression]


@dataclass
class StructLiteralField(Node):
    name: str
    value: Expression


@dataclass
class StructLiteral(Expression):
    type_name: str
    fields: list[StructLiteralField]


@dataclass
class GameSetting(Node):
    name: str
    value: Expression


@dataclass
class FunctionParam(Node):
    name: str
    type_name: str | None = None


@dataclass
class StructField(Node):
    name: str
    type_name: str


@dataclass
class StructDeclaration(Statement):
    name: str
    fields: list[StructField]


@dataclass
class ImportStatement(Statement):
    path: str


@dataclass
class LetStatement(Statement):
    name: str
    initializer: Expression
    type_name: str | None = None
    is_const: bool = False


@dataclass
class AssignStatement(Statement):
    name: str
    value: Expression


@dataclass
class FieldAssignStatement(Statement):
    target: FieldAccessExpr
    value: Expression


@dataclass
class IndexAssignStatement(Statement):
    target: IndexExpr
    value: Expression


@dataclass
class PrintStatement(Statement):
    expression: Expression


@dataclass
class ExpressionStatement(Statement):
    expression: Expression


@dataclass
class BlockStatement(Statement):
    statements: list[Statement]


@dataclass
class IfStatement(Statement):
    condition: Expression
    then_branch: BlockStatement
    else_branch: BlockStatement | IfStatement | None = None


@dataclass
class WhileStatement(Statement):
    condition: Expression
    body: BlockStatement


@dataclass
class ForStatement(Statement):
    variable: str
    iterable: Expression
    body: BlockStatement


@dataclass
class FunctionDeclaration(Statement):
    name: str
    params: list[FunctionParam]
    body: BlockStatement
    return_type: str = "void"


@dataclass
class ReturnStatement(Statement):
    value: Expression | None


@dataclass
class BreakStatement(Statement):
    pass


@dataclass
class ContinueStatement(Statement):
    pass


@dataclass
class GameDeclaration(Statement):
    name: str
    settings: list[GameSetting]


ASTValue = Any
