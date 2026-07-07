import unittest

from easylang.ast_nodes import (
    ExpressionStatement,
    FunctionCall,
    FunctionDeclaration,
    GameDeclaration,
    LetStatement,
)
from easylang.lexer import Lexer
from easylang.parser import Parser


def parse(source):
    tokens = Lexer(source, "test.easy").tokenize()
    return Parser(tokens, "test.easy", source).parse()


class ParserTests(unittest.TestCase):
    def test_parses_game_block(self):
        program = parse(
            """
game "Demo" {
    width = 800
    height = 600
    title = "Demo - E@SY"
    fps = 60
}
"""
        )

        game = program.statements[0]
        self.assertIsInstance(game, GameDeclaration)
        self.assertEqual(game.name, "Demo")
        self.assertEqual([setting.name for setting in game.settings], ["width", "height", "title", "fps"])

    def test_parses_typed_variable(self):
        program = parse("let speed: float = 300.0\n")
        statement = program.statements[0]

        self.assertIsInstance(statement, LetStatement)
        self.assertEqual(statement.name, "speed")
        self.assertEqual(statement.type_name, "float")

    def test_parses_typed_function(self):
        program = parse("fn add(a: int, b: int) -> int { return a + b }\n")
        statement = program.statements[0]

        self.assertIsInstance(statement, FunctionDeclaration)
        self.assertEqual(statement.return_type, "int")
        self.assertEqual([param.type_name for param in statement.params], ["int", "int"])

    def test_print_is_a_builtin_call_expression(self):
        program = parse('print("Hello from E@SY")\n')
        statement = program.statements[0]

        self.assertIsInstance(statement, ExpressionStatement)
        self.assertIsInstance(statement.expression, FunctionCall)
        self.assertEqual(statement.expression.callee.name, "print")


if __name__ == "__main__":
    unittest.main()
