import io
import logging
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from easylang import cli_entry, gui_entry, resources, user_paths
from easylang.app_logging import LOGGER_NAME, configure_logging
from easylang.setup_check import run_setup_check
from tools import build_windows_exe
from tools import build_windows_portable


class WindowsDistributionTests(unittest.TestCase):
    def test_resource_path_source_mode(self):
        path = resources.resource_path("README.md")

        self.assertTrue(path.exists())
        self.assertEqual(path.name, "README.md")

    def test_resource_path_pyinstaller_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory)
            (bundle / "docs").mkdir()
            (bundle / "docs" / "README.md").write_text("bundled docs", encoding="utf-8")

            with patch.object(resources.sys, "frozen", True, create=True), patch.object(
                resources.sys,
                "_MEIPASS",
                str(bundle),
                create=True,
            ):
                path = resources.resource_path("docs/README.md")

        self.assertEqual(path, bundle / "docs" / "README.md")

    def test_user_path_helpers_create_expected_folders(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"EASY_APPDATA": directory, "EASY_PROJECTS_DIR": str(Path(directory) / "projects")}):
                projects = user_paths.projects_dir(create=True)
                logs = user_paths.logs_dir(create=True)
                settings = user_paths.mark_first_run_seen()

                self.assertTrue(projects.is_dir())
                self.assertTrue(logs.is_dir())
                self.assertTrue(settings.exists())
                self.assertFalse(user_paths.should_show_first_run())

    def test_cli_entry_delegates_to_main(self):
        with patch("easylang.cli_entry.configure_logging"), patch("easylang.cli_entry.cli_main", return_value=7) as main:
            result = cli_entry.main(["doctor"])

        self.assertEqual(result, 7)
        main.assert_called_once_with(["doctor"])

    def test_gui_entry_imports_and_delegates(self):
        with patch("easylang.gui_entry.configure_logging"), patch("easylang.gui_entry.launch_gui", return_value=0) as launch:
            result = gui_entry.main()

        self.assertEqual(result, 0)
        launch.assert_called_once_with()

    def test_pyinstaller_spec_files_exist(self):
        root = Path(__file__).resolve().parents[1]

        cli_spec = root / "packaging" / "pyinstaller" / "easy_cli.spec"
        studio_spec = root / "packaging" / "pyinstaller" / "easy_studio.spec"
        self.assertTrue(cli_spec.exists())
        self.assertTrue(studio_spec.exists())
        self.assertIn("collect_data_files(\"customtkinter\")", cli_spec.read_text(encoding="utf-8"))
        self.assertIn("collect_data_files(\"customtkinter\")", studio_spec.read_text(encoding="utf-8"))

    def test_inno_installer_registers_file_associations(self):
        root = Path(__file__).resolve().parents[1]
        script = (root / "packaging" / "inno" / "easy_setup.iss").read_text(encoding="utf-8")

        self.assertIn("EasyLang.Source.1", script)
        self.assertIn("EasyLang.Bytecode.1", script)
        self.assertIn("Software\\Classes\\.easy", script)
        self.assertIn("Software\\Classes\\.easyc", script)
        self.assertIn('"{app}\\easy.exe"" ""%1"', script)
        self.assertNotIn("Tasks: fileassoc", script)
        self.assertNotIn("Flags: unchecked; Tasks: fileassoc", script)

    def test_linux_and_macos_file_association_metadata_exists(self):
        root = Path(__file__).resolve().parents[1]

        linux_xml = (root / "packaging" / "linux" / "easylang.xml").read_text(encoding="utf-8")
        desktop = (root / "packaging" / "linux" / "easylang.desktop").read_text(encoding="utf-8")
        plist = (root / "packaging" / "macos" / "Info.plist").read_text(encoding="utf-8")

        self.assertIn("text/vnd.easylang.source", linux_xml)
        self.assertIn("application/vnd.easylang.bytecode+json", linux_xml)
        self.assertIn("MimeType=text/vnd.easylang.source;application/vnd.easylang.bytecode+json;", desktop)
        self.assertIn("com.easylang.source", plist)
        self.assertIn("com.easylang.bytecode", plist)

    def test_windows_exe_builder_missing_pyinstaller_is_readable(self):
        output = io.StringIO()

        with patch("tools.build_windows_exe.pyinstaller_available", return_value=False), patch(
            "sys.stdout",
            output,
        ):
            result = build_windows_exe.build_windows_executables()

        self.assertEqual(result, 1)
        self.assertIn("PyInstaller is not installed", output.getvalue())
        self.assertIn("pip install -r requirements-dev.txt", output.getvalue())

    def test_windows_exe_builder_missing_customtkinter_is_readable(self):
        output = io.StringIO()

        with patch("tools.build_windows_exe.pyinstaller_available", return_value=True), patch(
            "tools.build_windows_exe.package_available",
            side_effect=lambda name: name != "customtkinter",
        ), patch("sys.stdout", output):
            result = build_windows_exe.build_windows_executables()

        self.assertEqual(result, 1)
        self.assertIn("CustomTkinter is not installed", output.getvalue())
        self.assertIn("pip install -r requirements-dev.txt", output.getvalue())

    def test_portable_zip_builder_creates_expected_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dist_windows = root / "dist" / "windows"
            releases = root / "dist" / "releases"
            dist_windows.mkdir(parents=True)
            (dist_windows / "easy.exe").write_text("cli", encoding="utf-8")
            (dist_windows / "E@SY Studio.exe").write_text("gui", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "README.md").write_text("docs", encoding="utf-8")
            (root / "examples").mkdir()
            (root / "examples" / "hello.easy").write_text('print("hi")\n', encoding="utf-8")
            (root / "README.md").write_text("readme", encoding="utf-8")
            (root / "LICENSE").write_text("license", encoding="utf-8")
            (root / "CHANGELOG.md").write_text("changes", encoding="utf-8")
            (root / "ROADMAP.md").write_text("roadmap", encoding="utf-8")

            with patch.object(build_windows_portable, "ROOT", root), patch.object(
                build_windows_portable,
                "DIST_WINDOWS",
                dist_windows,
            ), patch.object(build_windows_portable, "RELEASES_DIR", releases), patch.object(
                build_windows_portable,
                "PORTABLE_ROOT",
                releases / build_windows_portable.PORTABLE_NAME,
            ), patch.object(
                build_windows_portable,
                "ZIP_PATH",
                releases / f"{build_windows_portable.PORTABLE_NAME}.zip",
            ):
                zip_path = build_windows_portable.build_portable_zip()

            portable_root = releases / build_windows_portable.PORTABLE_NAME
            self.assertTrue((portable_root / "easy.exe").exists())
            self.assertTrue((portable_root / "E@SY Studio.exe").exists())
            self.assertTrue((portable_root / "README.txt").exists())
            self.assertTrue((portable_root / "VERSION.txt").exists())
            self.assertFalse((portable_root / "toolchain").exists())
            with zipfile.ZipFile(zip_path) as archive:
                names = set(archive.namelist())
            self.assertIn(f"{build_windows_portable.PORTABLE_NAME}/README.txt", names)
            self.assertIn(f"{build_windows_portable.PORTABLE_NAME}/VERSION.txt", names)

    def test_setup_check_mentions_bytecode_backend(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            output = io.StringIO()

            result = run_setup_check(base, output)

        self.assertEqual(result, 0)
        self.assertIn("Bytecode compiler:", output.getvalue())
        self.assertIn("no C compiler", output.getvalue())

    def test_distribution_docs_and_scripts_exist(self):
        root = Path(__file__).resolve().parents[1]

        self.assertTrue((root / "docs" / "installing-easy.md").exists())
        self.assertTrue((root / "scripts" / "build_windows_exe.bat").exists())
        self.assertTrue((root / "scripts" / "build_windows_portable.bat").exists())
        self.assertTrue((root / "scripts" / "setup_check.bat").exists())
        self.assertTrue((root / "scripts" / "examples_check.bat").exists())

    def test_logging_creates_log_file(self):
        with tempfile.TemporaryDirectory() as directory:
            logger = logging.getLogger(LOGGER_NAME)
            for handler in list(logger.handlers):
                logger.removeHandler(handler)
                handler.close()
            with patch.dict(os.environ, {"EASY_APPDATA": directory}):
                configured = configure_logging()
                configured.info("test log entry")
                for handler in configured.handlers:
                    handler.flush()

                log_file = Path(directory) / "logs" / "easy.log"
                self.assertTrue(log_file.exists())
                self.assertIn("test log entry", log_file.read_text(encoding="utf-8"))
                for handler in list(configured.handlers):
                    configured.removeHandler(handler)
                    handler.close()


if __name__ == "__main__":
    unittest.main()
