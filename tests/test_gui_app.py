import inspect
import json
import tempfile
import unittest
import contextlib
import io
from pathlib import Path
from unittest.mock import Mock, patch

from easylang import gui_app


class GuiAppHelperTests(unittest.TestCase):
    def make_project_with_example(self, root: Path) -> Path:
        (root / "examples").mkdir(parents=True)
        source = root / "examples" / "moving_square.easy"
        source.write_text('print("ok")\n', encoding="utf-8")
        config = gui_app.default_project_config("ExampleGame")
        config["entry"] = "examples/moving_square.easy"
        gui_app.save_project_config(root, config)
        return source

    def make_project_with_distinct_current_and_entry(self, root: Path):
        (root / "examples").mkdir(parents=True)
        entry = root / "examples" / "moving_square.easy"
        current = root / "examples" / "keyboard_input.easy"
        entry.write_text('print("entry")\n', encoding="utf-8")
        current.write_text('print("current")\n', encoding="utf-8")
        config = gui_app.default_project_config("ExampleGame")
        config["entry"] = "examples/moving_square.easy"
        config["output"] = "dist/moving_square.easyc"
        gui_app.save_project_config(root, config)
        return current, entry

    def test_default_project_files_can_be_created(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "MyGame"
            config = gui_app.create_default_project(project)

            self.assertEqual(config["entry"], "main.easy")
            self.assertTrue((project / "easyconfig.json").exists())
            self.assertTrue((project / "main.easy").exists())
            self.assertTrue((project / "assets").is_dir())
            self.assertTrue((project / "build").is_dir())
            self.assertTrue((project / "dist").is_dir())
            self.assertIn("game", (project / "main.easy").read_text(encoding="utf-8"))

    def test_easyconfig_json_save_and_load(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            config = gui_app.default_project_config("TestGame")
            config["output"] = "dist/TestGame.easyc"

            path = gui_app.save_project_config(project, config)
            loaded = gui_app.load_project_config_json(project)

            self.assertEqual(path, project / "easyconfig.json")
            self.assertEqual(loaded["name"], "TestGame")
            self.assertEqual(loaded["output"], "dist/TestGame.easyc")

    def test_project_path_helpers(self):
        project = Path("C:/games/example")
        config = {
            "entry": "src/main.easy",
            "build": "build",
            "output": "dist/game.easyc",
        }

        self.assertEqual(gui_app.configured_entry_path(project, config), project / "src/main.easy")
        self.assertEqual(gui_app.configured_build_dir(project, config), project / "build")
        self.assertEqual(gui_app.configured_dist_dir(project, config), project / "dist")
        self.assertEqual(
            gui_app.bytecode_path_for_entry(project, config),
            project / "build/main.easyc",
        )
        self.assertEqual(gui_app.relative_project_path(project, project / "src/main.easy"), "src/main.easy")

    def test_project_root_resolver_prefers_opened_project_with_config(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            opened = base / "Opened"
            other = base / "Other"
            current = self.make_project_with_example(other)
            gui_app.save_project_config(opened, gui_app.default_project_config("OpenedGame"))

            self.assertEqual(gui_app.resolve_project_root(current, opened), opened)

    def test_project_root_resolver_walks_up_from_current_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = self.make_project_with_example(root)

            self.assertEqual(gui_app.resolve_project_root(current, None), root.resolve())

    def test_project_root_resolver_returns_none_without_config(self):
        with tempfile.TemporaryDirectory() as directory:
            current = Path(directory) / "examples" / "moving_square.easy"
            current.parent.mkdir()
            current.write_text('print("ok")\n', encoding="utf-8")

            self.assertIsNone(gui_app.resolve_project_root(current, None))

    def test_run_source_selection_does_not_treat_examples_as_project_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = self.make_project_with_example(root)

            self.assertFalse((root / "examples" / "easyconfig.json").exists())
            self.assertEqual(gui_app.resolve_project_root(current, None), root.resolve())
            self.assertEqual(gui_app.select_run_source(current, None), current)

    def test_bytecode_path_uses_root_build_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = self.make_project_with_example(root)
            config = gui_app.load_project_config_json(root)
            project_root = gui_app.resolve_project_root(current, None)

            generated = gui_app.bytecode_path_for_source(current, project_root, config)

            self.assertEqual(generated, root.resolve() / "build" / "moving_square.easyc")
            self.assertNotEqual(generated, root / "examples" / "build" / "moving_square.easyc")

    def test_build_target_uses_root_easyconfig_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = self.make_project_with_example(root)

            self.assertEqual(gui_app.build_target_for_action(current, None), root.resolve())

    def test_doctor_report_displays_resolved_project_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = self.make_project_with_example(root)

            report = gui_app.gui_doctor_report(current, None)

            self.assertIn(f"Resolved project root: {root.resolve()}", report)
            self.assertIn(f"{gui_app.CONFIG_FILENAME} path: {root.resolve() / gui_app.CONFIG_FILENAME}", report)
            self.assertIn(f"Entry file: {current.resolve()}", report)
            self.assertIn(f"Build folder: {root.resolve() / 'build'}", report)

    def test_run_script_on_hello_shows_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "hello.easy"
            source.write_text('print("Hello from E@SY")\n', encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = gui_app.run_script_action(source)

        self.assertEqual(result, 0)
        self.assertIn("Source file:", stdout.getvalue())
        self.assertIn("Hello from E@SY", stdout.getvalue())

    def test_run_script_on_game_file_explains_native_game_path(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "game.easy"
            game_text = 'game "Demo" {\n    width = 640\n    height = 480\n}\n'
            source.write_text(game_text, encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = gui_app.run_script_action(source)
            detected = gui_app.is_game_program(game_text, str(source))

        self.assertEqual(result, 0)
        self.assertTrue(detected)
        self.assertIn("Interpreter mode does not run a native game loop", stdout.getvalue())
        self.assertIn("Run Bytecode", stdout.getvalue())

    def test_doctor_report_returns_visible_context_text(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = self.make_project_with_example(root)

            report = gui_app.gui_doctor_report(current, root)

        self.assertIn("E@SY GUI project context", report)
        self.assertIn("Opened project root:", report)
        self.assertIn("Resolved project root:", report)
        self.assertIn("Current file:", report)

    def test_output_routing_uses_expected_tabs(self):
        self.assertEqual(gui_app.output_routing_for_action("Run Script").output_tab, gui_app.TAB_BUILD)
        self.assertEqual(gui_app.output_routing_for_action("Run Bytecode").select_tab, gui_app.TAB_BUILD)
        self.assertEqual(gui_app.output_routing_for_action("Doctor").output_tab, gui_app.TAB_DOCTOR)
        self.assertEqual(gui_app.output_routing_for_action("Doctor").select_tab, gui_app.TAB_DOCTOR)
        self.assertEqual(gui_app.output_routing_for_action("Compile Bytecode").output_tab, gui_app.TAB_BUILD)
        self.assertEqual(gui_app.output_routing_for_action("Compile Bytecode").select_tab, gui_app.TAB_BYTECODE)

    def test_run_bytecode_calls_compile_pipeline_and_executes_on_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = self.make_project_with_example(root)
            plan = gui_app.build_plan_for_action(current, root, gui_app.TARGET_PROJECT_ENTRY)
            build_file = Mock(return_value=0)

            with patch("easylang.gui_app.compiler_main.exec_bytecode_file", return_value=0) as exec_file:
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    result = gui_app.build_and_run_game_action(
                        plan,
                        build_file=build_file,
                    )

        self.assertEqual(result, 0)
        build_file.assert_called_once_with(root, plan.output_exe)
        exec_file.assert_called_once_with(plan.output_exe)
        self.assertIn("Target mode: project entry", stdout.getvalue())
        self.assertIn("Output bytecode:", stdout.getvalue())
        self.assertIn("Executing bytecode:", stdout.getvalue())

    def test_current_file_build_plan_uses_dist_output_name(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current, _entry = self.make_project_with_distinct_current_and_entry(root)

            plan = gui_app.build_plan_for_action(current, root, gui_app.TARGET_CURRENT)

        self.assertIsNotNone(plan)
        self.assertFalse(plan.uses_project_entry)
        self.assertEqual(plan.target_mode, gui_app.TARGET_CURRENT)
        self.assertEqual(plan.source_path, current)
        self.assertEqual(plan.build_target, current)
        self.assertEqual(plan.output_exe, root / "dist" / "keyboard_input.easyc")
        self.assertIn("Target mode: current file", gui_app.format_build_plan(plan))
        self.assertIn(f"Entry file: {current}", gui_app.format_build_plan(plan))

    def test_project_entry_build_plan_uses_configured_entry_and_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current, entry = self.make_project_with_distinct_current_and_entry(root)

            plan = gui_app.build_plan_for_action(current, root, gui_app.TARGET_PROJECT_ENTRY)

        self.assertIsNotNone(plan)
        self.assertTrue(plan.uses_project_entry)
        self.assertEqual(plan.target_mode, gui_app.TARGET_PROJECT_ENTRY)
        self.assertEqual(plan.source_path, entry)
        self.assertEqual(plan.build_target, root)
        self.assertEqual(plan.output_exe, root / "dist" / "moving_square.easyc")

    def test_run_bytecode_current_target_passes_output_to_compile_pipeline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current, _entry = self.make_project_with_distinct_current_and_entry(root)
            plan = gui_app.build_plan_for_action(current, root, gui_app.TARGET_CURRENT)
            build_file = Mock(return_value=0)

            with patch("easylang.gui_app.compiler_main.exec_bytecode_file", return_value=0) as exec_file:
                with contextlib.redirect_stdout(io.StringIO()):
                    result = gui_app.build_and_run_game_action(
                        plan,
                        build_file=build_file,
                    )

        self.assertEqual(result, 0)
        build_file.assert_called_once_with(current, root / "dist" / "keyboard_input.easyc")
        exec_file.assert_called_once_with(root / "dist" / "keyboard_input.easyc")

    def test_run_bytecode_game_launches_separate_process(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "main.easy"
            bytecode = root / "main.easyc"
            source.write_text('game "Demo" {}\nfn draw() -> void { clear("black") }\n', encoding="utf-8")

            with patch("easylang.gui_app.subprocess.Popen") as popen:
                with patch("easylang.gui_app.compiler_main.exec_bytecode_file") as exec_file:
                    with contextlib.redirect_stdout(io.StringIO()) as stdout:
                        result = gui_app.run_bytecode_output(source, bytecode, root)

        self.assertEqual(result, 0)
        popen.assert_called_once()
        exec_file.assert_not_called()
        self.assertIn("Launched game runtime process", stdout.getvalue())

    def test_build_and_run_game_does_not_launch_after_failed_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = self.make_project_with_example(root)
            plan = gui_app.build_plan_for_action(current, root, gui_app.TARGET_PROJECT_ENTRY)
            build_file = Mock(return_value=1)

            with patch("easylang.gui_app.compiler_main.exec_bytecode_file") as exec_file:
                with contextlib.redirect_stdout(io.StringIO()):
                    with contextlib.redirect_stderr(io.StringIO()) as stderr:
                        result = gui_app.build_and_run_game_action(
                            plan,
                            build_file=build_file,
                        )

        self.assertEqual(result, 1)
        build_file.assert_called_once_with(root, plan.output_exe)
        exec_file.assert_not_called()
        self.assertIn("Bytecode compilation failed", stderr.getvalue())

    def test_gui_distinguishes_current_file_from_project_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current, entry = self.make_project_with_distinct_current_and_entry(root)
            config = gui_app.load_project_config_json(root)

            current_target = gui_app.select_action_source(
                current,
                root,
                gui_app.TARGET_CURRENT,
                config,
            )
            entry_target = gui_app.select_action_source(
                current,
                root,
                gui_app.TARGET_PROJECT_ENTRY,
                config,
            )

        self.assertEqual(current_target, current)
        self.assertEqual(entry_target, entry)

    def test_target_summary_shows_current_entry_and_active_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current, entry = self.make_project_with_distinct_current_and_entry(root)
            config = gui_app.load_project_config_json(root)

            lines = gui_app.target_summary_lines(
                current,
                root,
                gui_app.TARGET_CURRENT,
                gui_app.TARGET_PROJECT_ENTRY,
                config,
            )

        self.assertEqual(lines["current"], f"Current file: {current.resolve()}")
        self.assertEqual(lines["entry"], f"Project entry: {entry.resolve()}")
        self.assertIn("Run Script -> current file", lines["active"])
        self.assertIn("Bytecode -> project entry", lines["active"])

    def test_config_with_current_file_as_project_entry_uses_relative_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current, _entry = self.make_project_with_distinct_current_and_entry(root)
            config = gui_app.load_project_config_json(root)

            updated = gui_app.config_with_current_file_as_entry(root, current, config)

        self.assertEqual(updated["entry"], "examples/keyboard_input.easy")
        self.assertEqual(config["entry"], "examples/moving_square.easy")

    def test_error_parsing_extracts_location_and_message(self):
        text = (
            "E@SY syntax error in examples/hello.easy at line 3, column 12:\n"
            "Expected expression.\n"
            "print(\n"
            "           ^\n"
        )

        errors = gui_app.parse_compiler_errors(text)

        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].file, "examples/hello.easy")
        self.assertEqual(errors[0].line, 3)
        self.assertEqual(errors[0].column, 12)
        self.assertEqual(errors[0].message, "Expected expression.")

    def test_tool_style_error_parsing(self):
        errors = gui_app.parse_compiler_errors("build/main.easy:12:3: error: bad thing\n")

        self.assertEqual(errors[0].file, "build/main.easy")
        self.assertEqual(errors[0].line, 12)
        self.assertEqual(errors[0].column, 3)
        self.assertEqual(errors[0].message, "bad thing")

    def test_gui_auto_registers_file_associations_without_prompt(self):
        app = object.__new__(gui_app.EasyGuiApp)
        app.build_output = object()
        app._append_text = Mock()
        app._set_status = Mock()

        with patch("easylang.gui_app.register_platform_file_associations", return_value="registered"):
            app.auto_register_file_associations()

        app._append_text.assert_called_once_with(app.build_output, "registered\n")
        app._set_status.assert_called_once_with("File associations ready")

    def test_gui_delegates_to_existing_compiler_pipeline(self):
        source = inspect.getsource(gui_app)

        self.assertIn("compiler_main.run_file", source)
        self.assertIn("compiler_main.compile_bytecode_file", source)
        self.assertIn("compiler_main.build_file", source)
        self.assertIn("compiler_main.exec_bytecode_file", source)
        self.assertIn("compiler_main.doctor", source)
        self.assertNotIn("Lexer(", source)
        self.assertNotIn("Parser(", source)

    def test_gui_has_icon_colour_theme_and_customtkinter_hook(self):
        self.assertEqual(gui_app.EASY_THEME["accent"], "#168BFF")
        self.assertIn("purple", gui_app.EASY_THEME)
        self.assertIn("magenta", gui_app.EASY_THEME)
        self.assertTrue(gui_app.CUSTOMTKINTER_AVAILABLE)
        self.assertIs(gui_app.Tk, gui_app.ctk.CTk)
        self.assertIs(gui_app.Toplevel, gui_app.ctk.CTkToplevel)

    def test_gui_schedules_file_association_registration_automatically(self):
        source = inspect.getsource(gui_app.EasyGuiApp.__init__)

        self.assertIn("self.root.after(400, self.auto_register_file_associations)", source)


if __name__ == "__main__":
    unittest.main()
