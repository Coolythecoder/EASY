import unittest

from easylang.lexer import Lexer
from easylang.token import TokenType


class LexerTests(unittest.TestCase):
    def token_types(self, source):
        return [token.type for token in Lexer(source).tokenize()]

    def test_recognises_game_keywords_and_types(self):
        types = self.token_types(
            'game "Demo" { width = 800 }\n'
            "let health: int = 100\n"
            "fn update(dt: float) -> void {}\n"
            "let alive: bool = true\n"
            'let name: string = "Player"\n'
            "texture spritesheet font sound music color vec2\n"
        )

        self.assertIn(TokenType.GAME, types)
        self.assertIn(TokenType.COLON, types)
        self.assertIn(TokenType.ARROW, types)
        self.assertIn(TokenType.INT_TYPE, types)
        self.assertIn(TokenType.FLOAT_TYPE, types)
        self.assertIn(TokenType.BOOL_TYPE, types)
        self.assertIn(TokenType.STRING_TYPE, types)
        self.assertIn(TokenType.VOID_TYPE, types)
        self.assertIn(TokenType.TEXTURE_TYPE, types)
        self.assertIn(TokenType.SPRITESHEET_TYPE, types)
        self.assertIn(TokenType.FONT_TYPE, types)
        self.assertIn(TokenType.SOUND_TYPE, types)
        self.assertIn(TokenType.MUSIC_TYPE, types)
        self.assertIn(TokenType.COLOR_TYPE, types)
        self.assertIn(TokenType.VEC2_TYPE, types)

    def test_skips_comments(self):
        types = self.token_types("let x: int = 1 // ignored\nprint(x)\n")

        self.assertEqual(types[0], TokenType.LET)
        self.assertIn(TokenType.NEWLINE, types)
        self.assertEqual(types[-1], TokenType.EOF)


if __name__ == "__main__":
    unittest.main()
