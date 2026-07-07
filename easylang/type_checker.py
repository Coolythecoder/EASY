from __future__ import annotations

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
from .assets import ASSET_LOADER_EXTENSIONS, validate_asset_extension, validate_asset_path
from .diagnostics import with_suggestion
from .errors import TypeError as EasyTypeError
from .game_api import BUILTIN_FUNCTIONS
from .input_actions import normalize_input_actions
from .symbols import ANY_TYPE, NUMBER_TYPE, VALUE_TYPES, FunctionSymbol, Scope
from .token import TokenType


UNKNOWN_ARRAY = "array<unknown>"


class TypeChecker:
    def __init__(
        self,
        filename: str = "<stdin>",
        source: str = "",
        *,
        input_actions: dict[str, list[str]] | None = None,
    ) -> None:
        self.filename = filename
        self.source = source
        self.lines = source.splitlines()
        self.input_actions = normalize_input_actions(input_actions)
        self.globals = Scope()
        self.scope = self.globals
        self.functions: dict[str, FunctionSymbol] = dict(BUILTIN_FUNCTIONS)
        self._function_nodes: dict[str, FunctionDeclaration] = {}
        self.structs: dict[str, StructDeclaration] = {}
        self.current_return_type: str | None = None
        self.program_has_game = False
        self.scene_names: set[str] = set()
        self.loop_depth = 0

    def check(self, program: Program) -> Program:
        self.program_has_game = any(
            isinstance(statement, GameDeclaration) for statement in program.statements
        )
        self.check_game_declaration_count(program)
        setattr(program, "has_game", self.program_has_game)

        self._collect_structs(program)
        self._collect_function_signatures(program)
        self.scene_names = self.collect_scene_names()
        setattr(program, "scene_names", sorted(self.scene_names))

        for statement in program.statements:
            if not isinstance(statement, (FunctionDeclaration, StructDeclaration, ImportStatement)):
                self.check_statement(statement)

        self.check_game_function_signatures()

        for statement in program.statements:
            if isinstance(statement, FunctionDeclaration):
                self.check_function_body(statement)

        return program

    def _collect_structs(self, program: Program) -> None:
        for statement in program.statements:
            if not isinstance(statement, StructDeclaration):
                continue
            if statement.name in VALUE_TYPES or statement.name in {"null", "range", "array"}:
                self.error(statement, f"Struct name '{statement.name}' is reserved.")
            if statement.name in self.structs:
                self.error(statement, f"Struct '{statement.name}' is already defined.")
            seen_fields: set[str] = set()
            for field in statement.fields:
                if field.name in seen_fields:
                    self.error(field, f"Field '{field.name}' is already defined in struct '{statement.name}'.")
                seen_fields.add(field.name)
                self.require_known_type(field.type_name, field)
                if field.type_name == "void":
                    self.error(field, f"Field '{field.name}' cannot have type void.")
            self.structs[statement.name] = statement

    def _collect_function_signatures(self, program: Program) -> None:
        for statement in program.statements:
            if not isinstance(statement, FunctionDeclaration):
                continue

            if statement.name in self.functions and self.functions[statement.name].builtin:
                self.error(statement, f"Cannot redefine built-in function '{statement.name}'.")
            if statement.name in self._function_nodes:
                self.error(statement, f"Function '{statement.name}' is already defined.")

            self._function_nodes[statement.name] = statement
            param_types = []
            seen_params: set[str] = set()
            for param in statement.params:
                if param.name in seen_params:
                    self.error(param, f"Parameter '{param.name}' is already defined.")
                seen_params.add(param.name)
                if param.type_name is None:
                    self.error(param, f"Parameter '{param.name}' needs a type annotation.")
                self.require_known_type(param.type_name, param)
                if param.type_name == "void":
                    self.error(param, f"Parameter '{param.name}' cannot have type void.")
                param_types.append(param.type_name)

            self.require_known_type(statement.return_type, statement)
            self.functions[statement.name] = FunctionSymbol(
                statement.name,
                param_types,
                statement.return_type,
            )

    def check_function_body(self, statement: FunctionDeclaration) -> None:
        previous_scope = self.scope
        previous_return_type = self.current_return_type
        self.scope = Scope(self.globals)
        self.current_return_type = statement.return_type

        for param in statement.params:
            self.scope.define(param.name, param.type_name or "void")

        self.check_statement(statement.body)
        if statement.return_type != "void" and not self.block_guarantees_return(statement.body):
            self.error(
                statement,
                f"Function '{statement.name}' must return {statement.return_type}.",
            )

        self.scope = previous_scope
        self.current_return_type = previous_return_type

    def check_statement(self, statement: object) -> None:
        if isinstance(statement, GameDeclaration):
            self.check_game_declaration(statement)
            return

        if isinstance(statement, StructDeclaration):
            return

        if isinstance(statement, ImportStatement):
            self.error(statement, "Imports must be resolved before type checking.")

        if isinstance(statement, LetStatement):
            if self.scope.resolve_current(statement.name):
                self.error(statement, f"Variable '{statement.name}' is already defined in this scope.")
            value_type = self.check_expression(statement.initializer)
            declared_type = statement.type_name or value_type
            self.require_known_type(declared_type, statement)
            if declared_type == "void":
                self.error(statement, f"Variable '{statement.name}' cannot have type void.")
            if not self.is_assignable(declared_type, value_type):
                self.error(
                    statement.initializer,
                    f"Cannot assign {value_type} to variable '{statement.name}' of type {declared_type}.",
                )
            self.coerce_expression_type(statement.initializer, declared_type, value_type)
            self.scope.define(statement.name, declared_type, is_const=statement.is_const)
            setattr(statement, "inferred_type", declared_type)
            return

        if isinstance(statement, AssignStatement):
            symbol = self.scope.assignable(statement.name)
            if symbol is None:
                self.error(
                    statement,
                    with_suggestion(
                        f"Undefined variable '{statement.name}'.",
                        statement.name,
                        self.visible_variable_names(),
                    ),
                )
            if symbol.is_const:
                self.error(statement, f"Cannot assign to const variable '{statement.name}'.")
            value_type = self.check_expression(statement.value)
            if not self.is_assignable(symbol.type_name, value_type):
                self.error(
                    statement.value,
                    f"Cannot assign {value_type} to variable '{statement.name}' of type {symbol.type_name}.",
                )
            self.coerce_expression_type(statement.value, symbol.type_name, value_type)
            return

        if isinstance(statement, FieldAssignStatement):
            self.ensure_mutable_target(statement.target)
            target_type = self.check_field_access(statement.target)
            value_type = self.check_expression(statement.value)
            if not self.is_assignable(target_type, value_type):
                self.error(
                    statement.value,
                    f"Cannot assign {value_type} to field '{statement.target.field_name}' of type {target_type}.",
                )
            self.coerce_expression_type(statement.value, target_type, value_type)
            return

        if isinstance(statement, IndexAssignStatement):
            self.ensure_mutable_target(statement.target)
            target_type = self.check_index_expression(statement.target)
            value_type = self.check_expression(statement.value)
            if not self.is_assignable(target_type, value_type):
                self.error(statement.value, f"Cannot assign {value_type} to indexed value of type {target_type}.")
            self.coerce_expression_type(statement.value, target_type, value_type)
            return

        if isinstance(statement, ForStatement):
            self.check_for_statement(statement)
            return

        if isinstance(statement, PrintStatement):
            self.check_call("print", [statement.expression], statement)
            return

        if isinstance(statement, ExpressionStatement):
            self.check_expression(statement.expression)
            return

        if isinstance(statement, BlockStatement):
            self.check_block(statement)
            return

        if isinstance(statement, IfStatement):
            condition_type = self.check_expression(statement.condition)
            if condition_type != "bool":
                self.error(statement.condition, "If condition must be bool.")
            self.check_statement(statement.then_branch)
            if statement.else_branch is not None:
                self.check_statement(statement.else_branch)
            return

        if isinstance(statement, WhileStatement):
            condition_type = self.check_expression(statement.condition)
            if condition_type != "bool":
                self.error(statement.condition, "While condition must be bool.")
            self.loop_depth += 1
            try:
                self.check_statement(statement.body)
            finally:
                self.loop_depth -= 1
            return

        if isinstance(statement, ReturnStatement):
            self.check_return(statement)
            return

        if isinstance(statement, BreakStatement):
            if self.loop_depth < 1:
                self.error(statement, "break can only be used inside a loop.")
            return

        if isinstance(statement, ContinueStatement):
            if self.loop_depth < 1:
                self.error(statement, "continue can only be used inside a loop.")
            return

        if isinstance(statement, FunctionDeclaration):
            return

        self.error(statement, f"Cannot type-check statement {type(statement).__name__}.")

    def check_block(self, block: BlockStatement) -> None:
        previous_scope = self.scope
        self.scope = Scope(previous_scope)
        try:
            for child in block.statements:
                self.check_statement(child)
        finally:
            self.scope = previous_scope

    def check_for_statement(self, statement: ForStatement) -> None:
        iterable_type = self.check_expression(statement.iterable)
        if self.is_array_type(iterable_type):
            element_type = self.array_element_type(iterable_type)
            if element_type == "unknown":
                self.error(statement.iterable, "Cannot infer element type for empty array loop.")
            setattr(statement, "iterable_kind", "array")
            setattr(statement, "loop_variable_type", element_type)
        elif iterable_type == "range":
            element_type = "int"
            setattr(statement, "iterable_kind", "range")
            setattr(statement, "loop_variable_type", element_type)
        else:
            self.error(statement.iterable, f"For loop expects array<T> or range(...), got {iterable_type}.")

        previous_scope = self.scope
        self.scope = Scope(previous_scope)
        try:
            if self.scope.resolve_current(statement.variable):
                self.error(statement, f"Loop variable '{statement.variable}' is already defined.")
            self.scope.define(statement.variable, element_type)
            self.loop_depth += 1
            try:
                self.check_statement(statement.body)
            finally:
                self.loop_depth -= 1
        finally:
            self.scope = previous_scope

    def check_game_declaration(self, statement: GameDeclaration) -> None:
        allowed = {
            "width": "int",
            "height": "int",
            "title": "string",
            "fps": "int",
        }
        seen: set[str] = set()
        for setting in statement.settings:
            if setting.name not in allowed:
                self.error(setting, f"Unknown game setting '{setting.name}'.")
            if setting.name in seen:
                self.error(setting, f"Duplicate game setting '{setting.name}'.")
            seen.add(setting.name)
            value_type = self.check_expression(setting.value)
            expected = allowed[setting.name]
            if not self.is_assignable(expected, value_type):
                self.error(
                    setting.value,
                    f"Game setting '{setting.name}' expects {expected}, got {value_type}.",
                )

    def check_game_declaration_count(self, program: Program) -> None:
        game_declarations = [
            statement
            for statement in program.statements
            if isinstance(statement, GameDeclaration)
        ]
        if len(game_declarations) > 1:
            self.error(game_declarations[1], "Only one game block is allowed.")

    def check_game_function_signatures(self) -> None:
        if not self.program_has_game:
            return

        expected = {
            "init": ([], "void"),
            "update": (["float"], "void"),
            "draw": ([], "void"),
        }
        for name, (param_types, return_type) in expected.items():
            symbol = self.functions.get(name)
            if symbol is None or symbol.builtin:
                continue
            if symbol.param_types != param_types or symbol.return_type != return_type:
                self.error(
                    self.find_function_node(name),
                    f"Special game function '{name}' must have signature {self.signature_text(name, param_types, return_type)}.",
                )

    def check_return(self, statement: ReturnStatement) -> None:
        if self.current_return_type is None:
            self.error(statement, "Cannot return from top-level code.")

        if statement.value is None:
            value_type = "void"
        else:
            value_type = self.check_expression(statement.value)

        if self.current_return_type == "void" and statement.value is not None:
            self.error(statement, "Cannot return a value from a void function.")

        if not self.is_assignable(self.current_return_type, value_type):
            self.error(
                statement,
                f"Cannot return {value_type} from function returning {self.current_return_type}.",
            )
        if statement.value is not None:
            self.coerce_expression_type(statement.value, self.current_return_type, value_type)

    def check_expression(self, expression: Expression) -> str:
        if isinstance(expression, NumberLiteral):
            type_name = "float" if isinstance(expression.value, float) else "int"
            return self.annotate(expression, type_name)

        if isinstance(expression, StringLiteral):
            return self.annotate(expression, "string")

        if isinstance(expression, BooleanLiteral):
            return self.annotate(expression, "bool")

        if isinstance(expression, NullLiteral):
            return self.annotate(expression, "null")

        if isinstance(expression, VariableExpr):
            symbol = self.scope.resolve(expression.name)
            if symbol is None:
                self.error(
                    expression,
                    with_suggestion(
                        f"Undefined variable '{expression.name}'.",
                        expression.name,
                        self.visible_variable_names(),
                    ),
                )
            return self.annotate(expression, symbol.type_name)

        if isinstance(expression, GroupingExpr):
            return self.annotate(expression, self.check_expression(expression.expression))

        if isinstance(expression, UnaryExpr):
            return self.check_unary(expression)

        if isinstance(expression, BinaryExpr):
            return self.check_binary(expression)

        if isinstance(expression, FieldAccessExpr):
            return self.annotate(expression, self.check_field_access(expression))

        if isinstance(expression, IndexExpr):
            return self.annotate(expression, self.check_index_expression(expression))

        if isinstance(expression, ArrayLiteral):
            return self.annotate(expression, self.check_array_literal(expression))

        if isinstance(expression, StructLiteral):
            return self.annotate(expression, self.check_struct_literal(expression))

        if isinstance(expression, FunctionCall):
            if isinstance(expression.callee, FieldAccessExpr):
                return self.annotate(expression, self.check_method_call(expression))
            if not isinstance(expression.callee, VariableExpr):
                self.error(expression, "Can only call named functions or supported methods in compiled code.")
            return self.annotate(
                expression,
                self.check_call(expression.callee.name, expression.arguments, expression),
            )

        self.error(expression, f"Cannot type-check expression {type(expression).__name__}.")

    def check_unary(self, expression: UnaryExpr) -> str:
        operand_type = self.check_expression(expression.operand)
        if expression.operator == TokenType.NOT:
            if operand_type != "bool":
                self.error(expression, "Operator 'not' expects bool.")
            return self.annotate(expression, "bool")

        if expression.operator == TokenType.MINUS:
            if not self.is_number(operand_type):
                self.error(expression, "Unary '-' expects int or float.")
            return self.annotate(expression, operand_type)

        self.error(expression, "Unknown unary operator.")

    def check_binary(self, expression: BinaryExpr) -> str:
        if expression.operator in {TokenType.AND, TokenType.OR}:
            left_type = self.check_expression(expression.left)
            right_type = self.check_expression(expression.right)
            if left_type != "bool" or right_type != "bool":
                self.error(expression, "Operators 'and' and 'or' expect bool operands.")
            return self.annotate(expression, "bool")

        left_type = self.check_expression(expression.left)
        right_type = self.check_expression(expression.right)

        if expression.operator in {
            TokenType.PLUS,
            TokenType.MINUS,
            TokenType.STAR,
            TokenType.SLASH,
            TokenType.PERCENT,
        }:
            if not self.is_number(left_type) or not self.is_number(right_type):
                self.error(
                    expression,
                    f"Operator '{self.operator_text(expression.operator)}' expects numbers.",
                )
            if expression.operator == TokenType.SLASH:
                return self.annotate(expression, "float")
            return self.annotate(expression, self.numeric_result(left_type, right_type))

        if expression.operator in {
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
            TokenType.LESS,
            TokenType.LESS_EQUAL,
        }:
            if not self.is_number(left_type) or not self.is_number(right_type):
                self.error(expression, "Comparison expects numbers.")
            return self.annotate(expression, "bool")

        if expression.operator in {TokenType.EQUAL_EQUAL, TokenType.BANG_EQUAL}:
            if not self.types_overlap(left_type, right_type):
                self.error(expression, "Equality operands must have compatible types.")
            return self.annotate(expression, "bool")

        self.error(expression, "Unknown binary operator.")

    def check_field_access(self, expression: FieldAccessExpr) -> str:
        object_type = self.check_expression(expression.object_expr)
        if self.is_array_type(object_type) and expression.field_name == "count":
            return "int"
        struct = self.structs.get(object_type)
        if struct is None:
            self.error(expression, f"Type {object_type} has no field '{expression.field_name}'.")
        for field in struct.fields:
            if field.name == expression.field_name:
                return field.type_name
        self.error(
            expression,
            with_suggestion(
                f"Struct '{object_type}' has no field '{expression.field_name}'.",
                expression.field_name,
                [field.name for field in struct.fields],
            ),
        )

    def check_index_expression(self, expression: IndexExpr) -> str:
        object_type = self.check_expression(expression.object_expr)
        index_type = self.check_expression(expression.index)
        if index_type != "int":
            self.error(expression.index, "Array index must be int.")
        if not self.is_array_type(object_type):
            self.error(expression, f"Can only index arrays, got {object_type}.")
        element_type = self.array_element_type(object_type)
        if element_type == "unknown":
            self.error(expression, "Cannot index an empty array with unknown element type.")
        return element_type

    def check_array_literal(self, expression: ArrayLiteral) -> str:
        if not expression.elements:
            return UNKNOWN_ARRAY
        element_type = self.check_expression(expression.elements[0])
        if element_type == "void":
            self.error(expression.elements[0], "Array elements cannot be void.")
        for element in expression.elements[1:]:
            actual = self.check_expression(element)
            if self.is_number(element_type) and self.is_number(actual):
                element_type = self.numeric_result(element_type, actual)
                continue
            if not self.is_assignable(element_type, actual):
                self.error(element, f"Array element expects {element_type}, got {actual}.")
        return f"array<{element_type}>"

    def check_struct_literal(self, expression: StructLiteral) -> str:
        struct = self.structs.get(expression.type_name)
        if struct is None:
            self.error(
                expression,
                with_suggestion(
                    f"Unknown struct '{expression.type_name}'.",
                    expression.type_name,
                    self.known_type_names(),
                ),
            )

        expected_fields = {field.name: field for field in struct.fields}
        seen: set[str] = set()
        for field in expression.fields:
            expected = expected_fields.get(field.name)
            if expected is None:
                self.error(
                    field,
                    with_suggestion(
                        f"Struct '{expression.type_name}' has no field '{field.name}'.",
                        field.name,
                        expected_fields,
                    ),
                )
            if field.name in seen:
                self.error(field, f"Field '{field.name}' is already set in this literal.")
            seen.add(field.name)
            actual_type = self.check_expression(field.value)
            if not self.is_assignable(expected.type_name, actual_type):
                self.error(field.value, f"Field '{field.name}' expects {expected.type_name}, got {actual_type}.")
            self.coerce_expression_type(field.value, expected.type_name, actual_type)

        missing = [field.name for field in struct.fields if field.name not in seen]
        if missing:
            self.error(expression, f"Struct '{expression.type_name}' literal is missing field(s): {', '.join(missing)}.")
        return expression.type_name

    def check_method_call(self, expression: FunctionCall) -> str:
        callee = expression.callee
        if not isinstance(callee, FieldAccessExpr):
            self.error(expression, "Unsupported method call.")
        object_type = self.check_expression(callee.object_expr)
        if self.is_array_type(object_type) and callee.field_name == "push":
            self.ensure_mutable_target(callee.object_expr)
            if len(expression.arguments) != 1:
                self.error(expression, "array.push(value) expects 1 argument.")
            element_type = self.array_element_type(object_type)
            actual = self.check_expression(expression.arguments[0])
            if element_type == "unknown":
                self.error(expression, "Cannot push into an array with unknown element type. Add a type annotation.")
            if not self.is_assignable(element_type, actual):
                self.error(expression.arguments[0], f"array.push expects {element_type}, got {actual}.")
            self.coerce_expression_type(expression.arguments[0], element_type, actual)
            return "void"
        if self.is_array_type(object_type) and callee.field_name == "clear":
            self.ensure_mutable_target(callee.object_expr)
            if expression.arguments:
                self.error(expression, "array.clear() expects 0 arguments.")
            return "void"
        if self.is_array_type(object_type) and callee.field_name == "remove_at":
            self.ensure_mutable_target(callee.object_expr)
            if len(expression.arguments) != 1:
                self.error(expression, "array.remove_at(index) expects 1 argument.")
            index_type = self.check_expression(expression.arguments[0])
            if index_type != "int":
                self.error(expression.arguments[0], "array.remove_at(index) expects an int index.")
            return "void"
        if self.is_array_type(object_type) and callee.field_name == "is_empty":
            if expression.arguments:
                self.error(expression, "array.is_empty() expects 0 arguments.")
            return "bool"
        self.error(expression, f"Type {object_type} has no method '{callee.field_name}'.")

    def check_call(self, name: str, arguments: list[Expression], node: object) -> str:
        symbol = self.functions.get(name)
        if symbol is None:
            self.error(
                node,
                with_suggestion(
                    f"Undefined function '{name}'.",
                    name,
                    self.functions,
                ),
            )

        if symbol.game_only and not self.program_has_game:
            self.error(node, f"Function '{name}' can only be used in a game program.")

        if len(arguments) != len(symbol.param_types):
            self.error(
                node,
                f"Function '{name}' expects {len(symbol.param_types)} argument(s) but got {len(arguments)}.",
            )

        for index, (argument, expected_type) in enumerate(zip(arguments, symbol.param_types), start=1):
            actual_type = self.check_expression(argument)
            if name == "print" and index == 1 and not self.is_printable(actual_type):
                self.error(argument, "print(value) expects int, float, bool, string, or null.")
            if name == "text" and index == 1 and not self.is_printable(actual_type):
                self.error(argument, "text(value, ...) expects int, float, bool, string, or null.")
            if name == "len" and index == 1 and not (actual_type == "string" or self.is_array_type(actual_type)):
                self.error(argument, "len(value) expects string or array.")
            if not self.is_assignable(expected_type, actual_type):
                self.error(
                    argument,
                    f"Argument {index} to '{name}' expects {expected_type}, got {actual_type}.",
                )
            self.coerce_expression_type(argument, expected_type, actual_type)

        if name == "asset":
            self.check_asset_call(arguments, node)
        if name in ASSET_LOADER_EXTENSIONS:
            self.check_asset_loader_call(name, arguments)
        if name == "set_scene" and arguments and isinstance(arguments[0], StringLiteral):
            self.check_scene_name(arguments[0])
        if name in {"action_down", "action_pressed", "action_released"}:
            self.check_action_name(name, arguments, node)
        if name == "create_animation":
            self.check_create_animation(arguments)
        if name in {
            "save_int",
            "load_int",
            "save_float",
            "load_float",
            "save_text",
            "load_text",
        }:
            self.check_save_path_call(arguments)

        return symbol.return_type

    def check_asset_call(self, arguments: list[Expression], node: object) -> None:
        if len(arguments) != 1:
            self.error(
                node,
                f"Function 'asset' expects 1 argument(s) but got {len(arguments)}.",
            )
        argument = arguments[0]
        if isinstance(argument, StringLiteral):
            self.validate_asset_path(argument.value, argument)

    def validate_asset_path(self, raw_path: str, node: object) -> None:
        try:
            validate_asset_path(raw_path)
        except ValueError as error:
            self.error(node, str(error))

    def check_asset_loader_call(self, name: str, arguments: list[Expression]) -> None:
        if not arguments:
            return
        relative_path = self.literal_asset_path(arguments[0])
        if relative_path is None:
            return
        try:
            validate_asset_extension(relative_path, name)
        except ValueError as error:
            self.error(arguments[0], str(error))

    def literal_asset_path(self, expression: Expression) -> str | None:
        if not isinstance(expression, FunctionCall) or not isinstance(expression.callee, VariableExpr):
            return None
        if expression.callee.name != "asset" or len(expression.arguments) != 1:
            return None
        argument = expression.arguments[0]
        if not isinstance(argument, StringLiteral):
            return None
        try:
            return validate_asset_path(argument.value)
        except ValueError:
            return None

    def check_scene_name(self, scene: StringLiteral) -> None:
        if self.scene_names and scene.value not in self.scene_names:
            allowed = ", ".join(sorted(self.scene_names))
            self.error(
                scene,
                with_suggestion(
                    f"Unknown scene '{scene.value}'. Known scenes: {allowed}.",
                    scene.value,
                    self.scene_names,
                ),
            )

    def check_action_name(self, name: str, arguments: list[Expression], node: object) -> None:
        if len(arguments) != 1:
            self.error(node, f"Function '{name}' expects 1 argument.")
        argument = arguments[0]
        if not isinstance(argument, StringLiteral):
            self.error(argument, f"{name}(name) requires a string literal action name in E@SY 0.6.")
        if argument.value not in self.input_actions:
            self.error(
                argument,
                with_suggestion(
                    f"Unknown input action '{argument.value}'.",
                    argument.value,
                    self.input_actions,
                ),
            )

    def check_create_animation(self, arguments: list[Expression]) -> None:
        if len(arguments) < 5:
            return
        start_frame, frame_count, fps = arguments[1], arguments[2], arguments[3]
        if isinstance(start_frame, NumberLiteral) and start_frame.value < 0:
            self.error(start_frame, "create_animation start_frame must be >= 0.")
        if isinstance(frame_count, NumberLiteral) and frame_count.value <= 0:
            self.error(frame_count, "create_animation frame_count must be greater than 0.")
        if isinstance(fps, NumberLiteral) and fps.value <= 0:
            self.error(fps, "create_animation fps must be greater than 0.")

    def check_save_path_call(self, arguments: list[Expression]) -> None:
        if not arguments:
            return
        path = arguments[0]
        if isinstance(path, StringLiteral):
            self.validate_save_path(path.value, path)

    def validate_save_path(self, raw_path: str, node: object) -> None:
        normalized = raw_path.replace("\\", "/")
        parts = [part for part in normalized.split("/") if part not in {"", "."}]
        if (
            not normalized
            or normalized.startswith("/")
            or normalized.startswith("\\")
            or any(part == ".." for part in parts)
            or (parts and ":" in parts[0])
        ):
            self.error(node, "Save paths must be relative and must not contain '../' or absolute paths.")

    def collect_scene_names(self) -> set[str]:
        update_scenes = set()
        draw_scenes = set()
        for name, symbol in self.functions.items():
            if symbol.builtin:
                continue
            if name.endswith("_update") and symbol.param_types == ["float"] and symbol.return_type == "void":
                update_scenes.add(name.removesuffix("_update"))
            if name.endswith("_draw") and symbol.param_types == [] and symbol.return_type == "void":
                draw_scenes.add(name.removesuffix("_draw"))
        return update_scenes | draw_scenes

    def block_guarantees_return(self, block: BlockStatement) -> bool:
        for statement in block.statements:
            if self.statement_guarantees_return(statement):
                return True
        return False

    def statement_guarantees_return(self, statement: object) -> bool:
        if isinstance(statement, ReturnStatement):
            return True
        if isinstance(statement, BlockStatement):
            return self.block_guarantees_return(statement)
        if isinstance(statement, IfStatement) and statement.else_branch is not None:
            return self.statement_guarantees_return(
                statement.then_branch
            ) and self.statement_guarantees_return(statement.else_branch)
        return False

    def require_known_type(self, type_name: str | None, node: object) -> None:
        if type_name is None:
            self.error(node, "Expected type.")
        if self.is_array_type(type_name):
            self.require_known_type(self.array_element_type(type_name), node)
            return
        if type_name in VALUE_TYPES or type_name in self.structs or type_name in {"null", "range"}:
            return
        self.error(
            node,
            with_suggestion(
                f"Unknown type '{type_name}'.",
                type_name,
                self.known_type_names(),
            ),
        )

    def visible_variable_names(self) -> list[str]:
        names: list[str] = []
        scope = self.scope
        while scope is not None:
            names.extend(scope.variables)
            scope = scope.parent
        return names

    def known_type_names(self) -> list[str]:
        return sorted(VALUE_TYPES | {"null", "range", "array"} | set(self.structs))

    def annotate(self, expression: Expression, type_name: str) -> str:
        setattr(expression, "inferred_type", type_name)
        return type_name

    def coerce_expression_type(self, expression: Expression, expected: str, actual: str) -> None:
        if actual == UNKNOWN_ARRAY:
            setattr(expression, "inferred_type", expected)
            return
        if isinstance(expression, ArrayLiteral) and self.is_array_type(expected) and self.is_array_type(actual):
            if self.is_assignable(expected, actual):
                setattr(expression, "inferred_type", expected)

    def ensure_mutable_target(self, expression: Expression) -> None:
        base = self.assignment_base(expression)
        if base is None:
            return
        symbol = self.scope.resolve(base.name)
        if symbol is not None and symbol.is_const:
            self.error(expression, f"Cannot modify const variable '{base.name}'.")

    def assignment_base(self, expression: Expression) -> VariableExpr | None:
        if isinstance(expression, VariableExpr):
            return expression
        if isinstance(expression, FieldAccessExpr | IndexExpr):
            return self.assignment_base(expression.object_expr)
        return None

    def is_assignable(self, expected: str, actual: str) -> bool:
        if expected == ANY_TYPE:
            return actual != "void"
        if expected == NUMBER_TYPE:
            return self.is_number(actual)
        if expected == actual:
            return True
        if expected == "float" and actual == "int":
            return True
        if actual == "null" and expected == "string":
            return True
        if self.is_array_type(expected) and self.is_array_type(actual):
            actual_element = self.array_element_type(actual)
            if actual_element == "unknown":
                return True
            return self.is_assignable(self.array_element_type(expected), actual_element)
        return False

    def types_overlap(self, left: str, right: str) -> bool:
        return self.is_assignable(left, right) or self.is_assignable(right, left)

    def is_array_type(self, type_name: str | None) -> bool:
        return isinstance(type_name, str) and type_name.startswith("array<") and type_name.endswith(">")

    def array_element_type(self, type_name: str) -> str:
        if not self.is_array_type(type_name):
            self.error(self, f"Expected array type, got {type_name}.")
        return type_name[len("array<") : -1]

    def is_number(self, type_name: str) -> bool:
        return type_name in {"int", "float"}

    def numeric_result(self, left: str, right: str) -> str:
        return "float" if "float" in {left, right} else "int"

    def is_printable(self, type_name: str) -> bool:
        return type_name in {"int", "float", "bool", "string", "null"}

    def operator_text(self, operator: TokenType) -> str:
        return {
            TokenType.PLUS: "+",
            TokenType.MINUS: "-",
            TokenType.STAR: "*",
            TokenType.SLASH: "/",
            TokenType.PERCENT: "%",
        }.get(operator, operator.name)

    def find_function_node(self, name: str) -> object:
        return getattr(self, "_function_nodes", {}).get(name) or self

    def signature_text(self, name: str, params: list[str], return_type: str) -> str:
        params_text = ", ".join(f"arg{index}: {type_name}" for index, type_name in enumerate(params, start=1))
        return f"fn {name}({params_text}) -> {return_type}"

    def error(self, node: object, message: str) -> None:
        line = getattr(node, "line", None)
        filename = getattr(node, "filename", self.filename)
        raise EasyTypeError(
            message,
            filename,
            line,
            getattr(node, "column", None),
            self.source_line(line, node),
        )

    def source_line(self, line: int | None, node: object | None = None) -> str | None:
        lines = getattr(node, "source_lines", self.lines) if node is not None else self.lines
        if line is not None and 1 <= line <= len(lines):
            return lines[line - 1]
        return None


def check_ast(
    program: Program,
    filename: str = "<stdin>",
    source: str = "",
    *,
    input_actions: dict[str, list[str]] | None = None,
) -> Program:
    return TypeChecker(filename, source, input_actions=input_actions).check(program)
