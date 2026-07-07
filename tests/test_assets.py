import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from easylang.assets import asset_reference_for_path, scan_asset_folder, validate_asset_path
from easylang.compiler import compile_source_to_bytecode
from easylang.errors import TypeError as EasyTypeError
from easylang.lexer import Lexer
from easylang.main import doctor
from easylang.parser import Parser
from easylang.type_checker import check_ast


def parse(source: str):
    return Parser(Lexer(source, "test.easy").tokenize(), "test.easy", source).parse()


def check(source: str):
    return check_ast(parse(source), "test.easy", source)


class AssetSupportTests(unittest.TestCase):
    def test_asset_path_validation_rejects_traversal_and_absolute_paths(self):
        self.assertEqual(validate_asset_path("sprites/player.png"), "sprites/player.png")
        for bad_path in [
            "../secret.txt",
            "../../file.png",
            "/absolute/path/file.png",
            "C:/Windows/file.png",
            "C:\\Windows\\file.png",
        ]:
            with self.assertRaises(ValueError):
                validate_asset_path(bad_path)

    def test_texture_sound_music_and_font_type_checking(self):
        check(
            """
game "Assets" {}
let player: texture = load_texture(asset("player.png"))
let sheet: spritesheet = load_spritesheet(asset("player_sheet.png"), 32, 32)
let ui_font: font = load_font(asset("fonts/main.fnt"), 32)
let jump: sound = load_sound(asset("jump.wav"))
let bgm: music = load_music(asset("music/theme.wav"))

fn update(dt: float) -> void {
    update_music(bgm)
}

fn draw() -> void {
    draw_texture(player, 0, 0)
    draw_sprite_frame(sheet, 0, 0, 0)
    text_font(ui_font, "hello", 0, 0, 32, "white")
}
"""
        )

    def test_asset_type_errors_are_caught(self):
        cases = [
            ('game "Bad" {}\nlet bad: sound = load_texture(asset("player.png"))\n', "Cannot assign texture"),
            (
                'game "Bad" {}\nlet player: texture = load_texture(asset("player.png"))\nplay_sound(player)\n',
                "expects sound",
            ),
            (
                'game "Bad" {}\nlet jump: sound = load_sound(asset("jump.wav"))\ndraw_texture(jump, 0, 0)\n',
                "expects texture",
            ),
            ('game "Bad" {}\nlet tex: texture = null\n', "Cannot assign null"),
            ('game "Bad" {}\nload_texture(asset("player.txt"))\n', "does not support"),
            ('game "Bad" {}\nload_sound(asset("player.png"))\n', "does not support"),
            ('game "Bad" {}\nload_music(asset("player.png"))\n', "does not support"),
            ('game "Bad" {}\nload_font(asset("player.png"), 32)\n', "does not support"),
        ]
        for source, message in cases:
            with self.subTest(message=message):
                with self.assertRaises(EasyTypeError) as context:
                    check(source)
                self.assertIn(message, str(context.exception))

    def test_asset_game_program_compiles_to_bytecode(self):
        module = compile_source_to_bytecode(
            """
game "Sprites" {}
let player: texture = load_texture(asset("player.png"))
fn draw() -> void {
    draw_texture(player, 10, 20)
}
""",
            "test.easy",
        )

        self.assertTrue(module.has_game)

    def test_asset_folder_scanning_groups_supported_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in [
                "player.png",
                "player_sheet.png",
                "fonts/main.fnt",
                "jump.wav",
                "music/theme.wav",
                "notes.txt",
            ]:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("sample asset file", encoding="utf-8")

            scan = scan_asset_folder(root)

        self.assertEqual(scan.texture_count, 2)
        self.assertEqual(scan.font_count, 1)
        self.assertEqual(scan.sound_count, 1)
        self.assertEqual(scan.music_count, 1)
        self.assertEqual(scan.unsupported_count, 1)

    def test_gui_asset_helper_produces_asset_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            asset = root / "sprites" / "player.png"
            asset.parent.mkdir()
            asset.write_bytes(Path("assets/player.png").read_bytes())

            reference = asset_reference_for_path(root, asset)

        self.assertEqual(reference, 'asset("sprites/player.png")')

    def test_doctor_output_includes_asset_information(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").mkdir()
            (root / "assets" / "player.png").write_bytes(Path("assets/player.png").read_bytes())
            (root / "main.easy").write_text(
                'game "Doctor" {}\nlet player: texture = load_texture(asset("player.png"))\n',
                encoding="utf-8",
            )
            (root / "easyconfig.json").write_text(
                '{"entry": "main.easy", "assets": "assets", "build": "build", "output": "dist/game.easyc"}',
                encoding="utf-8",
            )

            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = doctor(root)

        self.assertEqual(result, 0)
        self.assertIn("Assets folder exists: yes", stdout.getvalue())
        self.assertIn("Supported texture files: 1", stdout.getvalue())
        self.assertIn("player.png: found", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
