import json
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from easylang.compiler_config import load_project_config
from easylang.errors import EasyLangError
from easylang.errors import RuntimeError as EasyRuntimeError
from easylang.main import (
    build_project,
    compile_file,
    project_bytecode_path,
    project_entry_path,
    project_output_path,
)


GAME_SOURCE = """
game "Project Game" {
    width = 640
    height = 480
}

let player: texture = load_texture(asset("player.png"))

fn draw() -> void {
    clear("black")
    draw_texture(player, 10, 10)
}
"""


class ProjectConfigTests(unittest.TestCase):
    def make_project(self):
        directory = tempfile.TemporaryDirectory()
        root = Path(directory.name)
        (root / "src").mkdir()
        (root / "src" / "main.easy").write_text(GAME_SOURCE, encoding="utf-8")
        (root / "assets").mkdir()
        shutil.copy2(Path("assets/player.png"), root / "assets" / "player.png")
        (root / "easyconfig.json").write_text(
            json.dumps(
                {
                    "name": "ProjectGame",
                    "entry": "src/main.easy",
                    "output": "dist/ProjectGame.easyc",
                    "assets": "assets",
                    "build": "build",
                }
            ),
            encoding="utf-8",
        )
        return directory, root

    def test_project_config_loading_and_path_resolution(self):
        directory, root = self.make_project()
        with directory:
            config = load_project_config(root)
            entry = project_entry_path(config)

            self.assertEqual(config.name, "ProjectGame")
            self.assertEqual(entry, root / "src" / "main.easy")
            self.assertEqual(project_bytecode_path(config, entry), root / "build" / "main.easyc")
            self.assertEqual(project_output_path(config, entry), root / "dist" / "ProjectGame.easyc")

    def test_project_folder_bytecode_compilation(self):
        directory, root = self.make_project()
        with directory:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(compile_file(root), 0)
            bytecode_text = (root / "build" / "main.easyc").read_text(encoding="utf-8")

        self.assertIn('"magic": "EASYBC"', bytecode_text)
        self.assertIn('"has_game": true', bytecode_text)

    def test_project_build_writes_bytecode_without_native_toolchain(self):
        directory, root = self.make_project()
        with directory:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build_project(root), 0)

            self.assertTrue((root / "build" / "main.easyc").exists())

    def test_missing_referenced_asset_does_not_block_bytecode_compilation(self):
        directory, root = self.make_project()
        with directory:
            (root / "assets" / "player.png").unlink()
            with contextlib.redirect_stdout(io.StringIO()):
                with contextlib.redirect_stderr(io.StringIO()) as stderr:
                    result = compile_file(root)

        self.assertEqual(result, 0)
        self.assertEqual(stderr.getvalue(), "")

    def test_missing_unused_asset_folder_is_warning_not_fatal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.easy").write_text('print("ok")\n', encoding="utf-8")
            (root / "easyconfig.json").write_text(
                json.dumps(
                    {
                        "entry": "main.easy",
                        "output": "dist/ProjectGame.easyc",
                        "assets": "assets",
                        "build": "build",
                    }
                ),
                encoding="utf-8",
            )
            with contextlib.redirect_stdout(io.StringIO()):
                with contextlib.redirect_stderr(io.StringIO()) as stderr:
                    result = build_project(root)

        self.assertEqual(result, 0)
        self.assertEqual(stderr.getvalue(), "")

    def test_missing_project_config_errors_for_folder_build(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(EasyRuntimeError) as context:
                load_project_config(Path(directory))

        self.assertIn("Missing easyconfig.json", str(context.exception))

    def test_missing_entry_file_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "easyconfig.json").write_text(
                json.dumps({"entry": "missing.easy"}),
                encoding="utf-8",
            )
            config = load_project_config(root)

            with self.assertRaises(EasyLangError) as context:
                project_entry_path(config)

        self.assertIn("Entry file does not exist", str(context.exception))

    def test_invalid_json_config_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "easyconfig.json").write_text("{ nope", encoding="utf-8")

            with self.assertRaises(EasyRuntimeError) as context:
                load_project_config(root)

        self.assertIn("Invalid easyconfig.json", str(context.exception))

    def test_unsupported_config_field_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "easyconfig.json").write_text(
                json.dumps({"entry": "main.easy", "wat": "nope"}),
                encoding="utf-8",
            )

            with self.assertRaises(EasyRuntimeError) as context:
                load_project_config(root)

        self.assertIn("Unsupported easyconfig.json field", str(context.exception))


if __name__ == "__main__":
    unittest.main()
