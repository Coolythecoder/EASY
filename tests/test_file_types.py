import json
import tempfile
import unittest
from pathlib import Path

from easylang.bytecode import load_bytecode
from easylang.compiler import compile_source_to_bytecode
from easylang.file_associations import linux_desktop_entry, linux_mime_xml
from easylang.file_types import (
    BYTECODE_EXTENSION,
    BYTECODE_MAGIC,
    BYTECODE_MIME,
    SOURCE_EXTENSION,
    SOURCE_MIME,
    classify_easy_file,
    content_headers_for_path,
    is_bytecode_file,
    is_source_file,
    open_file_dialog_filters,
)
from easylang.static_server import EasyStaticRequestHandler
from easylang.errors import RuntimeError as EasyRuntimeError


class FileTypeTests(unittest.TestCase):
    def test_source_and_bytecode_extensions_are_recognised(self):
        self.assertTrue(is_source_file("game.easy"))
        self.assertTrue(is_bytecode_file("game.easyc"))
        self.assertEqual(classify_easy_file("game.easy"), "source")
        self.assertEqual(classify_easy_file("game.easyc"), "bytecode")
        self.assertIsNone(classify_easy_file("game.txt"))
        self.assertEqual(SOURCE_EXTENSION, ".easy")
        self.assertEqual(BYTECODE_EXTENSION, ".easyc")

    def test_file_picker_filters_include_source_bytecode_and_all_files(self):
        filters = open_file_dialog_filters()

        self.assertIn(("E@SY Source Files (*.easy)", "*.easy"), filters)
        self.assertIn(("E@SY Compiled Files (*.easyc)", "*.easyc"), filters)
        self.assertIn(("All Files (*)", "*.*"), filters)

    def test_static_headers_for_source_and_bytecode(self):
        source_headers = content_headers_for_path("/examples/hello.easy?view=1")
        bytecode_headers = content_headers_for_path("/examples/hello.easyc")

        self.assertEqual(source_headers["Content-Type"], SOURCE_MIME)
        self.assertEqual(source_headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(bytecode_headers["Content-Type"], BYTECODE_MIME)
        self.assertEqual(bytecode_headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(bytecode_headers["Content-Disposition"], "attachment")

    def test_static_handler_guess_type_uses_easylang_mime(self):
        self.assertEqual(EasyStaticRequestHandler.guess_type(None, "hello.easy"), SOURCE_MIME)
        self.assertEqual(EasyStaticRequestHandler.guess_type(None, "hello.easyc"), BYTECODE_MIME)

    def test_valid_easyc_magic_is_accepted(self):
        module = compile_source_to_bytecode('print("ok")\n', "ok.easy")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ok.easyc"
            from easylang.bytecode import save_bytecode

            save_bytecode(module, path)
            loaded = load_bytecode(path)

        self.assertEqual(loaded.chunk.instructions[-1].opcode.value, "HALT")

    def test_missing_wrong_and_malformed_magic_are_rejected(self):
        cases = [
            ({"version": "0.1", "constants": [], "instructions": []}, "magic"),
            ({"magic": "NOPE", "version": "0.1", "constants": [], "instructions": []}, "magic"),
            ({"magic": BYTECODE_MAGIC, "constants": [], "instructions": []}, "missing version"),
            ({"magic": BYTECODE_MAGIC, "version": "999", "constants": [], "instructions": []}, "Unsupported"),
            ({"magic": BYTECODE_MAGIC, "version": "0.1", "instructions": []}, "damaged or incomplete"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index, (payload, expected) in enumerate(cases):
                with self.subTest(expected=expected):
                    path = root / f"bad{index}.easyc"
                    path.write_text(json.dumps(payload), encoding="utf-8")

                    with self.assertRaises(EasyRuntimeError) as context:
                        load_bytecode(path)

                    self.assertIn(expected, str(context.exception))

    def test_malformed_easyc_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.easyc"
            path.write_text("{ nope", encoding="utf-8")

            with self.assertRaises(EasyRuntimeError) as context:
                load_bytecode(path)

        self.assertIn("malformed JSON", str(context.exception))

    def test_linux_association_metadata_mentions_both_mime_types(self):
        xml = linux_mime_xml()
        desktop = linux_desktop_entry()

        self.assertIn("text/vnd.easylang.source", xml)
        self.assertIn("application/vnd.easylang.bytecode+json", xml)
        self.assertIn("*.easy", xml)
        self.assertIn("*.easyc", xml)
        self.assertIn("MimeType=text/vnd.easylang.source;application/vnd.easylang.bytecode+json;", desktop)

    def test_iana_style_media_type_spec_documents_current_file_types(self):
        spec = Path("docs/iana-media-type-registration.md").read_text(encoding="utf-8")

        self.assertIn("E@SY Media Type Registration Specification", spec)
        self.assertIn("text/vnd.easylang.source; charset=utf-8", spec)
        self.assertIn("application/vnd.easylang.bytecode+json", spec)
        self.assertIn('"EASYBC"', spec)
        self.assertIn("IANA-style registration format", spec)


if __name__ == "__main__":
    unittest.main()
