import unittest

from easylang.errors import TypeError as EasyTypeError
from easylang.lexer import Lexer
from easylang.parser import Parser
from easylang.type_checker import check_ast


def check(source):
    program = Parser(Lexer(source, "test.easy").tokenize(), "test.easy", source).parse()
    return check_ast(program, "test.easy", source)


class TypeCheckerTests(unittest.TestCase):
    def test_accepts_typed_game_program(self):
        check(
            """
game "Demo" {
    width = 800
    height = 600
    fps = 60
}

let x: float = 100

fn update(dt: float) -> void {
    x = x + dt
}
"""
        )

    def test_catches_invalid_assignment(self):
        with self.assertRaises(EasyTypeError) as context:
            check('let x: float = "hello"\n')

        self.assertIn("Cannot assign string to variable 'x' of type float", str(context.exception))
        self.assertIn("test.easy", str(context.exception))
        self.assertIn("^", str(context.exception))

    def test_catches_undefined_variable(self):
        with self.assertRaises(EasyTypeError) as context:
            check("print(missing)\n")

        self.assertIn("Undefined variable 'missing'", str(context.exception))

    def test_catches_wrong_function_call(self):
        with self.assertRaises(EasyTypeError) as context:
            check(
                """
fn add(a: int, b: int) -> int {
    return a + b
}

print(add(1))
"""
            )

        self.assertIn("expects 2 argument", str(context.exception))

    def test_catches_invalid_operator_usage(self):
        with self.assertRaises(EasyTypeError) as context:
            check('let x = "a" - "b"\n')

        self.assertIn("Operator '-'", str(context.exception))

    def test_catches_non_bool_condition(self):
        with self.assertRaises(EasyTypeError) as context:
            check("if 1 { print(1) }\n")

        self.assertIn("If condition must be bool", str(context.exception))

    def test_catches_game_only_function_outside_game(self):
        with self.assertRaises(EasyTypeError) as context:
            check('clear("black")\n')

        self.assertIn("can only be used in a game program", str(context.exception))

    def test_catches_missing_return(self):
        with self.assertRaises(EasyTypeError) as context:
            check("fn bad() -> int { let x: int = 1 }\n")

        self.assertIn("must return int", str(context.exception))

    def test_catches_void_value_return(self):
        with self.assertRaises(EasyTypeError) as context:
            check("fn bad() -> void { return print(\"nope\") }\n")

        self.assertIn("Cannot return a value from a void function", str(context.exception))

    def test_catches_void_argument_to_print(self):
        with self.assertRaises(EasyTypeError) as context:
            check("print(print(\"inner\"))\n")

        self.assertIn("print(value) expects", str(context.exception))

    def test_catches_duplicate_game_blocks(self):
        with self.assertRaises(EasyTypeError) as context:
            check('game "One" {}\ngame "Two" {}\n')

        self.assertIn("Only one game block is allowed", str(context.exception))

    def test_catches_duplicate_function_names(self):
        with self.assertRaises(EasyTypeError) as context:
            check("fn f() -> void {}\nfn f() -> void {}\n")

        self.assertIn("already defined", str(context.exception))

    def test_asset_path_cannot_escape_asset_folder(self):
        with self.assertRaises(EasyTypeError) as context:
            check('print(asset("../secret.txt"))\n')

        self.assertIn("cannot escape", str(context.exception))

    def test_dynamic_asset_path_is_allowed_when_string_typed(self):
        check(
            """
let path = "player.png"
print(asset(path))
"""
        )


if __name__ == "__main__":
    unittest.main()
