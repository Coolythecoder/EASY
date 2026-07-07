import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class CliTests(unittest.TestCase):
    def test_direct_source_path_dispatches_to_gui_for_file_association(self):
        from easylang import main

        with patch("easylang.main.gui", return_value=0) as gui:
            result = main.main(["examples/hello.easy"])

        self.assertEqual(result, 0)
        gui.assert_called_once_with(Path("examples/hello.easy"))

    def test_direct_bytecode_path_dispatches_to_runtime_for_file_association(self):
        from easylang import main

        with patch("easylang.main.exec_bytecode_file", return_value=0) as exec_file:
            result = main.main(["examples/hello.easyc"])

        self.assertEqual(result, 0)
        exec_file.assert_called_once_with(Path("examples/hello.easyc"))

    def test_doctor_reports_bytecode_backend(self):
        root = Path(__file__).resolve().parents[1]
        process = subprocess.run(
            [sys.executable, "-m", "easylang", "doctor"],
            cwd=root,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(process.returncode, 0)
        self.assertIn("E@SY version", process.stdout)
        self.assertIn("Project config:", process.stdout)
        self.assertIn("Configured entry file:", process.stdout)
        self.assertIn("Configured asset folder:", process.stdout)
        self.assertIn("Configured build folder:", process.stdout)
        self.assertIn("Configured output path:", process.stdout)
        self.assertIn("Compiler backend: E@SY bytecode VM", process.stdout)
        self.assertIn("Native C backend: removed", process.stdout)

    def test_doctor_accepts_project_path(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "main.easy").write_text('print("ok")\n', encoding="utf-8")
            (project / "easyconfig.json").write_text(
                '{"entry": "main.easy", "build": "build"}',
                encoding="utf-8",
            )

            process = subprocess.run(
                [sys.executable, "-m", "easylang", "doctor", str(project)],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(process.returncode, 0)
        self.assertIn(f"detected at {project / 'easyconfig.json'}", process.stdout)

    def test_easy_extension_check_is_case_insensitive_on_windows_paths(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "HELLO.EASY"
            source_path.write_text('print("Hello from E@SY")\n', encoding="utf-8")

            process = subprocess.run(
                [sys.executable, "-m", "easylang", "run", str(source_path)],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(process.returncode, 0)
        self.assertIn("Hello from E@SY", process.stdout)

    def test_direct_main_script_entry_point_runs(self):
        root = Path(__file__).resolve().parents[1]
        process = subprocess.run(
            [sys.executable, "easylang/main.py", "run", "examples/hello.easy"],
            cwd=root,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(process.returncode, 0)
        self.assertIn("Hello from E@SY", process.stdout)

    def test_compile_exec_and_disassemble_bytecode(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "hello.easy"
            bytecode_path = Path(directory) / "hello.easyc"
            source_path.write_text('print("Hello bytecode")\n', encoding="utf-8")

            compile_process = subprocess.run(
                [sys.executable, "-m", "easylang", "compile", str(source_path)],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )
            exec_process = subprocess.run(
                [sys.executable, "-m", "easylang", "exec", str(bytecode_path)],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )
            dis_process = subprocess.run(
                [sys.executable, "-m", "easylang", "dis", str(bytecode_path)],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(compile_process.returncode, 0, compile_process.stderr)
        self.assertEqual(exec_process.returncode, 0, exec_process.stderr)
        self.assertEqual(dis_process.returncode, 0, dis_process.stderr)
        self.assertIn("Hello bytecode", exec_process.stdout)
        self.assertIn("LOAD_CONST", dis_process.stdout)

    def test_exec_game_bytecode_headless(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "game.easy"
            bytecode_path = Path(directory) / "game.easyc"
            source_path.write_text(
                """
game "Headless CLI" {}
let frames: int = 0
fn update(dt: float) -> void { frames = frames + 1 }
fn draw() -> void { clear("black") }
""",
                encoding="utf-8",
            )

            compile_process = subprocess.run(
                [sys.executable, "-m", "easylang", "compile", str(source_path)],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )
            exec_process = subprocess.run(
                [sys.executable, "-m", "easylang", "exec", str(bytecode_path), "--headless", "--frames", "2"],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(compile_process.returncode, 0, compile_process.stderr)
        self.assertEqual(exec_process.returncode, 0, exec_process.stderr)

    def test_help_lists_gui_command(self):
        root = Path(__file__).resolve().parents[1]
        process = subprocess.run(
            [sys.executable, "-m", "easylang", "--help"],
            cwd=root,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(process.returncode, 0)
        self.assertIn("gui", process.stdout)

    def test_alpha_check_commands_dispatch(self):
        root = Path(__file__).resolve().parents[1]
        commands = [
            ("setup-check", "E@SY Setup Check"),
            ("examples-check", "E@SY Examples Check"),
            ("release-check", "E@SY Release Check"),
        ]
        for command, expected in commands:
            with self.subTest(command=command):
                process = subprocess.run(
                    [sys.executable, "-m", "easylang", command],
                    cwd=root,
                    text=True,
                    capture_output=True,
                    check=False,
                )

                self.assertEqual(process.returncode, 0, process.stderr)
                self.assertIn(expected, process.stdout)

    def test_gui_module_imports(self):
        import easylang.gui

        self.assertTrue(hasattr(easylang.gui, "launch_gui"))

    def test_gui_script_does_not_shadow_stdlib_token(self):
        root = Path(__file__).resolve().parents[1]
        process = subprocess.run(
            [
                sys.executable,
                "-c",
                "import runpy; runpy.run_path('gui.py', run_name='not_main'); print('ok')",
            ],
            cwd=root / "easylang",
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("ok", process.stdout)


if __name__ == "__main__":
    unittest.main()
