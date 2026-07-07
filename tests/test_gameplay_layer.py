import unittest
from pathlib import Path

from easylang.compiler import compile_source_to_bytecode
from easylang.errors import TypeError as EasyTypeError
from easylang.interpreter import Interpreter
from easylang.lexer import Lexer
from easylang.parser import Parser
from easylang.type_checker import check_ast


def parse(source: str):
    return Parser(Lexer(source, "test.easy").tokenize(), "test.easy", source).parse()


def check(source: str):
    program = parse(source)
    return check_ast(program, "test.easy", source)


def run_script(source: str) -> list[str]:
    output: list[str] = []
    Interpreter("test.easy", source, output.append).interpret(parse(source))
    return output


class GameplayLayerTests(unittest.TestCase):
    def test_game_helpers_parse_typecheck_and_compile_to_bytecode(self):
        source = """
game "Helpers" {}

let camera: camera2d = create_camera2d(0, 0, 1)
let hit: bool = false

fn menu_update(dt: float) -> void {
    if point_in_rect(10, 10, 0, 0, 32, 32) {
        set_scene("play")
    }
}

fn menu_draw() -> void {
    clear("black")
}

fn play_update(dt: float) -> void {
    hit = rects_overlap(0, 0, 16, 16, 8, 8, 16, 16)
}

fn play_draw() -> void {
    begin_camera(camera)
    end_camera()
}
"""
        check(source)
        module = compile_source_to_bytecode(source, "test.easy")

        self.assertTrue(module.has_game)
        self.assertGreater(len(module.chunk.instructions), 0)

    def test_len_supports_arrays_and_strings_in_type_checker(self):
        source = """
struct Point {
    x: int
}

let points: array<Point> = []
print(len("abc"))
print(len(points))
"""

        check(source)

    def test_interpreter_runs_struct_arrays_and_for_loops_for_scripts(self):
        output = run_script(
            """
struct Point {
    x: int
}

let points = []
points.push(Point { x = 1 })
points.push(Point { x = 2 })

for point in points {
    point.x = point.x + 10
}

print(points[0].x)
print(len(points))
for i in range(0, 3) {
    print(i)
}
"""
        )

        self.assertEqual(output, ["11", "2", "0", "1", "2"])

    def test_type_checker_catches_gameplay_errors(self):
        cases = [
            (
                """
struct Player { x: int }
let p: Player = Player { x = 1 }
print(p.y)
""",
                "has no field 'y'",
            ),
            (
                """
let values: array<int> = [1, "two"]
""",
                "Array element expects int",
            ),
            (
                """
game "Scenes" {}
fn menu_update(dt: float) -> void { set_scene("missing") }
fn menu_draw() -> void {}
""",
                "Unknown scene 'missing'",
            ),
        ]
        for source, message in cases:
            with self.subTest(message=message):
                with self.assertRaises(EasyTypeError) as context:
                    check(source)
                self.assertIn(message, str(context.exception))

    def test_gameplay_examples_compile_to_bytecode(self):
        for name in [
            "player_collision.easy",
            "camera_demo.easy",
            "tilemap_demo.easy",
            "scene_demo.easy",
            "simple_shooter.easy",
        ]:
            with self.subTest(name=name):
                path = Path("examples") / name
                source = path.read_text(encoding="utf-8")
                module = compile_source_to_bytecode(source, str(path))
                self.assertTrue(module.has_game)


if __name__ == "__main__":
    unittest.main()
