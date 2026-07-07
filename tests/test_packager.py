import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from easylang.errors import RuntimeError as EasyRuntimeError
from easylang.packager import package_project


class PackagerTests(unittest.TestCase):
    def make_project(self, *, with_dll=False):
        directory = tempfile.TemporaryDirectory()
        root = Path(directory.name)
        (root / "assets").mkdir()
        shutil.copy2(Path("assets/player.png"), root / "assets" / "player.png")
        (root / "dist").mkdir()
        (root / "dist" / "MyGame.easyc").write_text("fake bytecode", encoding="utf-8")
        (root / "main.easy").write_text("print(\"ok\")\n", encoding="utf-8")
        config = {
            "name": "MyGame",
            "entry": "main.easy",
            "output": "dist/MyGame.easyc",
            "assets": "assets",
            "build": "build",
        }
        (root / "easyconfig.json").write_text(json.dumps(config), encoding="utf-8")
        return directory, root

    def test_skip_build_packages_existing_bytecode_and_assets(self):
        directory, root = self.make_project()
        with directory:
            result = package_project(root, skip_build=True)

            self.assertTrue(result.executable.exists())
            self.assertTrue((result.release_root / "assets" / "player.png").exists())
            self.assertTrue((result.release_root / "README.txt").exists())

    def test_zip_release_contains_expected_files(self):
        directory, root = self.make_project()
        with directory:
            result = package_project(root, skip_build=True, zip_release=True)

            self.assertIsNotNone(result.zip_path)
            with zipfile.ZipFile(result.zip_path) as archive:
                names = set(archive.namelist())

        self.assertIn("MyGame/MyGame.easyc", names)
        self.assertIn("MyGame/assets/player.png", names)
        self.assertIn("MyGame/README.txt", names)

    def test_release_readme_mentions_bytecode_execution(self):
        directory, root = self.make_project()
        with directory:
            result = package_project(root, skip_build=True)

            readme = (result.release_root / "README.txt").read_text(encoding="utf-8")
            self.assertIn("easy.exe exec MyGame.easyc", readme)
            self.assertEqual(result.warnings, [])

    def test_missing_bytecode_reports_clear_error(self):
        directory, root = self.make_project()
        with directory:
            (root / "dist" / "MyGame.easyc").unlink()
            with self.assertRaises(EasyRuntimeError) as context:
                package_project(root, skip_build=True)

        self.assertIn("compiled bytecode file does not exist", str(context.exception))
        self.assertIn("--skip-build", str(context.exception))
        self.assertIn("python -m easylang compile", str(context.exception))

    def test_build_func_is_called_unless_skip_build(self):
        directory, root = self.make_project()
        calls = []

        def build(project):
            calls.append(project)
            (root / "dist" / "MyGame.easyc").write_text("fake bytecode", encoding="utf-8")
            return 0

        with directory:
            package_project(root, build_func=build)

        self.assertEqual(calls, [root])


if __name__ == "__main__":
    unittest.main()
