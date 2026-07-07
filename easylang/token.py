from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any


class TokenType(Enum):
    LEFT_PAREN = auto()
    RIGHT_PAREN = auto()
    LEFT_BRACE = auto()
    RIGHT_BRACE = auto()
    LEFT_BRACKET = auto()
    RIGHT_BRACKET = auto()
    COMMA = auto()
    SEMICOLON = auto()
    COLON = auto()
    DOT = auto()
    ARROW = auto()

    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    PERCENT = auto()

    EQUAL = auto()
    EQUAL_EQUAL = auto()
    BANG_EQUAL = auto()
    LESS = auto()
    LESS_EQUAL = auto()
    GREATER = auto()
    GREATER_EQUAL = auto()

    IDENTIFIER = auto()
    NUMBER = auto()
    STRING = auto()

    LET = auto()
    CONST = auto()
    FN = auto()
    RETURN = auto()
    IMPORT = auto()
    GAME = auto()
    STRUCT = auto()
    FOR = auto()
    IN = auto()
    BREAK = auto()
    CONTINUE = auto()
    IF = auto()
    ELSE = auto()
    WHILE = auto()
    TRUE = auto()
    FALSE = auto()
    NULL = auto()
    AND = auto()
    OR = auto()
    NOT = auto()

    INT_TYPE = auto()
    FLOAT_TYPE = auto()
    BOOL_TYPE = auto()
    STRING_TYPE = auto()
    VOID_TYPE = auto()
    VEC2_TYPE = auto()
    COLOR_TYPE = auto()
    TEXTURE_TYPE = auto()
    SPRITESHEET_TYPE = auto()
    FONT_TYPE = auto()
    SOUND_TYPE = auto()
    MUSIC_TYPE = auto()

    NEWLINE = auto()
    EOF = auto()


KEYWORDS = {
    "let": TokenType.LET,
    "const": TokenType.CONST,
    "fn": TokenType.FN,
    "return": TokenType.RETURN,
    "import": TokenType.IMPORT,
    "game": TokenType.GAME,
    "struct": TokenType.STRUCT,
    "for": TokenType.FOR,
    "in": TokenType.IN,
    "break": TokenType.BREAK,
    "continue": TokenType.CONTINUE,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "while": TokenType.WHILE,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
    "null": TokenType.NULL,
    "and": TokenType.AND,
    "or": TokenType.OR,
    "not": TokenType.NOT,
    "int": TokenType.INT_TYPE,
    "float": TokenType.FLOAT_TYPE,
    "bool": TokenType.BOOL_TYPE,
    "string": TokenType.STRING_TYPE,
    "void": TokenType.VOID_TYPE,
    "vec2": TokenType.VEC2_TYPE,
    "color": TokenType.COLOR_TYPE,
    "texture": TokenType.TEXTURE_TYPE,
    "spritesheet": TokenType.SPRITESHEET_TYPE,
    "font": TokenType.FONT_TYPE,
    "sound": TokenType.SOUND_TYPE,
    "music": TokenType.MUSIC_TYPE,
}


@dataclass(frozen=True)
class Token:
    type: TokenType
    lexeme: str
    literal: Any
    line: int
    column: int

    def __repr__(self) -> str:
        return (
            f"Token({self.type.name}, {self.lexeme!r}, "
            f"{self.literal!r}, {self.line}:{self.column})"
        )
