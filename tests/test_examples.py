import unittest
from pathlib import Path

from easylang.compiler import compile_source_to_bytecode
from easylang.importer import parse_source_with_imports
from easylang.type_checker import check_ast


def parse(source, filename):
    return parse_source_with_imports(source, filename)


class ExampleTests(unittest.TestCase):
    def test_examples_parse_and_type_check(self):
        root = Path(__file__).resolve().parents[1]
        for path in sorted((root / "examples").glob("*.easy")):
            source = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                program = parse(source, str(path))
                check_ast(program, str(path), source)

    def test_examples_compile_to_bytecode(self):
        root = Path(__file__).resolve().parents[1]
        for path in sorted((root / "examples").glob("*.easy")):
            source = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                module = compile_source_to_bytecode(source, str(path))
                self.assertGreater(len(module.chunk.instructions), 0)


if __name__ == "__main__":
    unittest.main()
