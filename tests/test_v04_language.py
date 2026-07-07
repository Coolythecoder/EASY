import tempfile
import unittest
from pathlib import Path

from easylang.compiler import compile_source_to_bytecode
from easylang.errors import EasyLangError
from easylang.errors import TypeError as EasyTypeError
from easylang.importer import load_program, parse_source_with_imports
from easylang.interpreter import Interpreter
from easylang.lexer import Lexer
from easylang.parser import Parser
from easylang.type_checker import check_ast


def parse(source: str, filename: str = "test.easy"):
    return Parser(Lexer(source, filename).tokenize(), filename, source).parse()


def check(source: str):
    return check_ast(parse(source), "test.easy", source)


def run_script(source: str) -> list[str]:
    output: list[str] = []
    program = parse_source_with_imports(source, "test.easy")
    Interpreter("test.easy", source, output.append).interpret(program)
    return output


class V04LanguageTests(unittest.TestCase):
    def test_imports_expand_relative_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "maths.easy").write_text(
                """
fn add_one(value: int) -> int {
    return value + 1
}
""",
                encoding="utf-8",
            )
            main = root / "main.easy"
            main.write_text(
                """
import "maths.easy"
print(add_one(41))
""",
                encoding="utf-8",
            )

            program = load_program(main)
            check_ast(program, str(main), main.read_text(encoding="utf-8"))
            output: list[str] = []
            Interpreter(str(main), "", output.append).interpret(program)

        self.assertEqual(output, ["42"])

    def test_import_errors_are_human_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            main = Path(directory) / "main.easy"
            main.write_text('import "missing.easy"\n', encoding="utf-8")

            with self.assertRaises(EasyLangError) as context:
                load_program(main)

        self.assertIn("Imported file does not exist", str(context.exception))
        self.assertIn("main.easy", str(context.exception))

    def test_import_error_source_line_ignores_utf8_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            main = Path(directory) / "main.easy"
            main.write_text('\ufeffimport "missing.easy"\n', encoding="utf-8")

            with self.assertRaises(EasyLangError) as context:
                load_program(main)

        self.assertIn('import "missing.easy"', str(context.exception))
        self.assertNotIn("\\ufeff", str(context.exception))

    def test_imports_need_saved_source_file(self):
        with self.assertRaises(EasyLangError) as context:
            parse_source_with_imports('import "helpers.easy"\n', "<stdin>")

        self.assertIn("Imports require a saved .easy file", str(context.exception))
        self.assertIn("^", str(context.exception))

    def test_const_rejects_reassignment_and_mutation(self):
        cases = [
            (
                """
const value: int = 1
value = 2
""",
                "Cannot assign to const variable 'value'",
            ),
            (
                """
struct Point { x: int }
const point: Point = Point { x = 1 }
point.x = 2
""",
                "Cannot modify const variable 'point'",
            ),
            (
                """
const values: array<int> = [1]
values.push(2)
""",
                "Cannot modify const variable 'values'",
            ),
        ]
        for source, message in cases:
            with self.subTest(message=message):
                with self.assertRaises(EasyTypeError) as context:
                    check(source)
                self.assertIn(message, str(context.exception))

    def test_break_and_continue_work_in_interpreter(self):
        output = run_script(
            """
for i in range(0, 6) {
    if i == 1 {
        continue
    }

    if i == 4 {
        break
    }

    print(i)
}
"""
        )

        self.assertEqual(output, ["0", "2", "3"])

    def test_break_and_continue_outside_loop_are_errors(self):
        for source, message in [("break\n", "break can only"), ("continue\n", "continue can only")]:
            with self.subTest(source=source):
                with self.assertRaises(EasyTypeError) as context:
                    check(source)
                self.assertIn(message, str(context.exception))

    def test_array_clear_remove_at_and_is_empty(self):
        output = run_script(
            """
let values: array<int> = [1, 2, 3]
values.remove_at(1)
print(values.count)
print(values[1])
print(values.is_empty())
values.clear()
print(values.count)
print(values.is_empty())
"""
        )

        self.assertEqual(output, ["2", "3", "false", "0", "true"])

    def test_bytecode_compiler_for_v04_features(self):
        module = compile_source_to_bytecode(
            """
const LIMIT: int = 3
let values: array<int> = []

fn fill() -> void {
    for i in range(0, 10) {
        if i == LIMIT {
            break
        }
        values.push(i)
    }

    values.remove_at(0)

    if not values.is_empty() {
        values.clear()
    }
}

fill()
""",
            "test.easy",
        )

        self.assertGreater(len(module.chunk.instructions), 0)

    def test_bytecode_vm_runs_v04_features(self):
        output = []
        from easylang.vm import BytecodeVM

        module = compile_source_to_bytecode(
            """
let values: array<int> = []
for i in range(0, 4) {
    if i == 1 {
        continue
    }
    values.push(i)
}
values.remove_at(0)
print(values.count)
print(values[0])
""",
            "test.easy",
        )
        BytecodeVM(output=output.append).run(module)

        self.assertEqual(output, ["2", "2"])


if __name__ == "__main__":
    unittest.main()
