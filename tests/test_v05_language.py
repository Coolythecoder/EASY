import json
import tempfile
import unittest
from pathlib import Path

from easylang.compiler import compile_source_to_bytecode
from easylang.compiler_config import load_project_config
from easylang.errors import RuntimeError as EasyRuntimeError
from easylang.errors import TypeError as EasyTypeError
from easylang.input_actions import DEFAULT_INPUT_ACTIONS
from easylang.lexer import Lexer
from easylang.parser import Parser
from easylang.templates import create_project, template_names
from easylang.type_checker import check_ast


def parse(source, filename="test.easy"):
    return Parser(Lexer(source, filename).tokenize(), filename, source).parse()


def check(source, *, input_actions=None):
    return check_ast(parse(source), "test.easy", source, input_actions=input_actions)


def compile_to_bytecode(source, *, input_actions=None):
    program = parse(source)
    return compile_source_to_bytecode(source, "test.easy", input_actions=input_actions)


GAME_HEADER = """
game "Demo" {
    width = 800
    height = 600
}
"""


class V05LanguageTests(unittest.TestCase):
    def test_config_parses_input_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.easy").write_text("print(\"ok\")\n", encoding="utf-8")
            (root / "easyconfig.json").write_text(
                json.dumps(
                    {
                        "entry": "main.easy",
                        "input_actions": {"dash": ["left", "right"]},
                    }
                ),
                encoding="utf-8",
            )

            config = load_project_config(root)

        self.assertEqual(config.input_actions["dash"], ["left", "right"])
        self.assertIn("move_left", config.input_actions)

    def test_action_helpers_compile_to_bytecode(self):
        module = compile_to_bytecode(
            GAME_HEADER
            + """
fn update(dt: float) -> void {
    if action_down("move_right") {
    }
    if action_pressed("shoot") {
    }
    if action_released("pause") {
    }
}
""",
        )

        self.assertTrue(module.has_game)

    def test_unknown_input_action_has_suggestion(self):
        with self.assertRaises(EasyTypeError) as context:
            check(
                GAME_HEADER
                + """
fn update(dt: float) -> void {
    if action_down("move_rigth") {
    }
}
"""
            )

        self.assertIn("Unknown input action 'move_rigth'", str(context.exception))
        self.assertIn("Did you mean 'move_right'", str(context.exception))

    def test_animation_builtins_compile_to_bytecode(self):
        module = compile_to_bytecode(
            GAME_HEADER
            + """
let sheet: spritesheet = load_spritesheet(asset("player_sheet.png"), 32, 32)
let walk: animation = create_animation(sheet, 0, 4, 10, true)

fn update(dt: float) -> void {
    walk = update_animation(walk, dt)
}

fn draw() -> void {
    draw_animation_scaled(walk, 10, 20, 2)
}
"""
        )

        self.assertTrue(module.has_game)

    def test_animation_literal_validation(self):
        with self.assertRaises(EasyTypeError) as context:
            check(
                GAME_HEADER
                + """
let sheet: spritesheet = load_spritesheet(asset("player_sheet.png"), 32, 32)
let bad: animation = create_animation(sheet, 0, 0, 10, true)
"""
            )

        self.assertIn("frame_count must be greater than 0", str(context.exception))

    def test_save_helpers_compile_to_bytecode(self):
        module = compile_to_bytecode(
            """
let high: int = load_int("save/high.txt", 0)
save_int("save/high.txt", high)
"""
        )

        self.assertGreater(len(module.chunk.instructions), 0)

    def test_save_path_rejects_parent_escape(self):
        with self.assertRaises(EasyTypeError) as context:
            check('save_int("../score.txt", 1)\n')

        self.assertIn("Save paths must be relative", str(context.exception))

    def test_typo_diagnostics_for_names_types_and_fields(self):
        with self.assertRaises(EasyTypeError) as variable_error:
            check("let player: int = 1\nprint(playre)\n")
        self.assertIn("Did you mean 'player'", str(variable_error.exception))

        with self.assertRaises(EasyTypeError) as function_error:
            check('draw_textre("x")\n')
        self.assertIn("Did you mean", str(function_error.exception))

        with self.assertRaises(EasyTypeError) as type_error:
            check("let player: texure = null\n")
        self.assertIn("Did you mean 'texture'", str(type_error.exception))

        with self.assertRaises(EasyTypeError) as field_error:
            check(
                """
struct Player {
    health: int
}
let player: Player = Player { health = 10 }
print(player.heath)
"""
            )
        self.assertIn("Did you mean 'health'", str(field_error.exception))

    def test_templates_create_parse_typecheck_and_compile_bytecode(self):
        with tempfile.TemporaryDirectory() as directory:
            temp_root = Path(directory)
            for name in template_names():
                with self.subTest(template=name):
                    project = temp_root / f"{name.title()}Game"
                    create_project(project, template=name)
                    config = load_project_config(project)
                    source = config.entry.read_text(encoding="utf-8")
                    program = parse(source, str(config.entry))
                    check_ast(program, str(config.entry), source, input_actions=config.input_actions)
                    module = compile_source_to_bytecode(
                        source,
                        str(config.entry),
                        input_actions=config.input_actions,
                    )
                    self.assertTrue(module.has_game)

    def test_template_refuses_existing_folder_without_force(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "MyGame"
            project.mkdir()
            (project / "note.txt").write_text("existing", encoding="utf-8")

            with self.assertRaises(EasyRuntimeError):
                create_project(project)

            create_project(project, force=True)
            self.assertTrue((project / "main.easy").exists())

    def test_default_input_actions_are_available(self):
        self.assertIn("move_right", DEFAULT_INPUT_ACTIONS)
        self.assertIn("shoot", DEFAULT_INPUT_ACTIONS)


if __name__ == "__main__":
    unittest.main()
