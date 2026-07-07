from __future__ import annotations

from .errors import LexerError
from .token import KEYWORDS, Token, TokenType


class Lexer:
    """Turns source text into a stream of tokens."""

    def __init__(self, source: str, filename: str = "<stdin>") -> None:
        if source.startswith("\ufeff"):
            source = source[1:]
        self.source = source
        self.filename = filename
        self.tokens: list[Token] = []
        self.start = 0
        self.current = 0
        self.line = 1
        self.column = 1
        self.start_line = 1
        self.start_column = 1
        self.lines = source.splitlines()

    def tokenize(self) -> list[Token]:
        while not self._is_at_end():
            self.start = self.current
            self.start_line = self.line
            self.start_column = self.column
            self._scan_token()

        self.tokens.append(Token(TokenType.EOF, "", None, self.line, self.column))
        return self.tokens

    def _scan_token(self) -> None:
        char = self._advance()

        match char:
            case "(":
                self._add_token(TokenType.LEFT_PAREN)
            case ")":
                self._add_token(TokenType.RIGHT_PAREN)
            case "{":
                self._add_token(TokenType.LEFT_BRACE)
            case "}":
                self._add_token(TokenType.RIGHT_BRACE)
            case "[":
                self._add_token(TokenType.LEFT_BRACKET)
            case "]":
                self._add_token(TokenType.RIGHT_BRACKET)
            case ",":
                self._add_token(TokenType.COMMA)
            case ";":
                self._add_token(TokenType.SEMICOLON)
            case ":":
                self._add_token(TokenType.COLON)
            case ".":
                self._add_token(TokenType.DOT)
            case "+":
                self._add_token(TokenType.PLUS)
            case "-":
                self._add_token(TokenType.ARROW if self._match(">") else TokenType.MINUS)
            case "*":
                self._add_token(TokenType.STAR)
            case "%":
                self._add_token(TokenType.PERCENT)
            case "=":
                self._add_token(
                    TokenType.EQUAL_EQUAL if self._match("=") else TokenType.EQUAL
                )
            case "!":
                if self._match("="):
                    self._add_token(TokenType.BANG_EQUAL)
                else:
                    self._error("Unexpected character '!'. Did you mean '!='?")
            case "<":
                self._add_token(
                    TokenType.LESS_EQUAL if self._match("=") else TokenType.LESS
                )
            case ">":
                self._add_token(
                    TokenType.GREATER_EQUAL
                    if self._match("=")
                    else TokenType.GREATER
                )
            case "/":
                if self._match("/"):
                    self._skip_comment()
                else:
                    self._add_token(TokenType.SLASH)
            case " " | "\t" | "\r":
                return
            case "\n":
                self._add_token(TokenType.NEWLINE)
            case '"':
                self._string()
            case _:
                if char.isdigit():
                    self._number()
                elif self._is_identifier_start(char):
                    self._identifier()
                else:
                    self._error(f"Unexpected character {char!r}.")

    def _string(self) -> None:
        value: list[str] = []

        while not self._is_at_end():
            if self._peek() == '"':
                self._advance()
                self._add_token(TokenType.STRING, "".join(value))
                return

            if self._peek() == "\n":
                self._error("Unterminated string.")

            if self._peek() == "\\":
                self._advance()
                if self._is_at_end():
                    self._error("Unterminated string.")
                escape = self._advance()
                escapes = {
                    '"': '"',
                    "\\": "\\",
                    "n": "\n",
                    "t": "\t",
                    "r": "\r",
                }
                if escape not in escapes:
                    self._error(f"Unknown escape sequence '\\{escape}'.")
                value.append(escapes[escape])
            else:
                value.append(self._advance())

        self._error("Unterminated string.")

    def _number(self) -> None:
        while self._peek().isdigit():
            self._advance()

        is_float = False
        if self._peek() == "." and self._peek_next().isdigit():
            is_float = True
            self._advance()
            while self._peek().isdigit():
                self._advance()

        text = self.source[self.start : self.current]
        literal = float(text) if is_float else int(text)
        self._add_token(TokenType.NUMBER, literal)

    def _identifier(self) -> None:
        while self._is_identifier_part(self._peek()):
            self._advance()

        text = self.source[self.start : self.current]
        token_type = KEYWORDS.get(text, TokenType.IDENTIFIER)
        self._add_token(token_type)

    def _skip_comment(self) -> None:
        while self._peek() != "\n" and not self._is_at_end():
            self._advance()

    def _add_token(self, token_type: TokenType, literal: object | None = None) -> None:
        text = self.source[self.start : self.current]
        self.tokens.append(
            Token(token_type, text, literal, self.start_line, self.start_column)
        )

    def _match(self, expected: str) -> bool:
        if self._is_at_end() or self.source[self.current] != expected:
            return False
        self._advance()
        return True

    def _advance(self) -> str:
        char = self.source[self.current]
        self.current += 1
        if char == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return char

    def _peek(self) -> str:
        if self._is_at_end():
            return "\0"
        return self.source[self.current]

    def _peek_next(self) -> str:
        if self.current + 1 >= len(self.source):
            return "\0"
        return self.source[self.current + 1]

    def _is_at_end(self) -> bool:
        return self.current >= len(self.source)

    def _is_identifier_start(self, char: str) -> bool:
        return char.isalpha() or char == "_"

    def _is_identifier_part(self, char: str) -> bool:
        return char.isalnum() or char == "_"

    def _source_line(self, line: int) -> str | None:
        if 1 <= line <= len(self.lines):
            return self.lines[line - 1]
        return None

    def _error(self, message: str) -> None:
        raise LexerError(
            message,
            self.filename,
            self.start_line,
            self.start_column,
            self._source_line(self.start_line),
        )
