from __future__ import annotations

from .ast_nodes import (
    AssignStatement,
    ArrayLiteral,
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
    FunctionParam,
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
    StructField,
    StructLiteral,
    StructLiteralField,
    UnaryExpr,
    VariableExpr,
    WhileStatement,
)
from .errors import ParserError
from .token import Token, TokenType


class Parser:
    """A small recursive-descent parser for E@SY."""

    def __init__(
        self,
        tokens: list[Token],
        filename: str = "<stdin>",
        source: str = "",
    ) -> None:
        if source.startswith("\ufeff"):
            source = source[1:]
        self.tokens = tokens
        self.filename = filename
        self.source = source
        self.lines = source.splitlines()
        self.current = 0
        self.allow_struct_literals = True

    def parse(self) -> Program:
        statements = []
        self._skip_newlines()

        while not self._is_at_end():
            statements.append(self._declaration())
            self._skip_newlines()

        program = Program(statements)
        self._annotate_source(program)
        return program

    def _declaration(self):
        if self._match(TokenType.IMPORT):
            return self._import_statement(self._previous())
        if self._match(TokenType.GAME):
            return self._game_declaration(self._previous())
        if self._match(TokenType.STRUCT):
            return self._struct_declaration(self._previous())
        if self._match(TokenType.FN):
            return self._function_declaration(self._previous())
        return self._statement()

    def _import_statement(self, import_token: Token) -> ImportStatement:
        path = self._consume(TokenType.STRING, "Expected import path string after 'import'.")
        self._consume_statement_end()
        return ImportStatement(path.literal, line=import_token.line, column=import_token.column)

    def _game_declaration(self, game_token: Token) -> GameDeclaration:
        name = self._consume(TokenType.STRING, "Expected game name string after 'game'.")
        self._skip_newlines()
        self._consume(TokenType.LEFT_BRACE, "Expected '{' after game name.")

        settings: list[GameSetting] = []
        self._skip_newlines()
        while not self._check(TokenType.RIGHT_BRACE) and not self._is_at_end():
            setting_name = self._consume(TokenType.IDENTIFIER, "Expected game setting name.")
            self._consume(TokenType.EQUAL, "Expected '=' after game setting name.")
            value = self._expression()
            settings.append(
                GameSetting(
                    setting_name.lexeme,
                    value,
                    line=setting_name.line,
                    column=setting_name.column,
                )
            )
            self._consume_statement_end()
            self._skip_newlines()

        self._consume(TokenType.RIGHT_BRACE, "Expected '}' after game block.")
        return GameDeclaration(
            name.literal,
            settings,
            line=game_token.line,
            column=game_token.column,
        )

    def _struct_declaration(self, struct_token: Token) -> StructDeclaration:
        name = self._consume(TokenType.IDENTIFIER, "Expected struct name.")
        self._skip_newlines()
        self._consume(TokenType.LEFT_BRACE, "Expected '{' after struct name.")
        fields: list[StructField] = []
        self._skip_newlines()
        while not self._check(TokenType.RIGHT_BRACE) and not self._is_at_end():
            field_name = self._consume(TokenType.IDENTIFIER, "Expected struct field name.")
            self._consume(TokenType.COLON, "Expected ':' after struct field name.")
            type_name = self._type_name("Expected struct field type.")
            fields.append(
                StructField(field_name.lexeme, type_name, line=field_name.line, column=field_name.column)
            )
            self._consume_statement_end()
            self._skip_newlines()
        self._consume(TokenType.RIGHT_BRACE, "Expected '}' after struct declaration.")
        return StructDeclaration(name.lexeme, fields, line=struct_token.line, column=struct_token.column)

    def _function_declaration(self, fn_token: Token) -> FunctionDeclaration:
        name = self._consume(TokenType.IDENTIFIER, "Expected function name.")
        self._consume(TokenType.LEFT_PAREN, "Expected '(' after function name.")
        self._skip_newlines()

        params: list[FunctionParam] = []
        if not self._check(TokenType.RIGHT_PAREN):
            while True:
                param = self._consume(TokenType.IDENTIFIER, "Expected parameter name.")
                type_name = None
                if self._match(TokenType.COLON):
                    type_name = self._type_name("Expected parameter type after ':'.")
                params.append(
                    FunctionParam(
                        param.lexeme,
                        type_name,
                        line=param.line,
                        column=param.column,
                    )
                )
                self._skip_newlines()
                if not self._match(TokenType.COMMA):
                    break
                self._skip_newlines()

        self._consume(TokenType.RIGHT_PAREN, "Expected ')' after parameters.")
        return_type = "void"
        if self._match(TokenType.ARROW):
            return_type = self._type_name("Expected return type after '->'.")
        body = self._consume_block("Expected '{' before function body.")
        return FunctionDeclaration(
            name.lexeme,
            params,
            body,
            return_type,
            line=fn_token.line,
            column=fn_token.column,
        )

    def _statement(self):
        if self._match(TokenType.LET):
            return self._let_statement(self._previous(), is_const=False)
        if self._match(TokenType.CONST):
            return self._let_statement(self._previous(), is_const=True)
        if self._match(TokenType.RETURN):
            return self._return_statement(self._previous())
        if self._match(TokenType.BREAK):
            return self._break_statement(self._previous())
        if self._match(TokenType.CONTINUE):
            return self._continue_statement(self._previous())
        if self._match(TokenType.IF):
            return self._if_statement(self._previous())
        if self._match(TokenType.WHILE):
            return self._while_statement(self._previous())
        if self._match(TokenType.FOR):
            return self._for_statement(self._previous())
        if self._match(TokenType.LEFT_BRACE):
            return self._block_statement(self._previous())
        return self._expression_or_assignment_statement()

    def _let_statement(self, let_token: Token, *, is_const: bool) -> LetStatement:
        keyword = "const" if is_const else "let"
        name = self._consume(TokenType.IDENTIFIER, f"Expected variable name after '{keyword}'.")
        type_name = None
        if self._match(TokenType.COLON):
            type_name = self._type_name("Expected type after ':'.")
        self._consume(TokenType.EQUAL, "Expected '=' after variable name.")
        initializer = self._expression()
        self._consume_statement_end()
        return LetStatement(
            name.lexeme,
            initializer,
            type_name,
            is_const,
            line=let_token.line,
            column=let_token.column,
        )

    def _assign_statement(self, target: VariableExpr) -> AssignStatement:
        self._consume(TokenType.EQUAL, "Expected '=' in assignment.")
        value = self._expression()
        self._consume_statement_end()
        return AssignStatement(target.name, value, line=target.line, column=target.column)

    def _print_statement(self) -> PrintStatement:
        name = self._advance()
        self._consume(TokenType.LEFT_PAREN, "Expected '(' after 'print'.")
        self._skip_newlines()
        if self._check(TokenType.RIGHT_PAREN):
            self._error(self._peek(), "Expected expression inside print(...).")
        expression = self._expression()
        self._skip_newlines()
        self._consume(TokenType.RIGHT_PAREN, "Expected ')' after print argument.")
        self._consume_statement_end()
        return PrintStatement(expression, line=name.line, column=name.column)

    def _return_statement(self, return_token: Token) -> ReturnStatement:
        if self._is_statement_end():
            value = None
        else:
            value = self._expression()
        self._consume_statement_end()
        return ReturnStatement(value, line=return_token.line, column=return_token.column)

    def _break_statement(self, break_token: Token) -> BreakStatement:
        self._consume_statement_end()
        return BreakStatement(line=break_token.line, column=break_token.column)

    def _continue_statement(self, continue_token: Token) -> ContinueStatement:
        self._consume_statement_end()
        return ContinueStatement(line=continue_token.line, column=continue_token.column)

    def _if_statement(self, if_token: Token) -> IfStatement:
        condition = self._expression_without_block_struct_literals()
        then_branch = self._consume_block("Expected '{' after if condition.")

        self._skip_newlines()
        else_branch = None
        if self._match(TokenType.ELSE):
            if self._match(TokenType.IF):
                else_branch = self._if_statement(self._previous())
            else:
                else_branch = self._consume_block("Expected '{' after 'else'.")

        return IfStatement(
            condition,
            then_branch,
            else_branch,
            line=if_token.line,
            column=if_token.column,
        )

    def _while_statement(self, while_token: Token) -> WhileStatement:
        condition = self._expression_without_block_struct_literals()
        body = self._consume_block("Expected '{' after while condition.")
        return WhileStatement(
            condition,
            body,
            line=while_token.line,
            column=while_token.column,
        )

    def _for_statement(self, for_token: Token) -> ForStatement:
        variable = self._consume(TokenType.IDENTIFIER, "Expected loop variable after 'for'.")
        self._consume(TokenType.IN, "Expected 'in' after loop variable.")
        iterable = self._expression_without_block_struct_literals()
        body = self._consume_block("Expected '{' after for loop iterable.")
        return ForStatement(variable.lexeme, iterable, body, line=for_token.line, column=for_token.column)

    def _block_statement(self, left_brace: Token) -> BlockStatement:
        statements = []
        self._skip_newlines()

        while not self._check(TokenType.RIGHT_BRACE) and not self._is_at_end():
            statements.append(self._declaration())
            self._skip_newlines()

        self._consume(TokenType.RIGHT_BRACE, "Expected '}' after block.")
        return BlockStatement(statements, line=left_brace.line, column=left_brace.column)

    def _expression_or_assignment_statement(self) -> ExpressionStatement | AssignStatement | FieldAssignStatement | IndexAssignStatement:
        expression = self._expression()
        if self._match(TokenType.EQUAL):
            value = self._expression()
            self._consume_statement_end()
            if isinstance(expression, VariableExpr):
                return AssignStatement(expression.name, value, line=expression.line, column=expression.column)
            if isinstance(expression, FieldAccessExpr):
                return FieldAssignStatement(expression, value, line=expression.line, column=expression.column)
            if isinstance(expression, IndexExpr):
                return IndexAssignStatement(expression, value, line=expression.line, column=expression.column)
            self._error(self._previous(), "Invalid assignment target.")
        self._consume_statement_end()
        return ExpressionStatement(
            expression,
            line=expression.line,
            column=expression.column,
        )

    def _expression(self) -> Expression:
        return self._or()

    def _expression_without_block_struct_literals(self) -> Expression:
        previous = self.allow_struct_literals
        self.allow_struct_literals = False
        try:
            return self._expression()
        finally:
            self.allow_struct_literals = previous

    def _or(self) -> Expression:
        expression = self._and()
        while self._match(TokenType.OR):
            operator = self._previous()
            self._skip_newlines()
            right = self._and()
            expression = BinaryExpr(
                expression,
                operator.type,
                right,
                line=operator.line,
                column=operator.column,
            )
        return expression

    def _and(self) -> Expression:
        expression = self._equality()
        while self._match(TokenType.AND):
            operator = self._previous()
            self._skip_newlines()
            right = self._equality()
            expression = BinaryExpr(
                expression,
                operator.type,
                right,
                line=operator.line,
                column=operator.column,
            )
        return expression

    def _equality(self) -> Expression:
        expression = self._comparison()
        while self._match(TokenType.EQUAL_EQUAL, TokenType.BANG_EQUAL):
            operator = self._previous()
            self._skip_newlines()
            right = self._comparison()
            expression = BinaryExpr(
                expression,
                operator.type,
                right,
                line=operator.line,
                column=operator.column,
            )
        return expression

    def _comparison(self) -> Expression:
        expression = self._term()
        while self._match(
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
            TokenType.LESS,
            TokenType.LESS_EQUAL,
        ):
            operator = self._previous()
            self._skip_newlines()
            right = self._term()
            expression = BinaryExpr(
                expression,
                operator.type,
                right,
                line=operator.line,
                column=operator.column,
            )
        return expression

    def _term(self) -> Expression:
        expression = self._factor()
        while self._match(TokenType.PLUS, TokenType.MINUS):
            operator = self._previous()
            self._skip_newlines()
            right = self._factor()
            expression = BinaryExpr(
                expression,
                operator.type,
                right,
                line=operator.line,
                column=operator.column,
            )
        return expression

    def _factor(self) -> Expression:
        expression = self._unary()
        while self._match(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            operator = self._previous()
            self._skip_newlines()
            right = self._unary()
            expression = BinaryExpr(
                expression,
                operator.type,
                right,
                line=operator.line,
                column=operator.column,
            )
        return expression

    def _unary(self) -> Expression:
        if self._match(TokenType.NOT, TokenType.MINUS):
            operator = self._previous()
            self._skip_newlines()
            operand = self._unary()
            return UnaryExpr(
                operator.type,
                operand,
                line=operator.line,
                column=operator.column,
            )
        return self._call()

    def _call(self) -> Expression:
        expression = self._primary()

        while True:
            if self._match(TokenType.LEFT_PAREN):
                expression = self._finish_call(expression, self._previous())
            elif self._match(TokenType.DOT):
                field = self._consume(TokenType.IDENTIFIER, "Expected field or method name after '.'.")
                expression = FieldAccessExpr(expression, field.lexeme, line=field.line, column=field.column)
            elif self._match(TokenType.LEFT_BRACKET):
                bracket = self._previous()
                index = self._expression()
                self._consume(TokenType.RIGHT_BRACKET, "Expected ']' after index.")
                expression = IndexExpr(expression, index, line=bracket.line, column=bracket.column)
            else:
                break

        return expression

    def _finish_call(self, callee: Expression, paren: Token) -> FunctionCall:
        arguments: list[Expression] = []
        self._skip_newlines()
        if not self._check(TokenType.RIGHT_PAREN):
            while True:
                arguments.append(self._expression_with_struct_literals())
                self._skip_newlines()
                if not self._match(TokenType.COMMA):
                    break
                self._skip_newlines()

        self._consume(TokenType.RIGHT_PAREN, "Expected ')' after arguments.")
        return FunctionCall(callee, arguments, line=paren.line, column=paren.column)

    def _primary(self) -> Expression:
        if self._match(TokenType.NUMBER):
            token = self._previous()
            return NumberLiteral(token.literal, line=token.line, column=token.column)
        if self._match(TokenType.STRING):
            token = self._previous()
            return StringLiteral(token.literal, line=token.line, column=token.column)
        if self._match(TokenType.TRUE):
            token = self._previous()
            return BooleanLiteral(True, line=token.line, column=token.column)
        if self._match(TokenType.FALSE):
            token = self._previous()
            return BooleanLiteral(False, line=token.line, column=token.column)
        if self._match(TokenType.NULL):
            token = self._previous()
            return NullLiteral(line=token.line, column=token.column)
        if self._match(TokenType.IDENTIFIER):
            token = self._previous()
            if self.allow_struct_literals and self._check(TokenType.LEFT_BRACE) and self._starts_struct_literal():
                self._advance()
                return self._finish_struct_literal(token)
            return VariableExpr(token.lexeme, line=token.line, column=token.column)
        if self._match(TokenType.LEFT_BRACKET):
            return self._array_literal(self._previous())
        if self._match(TokenType.LEFT_PAREN):
            left_paren = self._previous()
            self._skip_newlines()
            expression = self._expression_with_struct_literals()
            self._skip_newlines()
            self._consume(TokenType.RIGHT_PAREN, "Expected ')' after expression.")
            return GroupingExpr(expression, line=left_paren.line, column=left_paren.column)

        self._error(self._peek(), "Expected expression.")

    def _finish_struct_literal(self, name: Token) -> StructLiteral:
        fields: list[StructLiteralField] = []
        self._skip_newlines()
        if not self._check(TokenType.RIGHT_BRACE):
            while True:
                field_name = self._consume(TokenType.IDENTIFIER, "Expected struct literal field name.")
                self._consume(TokenType.EQUAL, "Expected '=' after struct literal field name.")
                value = self._expression()
                fields.append(
                    StructLiteralField(field_name.lexeme, value, line=field_name.line, column=field_name.column)
                )
                if self._match(TokenType.COMMA):
                    self._skip_newlines()
                    continue
                if self._check(TokenType.RIGHT_BRACE):
                    break
                self._consume_statement_end()
                self._skip_newlines()
                if self._check(TokenType.RIGHT_BRACE):
                    break
        self._consume(TokenType.RIGHT_BRACE, "Expected '}' after struct literal.")
        return StructLiteral(name.lexeme, fields, line=name.line, column=name.column)

    def _array_literal(self, left_bracket: Token) -> ArrayLiteral:
        elements: list[Expression] = []
        self._skip_newlines()
        if not self._check(TokenType.RIGHT_BRACKET):
            while True:
                elements.append(self._expression_with_struct_literals())
                self._skip_newlines()
                if not self._match(TokenType.COMMA):
                    break
                self._skip_newlines()
        self._consume(TokenType.RIGHT_BRACKET, "Expected ']' after array literal.")
        return ArrayLiteral(elements, line=left_bracket.line, column=left_bracket.column)

    def _expression_with_struct_literals(self) -> Expression:
        previous = self.allow_struct_literals
        self.allow_struct_literals = True
        try:
            return self._expression()
        finally:
            self.allow_struct_literals = previous

    def _consume_block(self, message: str) -> BlockStatement:
        self._skip_newlines()
        left_brace = self._consume(TokenType.LEFT_BRACE, message)
        return self._block_statement(left_brace)

    def _type_name(self, message: str) -> str:
        if self._match(
            TokenType.INT_TYPE,
            TokenType.FLOAT_TYPE,
            TokenType.BOOL_TYPE,
            TokenType.STRING_TYPE,
            TokenType.VOID_TYPE,
            TokenType.VEC2_TYPE,
            TokenType.COLOR_TYPE,
            TokenType.TEXTURE_TYPE,
            TokenType.SPRITESHEET_TYPE,
            TokenType.FONT_TYPE,
            TokenType.SOUND_TYPE,
            TokenType.MUSIC_TYPE,
            TokenType.IDENTIFIER,
        ):
            token = self._previous()
            type_name = token.lexeme
            if type_name == "array" and self._match(TokenType.LESS):
                element_type = self._type_name("Expected array element type after '<'.")
                self._consume(TokenType.GREATER, "Expected '>' after array element type.")
                return f"array<{element_type}>"
            return type_name
        self._error(self._peek(), message)

    def _consume_statement_end(self) -> None:
        if self._match(TokenType.SEMICOLON):
            self._skip_newlines()
            return
        if self._match(TokenType.NEWLINE):
            self._skip_newlines()
            return
        if self._check(TokenType.RIGHT_BRACE) or self._check(TokenType.EOF):
            return
        self._error(self._peek(), "Expected end of statement.")

    def _is_statement_end(self) -> bool:
        return self._check(TokenType.NEWLINE) or self._check(TokenType.SEMICOLON) or self._check(
            TokenType.RIGHT_BRACE
        ) or self._check(TokenType.EOF)

    def _is_print_statement(self) -> bool:
        return (
            self._check(TokenType.IDENTIFIER)
            and self._peek().lexeme == "print"
            and self._check_next(TokenType.LEFT_PAREN)
        )

    def _skip_newlines(self) -> None:
        while self._match(TokenType.NEWLINE):
            pass

    def _match(self, *types: TokenType) -> bool:
        for token_type in types:
            if self._check(token_type):
                self._advance()
                return True
        return False

    def _consume(self, token_type: TokenType, message: str) -> Token:
        if self._check(token_type):
            return self._advance()
        self._error(self._peek(), message)

    def _check(self, token_type: TokenType) -> bool:
        if self._is_at_end():
            return token_type == TokenType.EOF
        return self._peek().type == token_type

    def _check_next(self, token_type: TokenType) -> bool:
        if self.current + 1 >= len(self.tokens):
            return token_type == TokenType.EOF
        return self.tokens[self.current + 1].type == token_type

    def _starts_struct_literal(self) -> bool:
        if not self._check(TokenType.LEFT_BRACE):
            return False
        index = self.current + 1
        while index < len(self.tokens) and self.tokens[index].type == TokenType.NEWLINE:
            index += 1
        if index >= len(self.tokens):
            return False
        if self.tokens[index].type == TokenType.RIGHT_BRACE:
            return False
        if self.tokens[index].type != TokenType.IDENTIFIER:
            return False
        index += 1
        while index < len(self.tokens) and self.tokens[index].type == TokenType.NEWLINE:
            index += 1
        return index < len(self.tokens) and self.tokens[index].type == TokenType.EQUAL

    def _advance(self) -> Token:
        if not self._is_at_end():
            self.current += 1
        return self._previous()

    def _is_at_end(self) -> bool:
        return self._peek().type == TokenType.EOF

    def _peek(self) -> Token:
        return self.tokens[self.current]

    def _previous(self) -> Token:
        return self.tokens[self.current - 1]

    def _error(self, token: Token, message: str) -> None:
        raise ParserError(
            message,
            self.filename,
            token.line,
            token.column,
            self._source_line(token.line),
        )

    def _source_line(self, line: int) -> str | None:
        if 1 <= line <= len(self.lines):
            return self.lines[line - 1]
        return None

    def _annotate_source(self, value: object) -> None:
        if isinstance(value, list):
            for item in value:
                self._annotate_source(item)
            return
        if hasattr(value, "__dataclass_fields__"):
            setattr(value, "filename", self.filename)
            setattr(value, "source_lines", self.lines)
            for name in value.__dataclass_fields__:
                self._annotate_source(getattr(value, name))
