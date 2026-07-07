from __future__ import annotations


class EasyLangError(Exception):
    error_name = "E@SY error"

    def __init__(
        self,
        message: str,
        filename: str = "<stdin>",
        line: int | None = None,
        column: int | None = None,
        source_line: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.filename = filename
        self.line = line
        self.column = column
        self.source_line = source_line

    def __str__(self) -> str:
        if self.line is None or self.column is None:
            return f"{self.error_name}: {self.message}"

        header = (
            f"{self.error_name} in {self.filename} "
            f"at line {self.line}, column {self.column}:"
        )
        if self.source_line is None:
            return f"{header}\n{self.message}"

        caret_padding = " " * max(self.column - 1, 0)
        return f"{header}\n{self.message}\n{self.source_line}\n{caret_padding}^"


class LexerError(EasyLangError):
    error_name = "E@SY lexer error"


class ParserError(EasyLangError):
    error_name = "E@SY syntax error"


class RuntimeError(EasyLangError):
    error_name = "E@SY runtime error"


class NameError(RuntimeError):
    error_name = "E@SY name error"


class TypeError(RuntimeError):
    error_name = "E@SY type error"

