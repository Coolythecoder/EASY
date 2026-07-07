import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from easylang.bytecode import load_bytecode, save_bytecode
from easylang.compiler import compile_source_to_bytecode
from easylang.disassembler import disassemble_module
from easylang.errors import RuntimeError as EasyRuntimeError
from easylang.interpreter import Interpreter
from easylang.importer import parse_source_with_imports
from easylang.vm import BytecodeVM


def run_interpreter(source: str) -> list[str]:
    output: list[str] = []
    program = parse_source_with_imports(source, "test.easy")
    Interpreter("test.easy", source, output.append).interpret(program)
    return output


def run_vm(source: str) -> list[str]:
    output: list[str] = []
    module = compile_source_to_bytecode(source, "test.easy")
    BytecodeVM(output=output.append).run(module)
    return output


class BytecodeTests(unittest.TestCase):
    def test_vm_output_matches_interpreter_for_script_features(self):
        source = """
let total: int = 0
for i in range(0, 5) {
    if i == 3 {
        continue
    }
    total = total + i
}

fn add(a: int, b: int) -> int {
    return a + b
}

print(add(total, 10))
"""

        self.assertEqual(run_vm(source), run_interpreter(source))
        self.assertEqual(run_vm(source), ["17"])

    def test_arrays_structs_and_methods_run_on_vm(self):
        source = """
struct Point { x: int }
let points: array<Point> = []
points.push(Point { x = 1 })
points[0].x = points[0].x + 2
print(points[0].x)
print(points.count)
print(points.is_empty())
"""

        self.assertEqual(run_vm(source), ["3", "1", "false"])

    def test_bytecode_serializes_and_loads(self):
        module = compile_source_to_bytecode('print("saved")\n', "saved.easy")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "saved.easyc"
            save_bytecode(module, path)
            loaded = load_bytecode(path)
            output: list[str] = []
            BytecodeVM(output=output.append).run(loaded)

        self.assertEqual(output, ["saved"])

    def test_invalid_bytecode_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.easyc"
            path.write_text(json.dumps({"magic": "NOPE", "version": "0.1"}), encoding="utf-8")

            with self.assertRaises(EasyRuntimeError) as context:
                load_bytecode(path)

        self.assertIn("magic", str(context.exception))

    def test_disassembly_is_readable(self):
        module = compile_source_to_bytecode('print("hi")\n', "hi.easy")
        output = io.StringIO()

        disassemble_module(module, output)

        text = output.getvalue()
        self.assertIn("E@SY bytecode", text)
        self.assertIn("LOAD_CONST", text)
        self.assertIn("'hi'", text)

    def test_game_program_runs_in_headless_runtime(self):
        module = compile_source_to_bytecode(
            """
game "Demo" {
    width = 320
    height = 240
    title = "Headless Demo"
    fps = 30
}

let frames: int = 0

fn update(dt: float) -> void {
    frames = frames + 1
}

fn draw() -> void {
    clear("black")
    rect(frames, 10, 20, 20, "red")
}
""",
            "game.easy",
        )
        vm = BytecodeVM(game_runtime_options={"headless": True, "max_frames": 3})

        vm.run(module)

        self.assertEqual(vm.globals.get("frames"), 3)
        self.assertIsNotNone(vm.game_runtime)
        self.assertIn(("clear", ("black",)), vm.game_runtime.draw_log)
        self.assertEqual(module.game["width"], 320)
        self.assertEqual(module.game["title"], "Headless Demo")

    def test_game_runtime_can_be_disabled(self):
        module = compile_source_to_bytecode('game "Demo" {}\n', "game.easy")

        with self.assertRaises(EasyRuntimeError) as context:
            BytecodeVM(allow_game_programs=False).run(module)

        self.assertIn("game runtime is disabled", str(context.exception))


if __name__ == "__main__":
    unittest.main()
