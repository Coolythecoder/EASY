import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from easylang import __version__
from easylang.compiler import compile_source_to_bytecode
from easylang.examples_check import run_examples_check
from easylang.importer import parse_source_with_imports
from easylang.packager import package_project
from easylang.release_check import check_readme_alpha_warning, run_release_check
from easylang.setup_check import run_setup_check
from easylang.type_checker import check_ast


class V06ReleaseTests(unittest.TestCase):
    def test_version_is_alpha_release(self):
        self.assertEqual(__version__, "0.6.0-alpha")

    def test_examples_check_runs_without_native_build(self):
        root = Path(__file__).resolve().parents[1]
        output = io.StringIO()

        result = run_examples_check(root, output)

        self.assertEqual(result, 0)
        self.assertIn("E@SY Examples Check", output.getvalue())
        self.assertIn("easy_dodge.easy", output.getvalue())

    def test_release_check_success(self):
        root = Path(__file__).resolve().parents[1]
        output = io.StringIO()

        result = run_release_check(root, output)

        text = output.getvalue()
        self.assertEqual(result, 0)
        self.assertIn("E@SY Release Check 0.6.0-alpha", text)
        self.assertIn("[OK] Bytecode generation works", text)
        self.assertIn("[OK] Bytecode VM executes", text)
        self.assertIn("Ready for public alpha testing.", text)

    def test_release_check_failure_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "README.md").write_text("no alpha warning", encoding="utf-8")

            item = check_readme_alpha_warning(root)

        self.assertEqual(item.status, "FAIL")

    def test_setup_check_plain_english_output(self):
        root = Path(__file__).resolve().parents[1]
        output = io.StringIO()

        result = run_setup_check(root, output)

        self.assertEqual(result, 0)
        text = output.getvalue()
        self.assertIn("E@SY Setup Check", text)
        self.assertIn("Python:", text)
        self.assertIn("Bytecode compiler:", text)
        self.assertIn("no C compiler", text)

    def test_packager_writes_alpha_release_files_and_clean_removes_old_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").mkdir()
            (root / "dist").mkdir()
            (root / "dist" / "Game.easyc").write_text("fake", encoding="utf-8")
            (root / "LICENSE").write_text("license text", encoding="utf-8")
            (root / "main.easy").write_text("print(\"ok\")", encoding="utf-8")
            (root / "easyconfig.json").write_text(
                json.dumps(
                    {
                        "name": "Game",
                        "entry": "main.easy",
                        "output": "dist/Game.easyc",
                        "assets": "assets",
                    }
                ),
                encoding="utf-8",
            )
            result = package_project(root, skip_build=True)
            stale = result.release_root / "old.txt"
            stale.write_text("old", encoding="utf-8")

            result = package_project(root, skip_build=True, clean=True)

            self.assertFalse(stale.exists())
            self.assertTrue((result.release_root / "VERSION.txt").exists())
            self.assertTrue((result.release_root / "LICENSE.txt").exists())
            self.assertIn("0.6.0-alpha", (result.release_root / "README.txt").read_text(encoding="utf-8"))
            self.assertIn("0.6.0-alpha", (result.release_root / "VERSION.txt").read_text(encoding="utf-8"))

    def test_skip_build_does_not_call_builder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "dist").mkdir()
            (root / "dist" / "Game.easyc").write_text("fake", encoding="utf-8")
            (root / "main.easy").write_text("print(\"ok\")", encoding="utf-8")
            (root / "easyconfig.json").write_text(
                json.dumps({"name": "Game", "entry": "main.easy", "output": "dist/Game.easyc"}),
                encoding="utf-8",
            )
            builder = Mock(return_value=1)

            package_project(root, build_func=builder, skip_build=True)

        builder.assert_not_called()

    def test_showcase_project_compiles_to_bytecode(self):
        root = Path(__file__).resolve().parents[1]
        config = root / "showcase" / "easy_dodge" / "easyconfig.json"
        source_path = root / "showcase" / "easy_dodge" / "main.easy"
        data = json.loads(config.read_text(encoding="utf-8"))
        source = source_path.read_text(encoding="utf-8")

        program = parse_source_with_imports(source, str(source_path))
        check_ast(program, str(source_path), source, input_actions=data["input_actions"])
        module = compile_source_to_bytecode(source, str(source_path), input_actions=data["input_actions"])

        self.assertTrue(module.has_game)
        self.assertGreater(len(module.chunk.instructions), 0)


if __name__ == "__main__":
    unittest.main()
