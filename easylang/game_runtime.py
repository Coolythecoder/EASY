from __future__ import annotations

import csv
import struct
import time
import wave
import zlib
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from .bytecode import BytecodeModule
from .input_actions import normalize_input_actions
from .stdlib import BuiltinFunction

if TYPE_CHECKING:
    from .vm import BytecodeVM


DEFAULT_WIDTH = 800
DEFAULT_HEIGHT = 600
DEFAULT_FPS = 60

COLORS = {
    "black": "black",
    "white": "white",
    "red": "red",
    "green": "green",
    "blue": "blue",
    "yellow": "yellow",
    "purple": "purple",
    "orange": "orange",
}

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class GameSettings:
    name: str = "E@SY Game"
    title: str = "E@SY Game"
    width: int = DEFAULT_WIDTH
    height: int = DEFAULT_HEIGHT
    fps: int = DEFAULT_FPS


@dataclass(frozen=True)
class TextureAsset:
    path: str
    width: int | None = None
    height: int | None = None


@dataclass(frozen=True)
class SpriteSheetAsset:
    path: str
    frame_width: int
    frame_height: int
    image_width: int | None = None
    image_height: int | None = None


@dataclass(frozen=True)
class FontAsset:
    path: str
    size: int


@dataclass(frozen=True)
class SoundAsset:
    path: str


@dataclass(frozen=True)
class MusicAsset:
    path: str


@dataclass(frozen=True)
class TilemapAsset:
    path: str
    tile_width: int
    tile_height: int
    rows: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class Camera2D:
    x: float
    y: float
    zoom: float


@dataclass(frozen=True)
class AnimationState:
    sheet: SpriteSheetAsset
    start_frame: int
    frame_count: int
    fps: float
    loop: bool
    elapsed: float = 0.0
    current_frame: int = 0
    done: bool = False


class GameRuntime:
    """Small Tkinter-backed runtime for E@SY bytecode game programs."""

    def __init__(
        self,
        module: BytecodeModule,
        *,
        bytecode_path: Path | None = None,
        input_actions: dict[str, list[str]] | None = None,
        output: Callable[[str], None] | None = None,
        headless: bool = False,
        max_frames: int | None = None,
    ) -> None:
        self.module = module
        self.settings = settings_from_module(module)
        self.bytecode_path = bytecode_path
        self.input_actions = normalize_input_actions(input_actions or module.input_actions)
        self.output = output or print
        self.headless = headless
        self.max_frames = max_frames
        self.current_dt = 1.0 / max(self.settings.fps, 1)
        self.current_scene_name = ""
        self.key_down_names: set[str] = set()
        self.key_pressed_names: set[str] = set()
        self.key_released_names: set[str] = set()
        self.mouse_down_names: set[str] = set()
        self.mouse_pressed_names: set[str] = set()
        self.mouse_released_names: set[str] = set()
        self.mouse_position = (0.0, 0.0)
        self.camera: Camera2D | None = None
        self.root = None
        self.canvas = None
        self._tk_images: dict[object, object] = {}
        self.draw_log: list[tuple[str, tuple[object, ...]]] = []
        self.error: BaseException | None = None

    def make_builtins(self) -> dict[str, BuiltinFunction]:
        return {
            "clear": BuiltinFunction("clear", 1, self.clear),
            "rect": BuiltinFunction("rect", 5, self.rect),
            "circle": BuiltinFunction("circle", 4, self.circle),
            "line": BuiltinFunction("line", 5, self.line),
            "text": BuiltinFunction("text", 5, self.text),
            "text_font": BuiltinFunction("text_font", 6, self.text_font),
            "measure_text": BuiltinFunction("measure_text", 2, self.measure_text),
            "key_down": BuiltinFunction("key_down", 1, self.key_down),
            "key_pressed": BuiltinFunction("key_pressed", 1, self.key_pressed),
            "action_down": BuiltinFunction("action_down", 1, self.action_down),
            "action_pressed": BuiltinFunction("action_pressed", 1, self.action_pressed),
            "action_released": BuiltinFunction("action_released", 1, self.action_released),
            "mouse_x": BuiltinFunction("mouse_x", 0, self.mouse_x),
            "mouse_y": BuiltinFunction("mouse_y", 0, self.mouse_y),
            "mouse_down": BuiltinFunction("mouse_down", 1, self.mouse_down),
            "dt": BuiltinFunction("dt", 0, self.dt),
            "rects_overlap": BuiltinFunction("rects_overlap", 8, self.rects_overlap),
            "point_in_rect": BuiltinFunction("point_in_rect", 6, self.point_in_rect),
            "create_camera2d": BuiltinFunction("create_camera2d", 3, self.create_camera2d),
            "begin_camera": BuiltinFunction("begin_camera", 1, self.begin_camera),
            "end_camera": BuiltinFunction("end_camera", 0, self.end_camera),
            "load_tilemap": BuiltinFunction("load_tilemap", 3, self.load_tilemap),
            "draw_tilemap": BuiltinFunction("draw_tilemap", 4, self.draw_tilemap),
            "create_animation": BuiltinFunction("create_animation", 5, self.create_animation),
            "update_animation": BuiltinFunction("update_animation", 2, self.update_animation),
            "draw_animation": BuiltinFunction("draw_animation", 3, self.draw_animation),
            "draw_animation_scaled": BuiltinFunction("draw_animation_scaled", 4, self.draw_animation_scaled),
            "animation_frame": BuiltinFunction("animation_frame", 1, self.animation_frame),
            "animation_done": BuiltinFunction("animation_done", 1, self.animation_done),
            "reset_animation": BuiltinFunction("reset_animation", 1, self.reset_animation),
            "set_scene": BuiltinFunction("set_scene", 1, self.set_scene),
            "current_scene": BuiltinFunction("current_scene", 0, self.current_scene),
            "load_sound": BuiltinFunction("load_sound", 1, self.load_sound),
            "play_sound": BuiltinFunction("play_sound", 1, self.noop),
            "stop_sound": BuiltinFunction("stop_sound", 1, self.noop),
            "set_sound_volume": BuiltinFunction("set_sound_volume", 2, self.noop),
            "load_music": BuiltinFunction("load_music", 1, self.load_music),
            "play_music": BuiltinFunction("play_music", 1, self.noop),
            "pause_music": BuiltinFunction("pause_music", 1, self.noop),
            "resume_music": BuiltinFunction("resume_music", 1, self.noop),
            "stop_music": BuiltinFunction("stop_music", 1, self.noop),
            "update_music": BuiltinFunction("update_music", 1, self.noop),
            "set_music_volume": BuiltinFunction("set_music_volume", 2, self.noop),
            "load_texture": BuiltinFunction("load_texture", 1, self.load_texture),
            "draw_texture": BuiltinFunction("draw_texture", 3, self.draw_texture),
            "draw_texture_scaled": BuiltinFunction("draw_texture_scaled", 4, self.draw_texture_scaled),
            "draw_texture_region": BuiltinFunction("draw_texture_region", 7, self.draw_texture_region),
            "load_spritesheet": BuiltinFunction("load_spritesheet", 3, self.load_spritesheet),
            "draw_sprite_frame": BuiltinFunction("draw_sprite_frame", 4, self.draw_sprite_frame),
            "draw_sprite_frame_scaled": BuiltinFunction("draw_sprite_frame_scaled", 5, self.draw_sprite_frame_scaled),
            "load_font": BuiltinFunction("load_font", 2, self.load_font),
        }

    def run(self, vm: BytecodeVM) -> None:
        if self.headless:
            vm.call_function_if_defined("init", [])
            self.choose_initial_scene(vm)
            self.run_headless(vm)
            return None
        self.run_windowed(vm)
        return None

    def run_headless(self, vm: BytecodeVM) -> None:
        frames = self.max_frames if self.max_frames is not None else 1
        for _ in range(max(0, frames)):
            self.call_update(vm)
            self.call_draw(vm)
            self.finish_frame()

    def run_windowed(self, vm: BytecodeVM) -> None:
        import tkinter as tk

        self.root = tk.Tk()
        self.root.title(self.settings.title)
        self.root.resizable(False, False)
        self.canvas = tk.Canvas(
            self.root,
            width=self.settings.width,
            height=self.settings.height,
            highlightthickness=0,
            bg="black",
        )
        self.canvas.pack()
        self.bind_events()
        vm.call_function_if_defined("init", [])
        self.choose_initial_scene(vm)

        frame_delay_ms = max(1, int(1000 / max(self.settings.fps, 1)))
        last_time = time.perf_counter()

        def tick() -> None:
            nonlocal last_time
            try:
                now = time.perf_counter()
                self.current_dt = min(now - last_time, 0.25)
                last_time = now
                self.call_update(vm)
                self.call_draw(vm)
                self.finish_frame()
            except BaseException as error:
                self.error = error
                if self.root is not None:
                    self.root.destroy()
                return
            if self.root is not None:
                self.root.after(frame_delay_ms, tick)

        self.root.after(0, tick)
        self.root.mainloop()
        if self.error is not None:
            raise self.error

    def bind_events(self) -> None:
        if self.root is None or self.canvas is None:
            return
        self.root.bind("<KeyPress>", self.on_key_press)
        self.root.bind("<KeyRelease>", self.on_key_release)
        self.canvas.bind("<Motion>", self.on_mouse_motion)
        self.canvas.bind("<ButtonPress>", self.on_mouse_press)
        self.canvas.bind("<ButtonRelease>", self.on_mouse_release)
        self.canvas.focus_set()
        self.root.focus_set()

    def on_key_press(self, event: object) -> None:
        name = normalize_key_name(getattr(event, "keysym", ""))
        if name and name not in self.key_down_names:
            self.key_pressed_names.add(name)
        if name:
            self.key_down_names.add(name)

    def on_key_release(self, event: object) -> None:
        name = normalize_key_name(getattr(event, "keysym", ""))
        if name:
            self.key_down_names.discard(name)
            self.key_released_names.add(name)

    def on_mouse_motion(self, event: object) -> None:
        self.mouse_position = (float(getattr(event, "x", 0)), float(getattr(event, "y", 0)))

    def on_mouse_press(self, event: object) -> None:
        name = mouse_button_name(int(getattr(event, "num", 0)))
        if name and name not in self.mouse_down_names:
            self.mouse_pressed_names.add(name)
        if name:
            self.mouse_down_names.add(name)

    def on_mouse_release(self, event: object) -> None:
        name = mouse_button_name(int(getattr(event, "num", 0)))
        if name:
            self.mouse_down_names.discard(name)
            self.mouse_released_names.add(name)

    def call_update(self, vm: BytecodeVM) -> None:
        name = self.scene_function_name(vm, "update")
        if name is not None:
            vm.call_function_by_name(name, [self.current_dt])

    def call_draw(self, vm: BytecodeVM) -> None:
        name = self.scene_function_name(vm, "draw")
        if name is not None:
            vm.call_function_by_name(name, [])

    def scene_function_name(self, vm: BytecodeVM, suffix: str) -> str | None:
        if self.current_scene_name:
            candidate = f"{self.current_scene_name}_{suffix}"
            if vm.has_function(candidate):
                return candidate
        if vm.has_function(suffix):
            return suffix
        return None

    def choose_initial_scene(self, vm: BytecodeVM) -> None:
        if self.current_scene_name or vm.has_function("update") or vm.has_function("draw"):
            return
        scenes = vm.scene_names()
        if "menu" in scenes:
            self.current_scene_name = "menu"
        elif scenes:
            self.current_scene_name = scenes[0]

    def finish_frame(self) -> None:
        self.key_pressed_names.clear()
        self.key_released_names.clear()
        self.mouse_pressed_names.clear()
        self.mouse_released_names.clear()

    def clear(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        color = self.color(vm, args[0], node)
        self.draw_log.append(("clear", (color,)))
        if self.canvas is not None:
            self.canvas.delete("all")
            self.canvas.configure(bg=color)
        return None

    def rect(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        x, y, width, height = [self.number(vm, value, node) for value in args[:4]]
        color = self.color(vm, args[4], node)
        x, y = self.transform(x, y)
        width, height = self.scale_size(width, height)
        self.draw_log.append(("rect", (x, y, width, height, color)))
        if self.canvas is not None:
            self.canvas.create_rectangle(x, y, x + width, y + height, fill=color, outline=color)
        return None

    def circle(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        x, y, radius = [self.number(vm, value, node) for value in args[:3]]
        color = self.color(vm, args[3], node)
        x, y = self.transform(x, y)
        radius *= self.zoom
        self.draw_log.append(("circle", (x, y, radius, color)))
        if self.canvas is not None:
            self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius, fill=color, outline=color)
        return None

    def line(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        x1, y1, x2, y2 = [self.number(vm, value, node) for value in args[:4]]
        color = self.color(vm, args[4], node)
        x1, y1 = self.transform(x1, y1)
        x2, y2 = self.transform(x2, y2)
        self.draw_log.append(("line", (x1, y1, x2, y2, color)))
        if self.canvas is not None:
            self.canvas.create_line(x1, y1, x2, y2, fill=color, width=max(1, int(self.zoom)))
        return None

    def text(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        value = vm.stringify(args[0])
        x = self.number(vm, args[1], node)
        y = self.number(vm, args[2], node)
        size = self.integer(vm, args[3], node)
        color = self.color(vm, args[4], node)
        self.draw_text(value, x, y, size, color)
        return None

    def text_font(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        _font = self.font(vm, args[0], node)
        value = self.string(vm, args[1], node)
        x = self.number(vm, args[2], node)
        y = self.number(vm, args[3], node)
        size = self.number(vm, args[4], node)
        color = self.color(vm, args[5], node)
        self.draw_text(value, x, y, int(size), color)
        return None

    def draw_text(self, value: str, x: float, y: float, size: int, color: str) -> None:
        x, y = self.transform(x, y)
        scaled_size = max(1, int(size * self.zoom))
        self.draw_log.append(("text", (value, x, y, scaled_size, color)))
        if self.canvas is not None:
            self.canvas.create_text(
                x,
                y,
                text=value,
                fill=color,
                anchor="nw",
                font=("Segoe UI", scaled_size),
            )

    def measure_text(self, vm: BytecodeVM, args: list[object], node: object) -> int:
        text = self.string(vm, args[0], node)
        size = self.integer(vm, args[1], node)
        return int(len(text) * size * 0.6)

    def key_down(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        return normalize_key_name(self.string(vm, args[0], node)) in self.key_down_names

    def key_pressed(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        return normalize_key_name(self.string(vm, args[0], node)) in self.key_pressed_names

    def action_down(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        return any(key in self.key_down_names for key in self.action_keys(vm, args[0], node))

    def action_pressed(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        return any(key in self.key_pressed_names for key in self.action_keys(vm, args[0], node))

    def action_released(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        return any(key in self.key_released_names for key in self.action_keys(vm, args[0], node))

    def mouse_x(self, _vm: BytecodeVM, _args: list[object], _node: object) -> float:
        return self.mouse_position[0]

    def mouse_y(self, _vm: BytecodeVM, _args: list[object], _node: object) -> float:
        return self.mouse_position[1]

    def mouse_down(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        return normalize_key_name(self.string(vm, args[0], node)) in self.mouse_down_names

    def dt(self, _vm: BytecodeVM, _args: list[object], _node: object) -> float:
        return self.current_dt

    def rects_overlap(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        ax, ay, aw, ah, bx, by, bw, bh = [self.number(vm, value, node) for value in args]
        return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by

    def point_in_rect(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        px, py, x, y, width, height = [self.number(vm, value, node) for value in args]
        return x <= px <= x + width and y <= py <= y + height

    def create_camera2d(self, vm: BytecodeVM, args: list[object], node: object) -> Camera2D:
        x, y, zoom = [self.number(vm, value, node) for value in args]
        if zoom <= 0:
            vm.type_error(node, "create_camera2d(x, y, zoom) expects zoom to be greater than 0.")
        return Camera2D(x, y, zoom)

    def begin_camera(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        self.camera = self.camera_value(vm, args[0], node)
        return None

    def end_camera(self, _vm: BytecodeVM, _args: list[object], _node: object) -> None:
        self.camera = None
        return None

    def load_tilemap(self, vm: BytecodeVM, args: list[object], node: object) -> TilemapAsset:
        path = self.string(vm, args[0], node)
        tile_width = self.integer(vm, args[1], node)
        tile_height = self.integer(vm, args[2], node)
        if tile_width <= 0 or tile_height <= 0:
            vm.type_error(node, "Tilemap tile width and height must be greater than 0.")
        rows: list[tuple[str, ...]] = []
        file_path = self.resolve_required_asset(vm, node, path, "tilemap")
        with file_path.open("r", encoding="utf-8", newline="") as handle:
            rows = [tuple(cell.strip() for cell in row) for row in csv.reader(handle)]
        return TilemapAsset(path, tile_width, tile_height, tuple(rows))

    def draw_tilemap(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        tilemap = self.tilemap(vm, args[0], node)
        sheet = self.spritesheet(vm, args[1], node)
        x = self.number(vm, args[2], node)
        y = self.number(vm, args[3], node)
        for row_index, row in enumerate(tilemap.rows):
            for column_index, cell in enumerate(row):
                if not cell or cell == "0":
                    continue
                try:
                    frame = int(cell)
                except ValueError:
                    vm.type_error(node, f"Tilemap cell {cell!r} is not a valid sprite frame index.")
                self.draw_sprite(
                    vm,
                    node,
                    sheet,
                    frame,
                    x + column_index * tilemap.tile_width,
                    y + row_index * tilemap.tile_height,
                    1,
                )
        return None

    def create_animation(self, vm: BytecodeVM, args: list[object], node: object) -> AnimationState:
        sheet = self.spritesheet(vm, args[0], node)
        start_frame = self.integer(vm, args[1], node)
        frame_count = self.integer(vm, args[2], node)
        fps = self.number(vm, args[3], node)
        loop = self.boolean(vm, args[4], node)
        return AnimationState(sheet, start_frame, frame_count, fps, loop)

    def update_animation(self, vm: BytecodeVM, args: list[object], node: object) -> AnimationState:
        animation = self.animation(vm, args[0], node)
        dt = self.number(vm, args[1], node)
        if animation.done:
            return animation
        elapsed = animation.elapsed + dt
        frame_offset = int(elapsed * animation.fps)
        done = False
        if frame_offset >= animation.frame_count:
            if animation.loop:
                frame_offset %= animation.frame_count
            else:
                frame_offset = animation.frame_count - 1
                done = True
        return replace(
            animation,
            elapsed=elapsed,
            current_frame=animation.start_frame + frame_offset,
            done=done,
        )

    def draw_animation(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        animation = self.animation(vm, args[0], node)
        x = self.number(vm, args[1], node)
        y = self.number(vm, args[2], node)
        self.draw_sprite(vm, node, animation.sheet, animation.current_frame, x, y, 1)
        return None

    def draw_animation_scaled(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        animation = self.animation(vm, args[0], node)
        x = self.number(vm, args[1], node)
        y = self.number(vm, args[2], node)
        scale = self.number(vm, args[3], node)
        if scale <= 0:
            vm.type_error(node, "Scale must be greater than 0.")
        self.draw_sprite(vm, node, animation.sheet, animation.current_frame, x, y, scale)
        return None

    def animation_frame(self, vm: BytecodeVM, args: list[object], node: object) -> int:
        return self.animation(vm, args[0], node).current_frame

    def animation_done(self, vm: BytecodeVM, args: list[object], node: object) -> bool:
        return self.animation(vm, args[0], node).done

    def reset_animation(self, vm: BytecodeVM, args: list[object], node: object) -> AnimationState:
        animation = self.animation(vm, args[0], node)
        return replace(animation, elapsed=0.0, current_frame=animation.start_frame, done=False)

    def set_scene(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        name = self.string(vm, args[0], node)
        self.current_scene_name = name
        return None

    def current_scene(self, _vm: BytecodeVM, _args: list[object], _node: object) -> str:
        return self.current_scene_name

    def load_sound(self, vm: BytecodeVM, args: list[object], node: object) -> SoundAsset:
        path = self.string(vm, args[0], node)
        file_path = self.resolve_required_asset(vm, node, path, "sound")
        self.validate_audio_asset(vm, node, file_path, path, "sound")
        return SoundAsset(path)

    def load_music(self, vm: BytecodeVM, args: list[object], node: object) -> MusicAsset:
        path = self.string(vm, args[0], node)
        file_path = self.resolve_required_asset(vm, node, path, "music")
        self.validate_audio_asset(vm, node, file_path, path, "music")
        return MusicAsset(path)

    def noop(self, _vm: BytecodeVM, _args: list[object], _node: object) -> None:
        return None

    def load_texture(self, vm: BytecodeVM, args: list[object], node: object) -> TextureAsset:
        path = self.string(vm, args[0], node)
        file_path = self.resolve_required_asset(vm, node, path, "texture")
        width, height = self.required_png_dimensions(vm, node, file_path, path, "texture")
        return TextureAsset(path, width, height)

    def draw_texture(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        texture = self.texture(vm, args[0], node)
        x = self.number(vm, args[1], node)
        y = self.number(vm, args[2], node)
        self.draw_texture_asset(vm, node, texture, x, y, 1)
        return None

    def draw_texture_scaled(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        texture = self.texture(vm, args[0], node)
        x = self.number(vm, args[1], node)
        y = self.number(vm, args[2], node)
        scale = self.number(vm, args[3], node)
        if scale <= 0:
            vm.type_error(node, "Scale must be greater than 0.")
        self.draw_texture_asset(vm, node, texture, x, y, scale)
        return None

    def draw_texture_region(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        texture = self.texture(vm, args[0], node)
        _sx = self.number(vm, args[1], node)
        _sy = self.number(vm, args[2], node)
        width = self.number(vm, args[3], node)
        height = self.number(vm, args[4], node)
        x = self.number(vm, args[5], node)
        y = self.number(vm, args[6], node)
        if width <= 0 or height <= 0:
            vm.type_error(node, "Texture region width and height must be greater than 0.")
        if _sx < 0 or _sy < 0:
            vm.type_error(node, "Texture region source x and y must be >= 0.")
        if texture.width is not None and texture.height is not None:
            if _sx + width > texture.width or _sy + height > texture.height:
                vm.type_error(node, "Texture region is outside the loaded image.")
        self.draw_texture_region_asset(vm, node, texture, _sx, _sy, width, height, x, y)
        return None

    def load_spritesheet(self, vm: BytecodeVM, args: list[object], node: object) -> SpriteSheetAsset:
        path = self.string(vm, args[0], node)
        frame_width = self.integer(vm, args[1], node)
        frame_height = self.integer(vm, args[2], node)
        if frame_width <= 0:
            vm.type_error(node, "Spritesheet frame width must be greater than 0.")
        if frame_height <= 0:
            vm.type_error(node, "Spritesheet frame height must be greater than 0.")
        file_path = self.resolve_required_asset(vm, node, path, "spritesheet")
        image_width, image_height = self.required_png_dimensions(vm, node, file_path, path, "spritesheet")
        try:
            sprite_frame_rect(image_width, image_height, frame_width, frame_height, 0)
        except ValueError as error:
            vm.type_error(node, str(error))
        return SpriteSheetAsset(path, frame_width, frame_height, image_width, image_height)

    def draw_sprite_frame(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        sheet = self.spritesheet(vm, args[0], node)
        frame = self.integer(vm, args[1], node)
        x = self.number(vm, args[2], node)
        y = self.number(vm, args[3], node)
        self.draw_sprite(vm, node, sheet, frame, x, y, 1)
        return None

    def draw_sprite_frame_scaled(self, vm: BytecodeVM, args: list[object], node: object) -> None:
        sheet = self.spritesheet(vm, args[0], node)
        frame = self.integer(vm, args[1], node)
        x = self.number(vm, args[2], node)
        y = self.number(vm, args[3], node)
        scale = self.number(vm, args[4], node)
        if scale <= 0:
            vm.type_error(node, "Scale must be greater than 0.")
        self.draw_sprite(vm, node, sheet, frame, x, y, scale)
        return None

    def load_font(self, vm: BytecodeVM, args: list[object], node: object) -> FontAsset:
        path = self.string(vm, args[0], node)
        size = self.integer(vm, args[1], node)
        file_path = self.resolve_required_asset(vm, node, path, "font")
        self.validate_font_asset(vm, node, file_path, path)
        return FontAsset(path, size)

    def draw_texture_asset(
        self,
        vm: BytecodeVM,
        node: object,
        texture: TextureAsset,
        x: float,
        y: float,
        scale: float,
    ) -> None:
        self.draw_log.append(("texture", (texture.path, x, y, scale)))
        if self.canvas is None:
            return
        image = self.texture_image(texture.path, scale)
        if image is None:
            self.asset_error(vm, node, f"Could not render texture asset: {texture.path}")
        x, y = self.transform(x, y)
        self.canvas.create_image(x, y, image=image, anchor="nw")

    def draw_texture_region_asset(
        self,
        vm: BytecodeVM,
        node: object,
        texture: TextureAsset,
        source_x: float,
        source_y: float,
        width: float,
        height: float,
        x: float,
        y: float,
    ) -> None:
        self.draw_log.append(("texture_region", (texture.path, source_x, source_y, width, height, x, y)))
        if self.canvas is None:
            return
        image = self.texture_region_image(texture.path, source_x, source_y, width, height, 1)
        if image is None:
            self.asset_error(vm, node, f"Could not render texture region from asset: {texture.path}")
        x, y = self.transform(x, y)
        self.canvas.create_image(x, y, image=image, anchor="nw")

    def draw_sprite(
        self,
        vm: BytecodeVM,
        node: object,
        sheet: SpriteSheetAsset,
        frame: int,
        x: float,
        y: float,
        scale: float,
    ) -> None:
        if sheet.frame_width <= 0:
            vm.type_error(node, "Spritesheet frame width must be greater than 0.")
        if sheet.frame_height <= 0:
            vm.type_error(node, "Spritesheet frame height must be greater than 0.")
        if frame < 0:
            vm.type_error(node, "Sprite frame index must be >= 0.")
        if scale <= 0:
            vm.type_error(node, "Scale must be greater than 0.")
        self.draw_log.append(("sprite", (sheet.path, frame, x, y, scale)))
        if sheet.image_width is not None and sheet.image_height is not None:
            try:
                sprite_frame_rect(sheet.image_width, sheet.image_height, sheet.frame_width, sheet.frame_height, frame)
            except ValueError as error:
                vm.type_error(node, str(error))
        if self.canvas is None:
            return
        image = self.sprite_image(vm, node, sheet, frame, scale)
        if image is None:
            self.asset_error(vm, node, f"Could not render spritesheet asset: {sheet.path}")
        x, y = self.transform(x, y)
        self.canvas.create_image(x, y, image=image, anchor="nw")

    def tk_image(self, path: str) -> object | None:
        if self.canvas is None:
            return None
        cache_key = ("image", path)
        if cache_key in self._tk_images:
            return self._tk_images[cache_key]
        file_path = self.resolve_asset_path(path)
        if file_path is None or not file_path.exists():
            return None
        try:
            import tkinter as tk

            image = tk.PhotoImage(file=str(file_path))
        except Exception:
            return None
        self._tk_images[cache_key] = image
        return image

    def texture_image(self, path: str, scale: float) -> object | None:
        image = self.tk_image(path)
        return self.scaled_image(image, scale, ("texture", path)) if image is not None else None

    def texture_region_image(
        self,
        path: str,
        source_x: float,
        source_y: float,
        width: float,
        height: float,
        scale: float,
    ) -> object | None:
        image = self.tk_image(path)
        if image is None:
            return None
        region = self.crop_image(
            image,
            int(source_x),
            int(source_y),
            max(1, int(width)),
            max(1, int(height)),
            ("texture-region", path, int(source_x), int(source_y), max(1, int(width)), max(1, int(height))),
        )
        return self.scaled_image(region, scale, ("texture-region-scaled", path, source_x, source_y, width, height))

    def sprite_image(
        self,
        vm: BytecodeVM,
        node: object,
        sheet: SpriteSheetAsset,
        frame: int,
        scale: float,
    ) -> object | None:
        image = self.tk_image(sheet.path)
        if image is None:
            return None
        image_width, image_height = self.image_dimensions(image, fallback=(sheet.frame_width, sheet.frame_height))
        try:
            source_x, source_y, width, height = sprite_frame_rect(
                image_width,
                image_height,
                sheet.frame_width,
                sheet.frame_height,
                frame,
            )
        except ValueError as error:
            vm.type_error(node, str(error))
        region = self.crop_image(
            image,
            source_x,
            source_y,
            width,
            height,
            ("sprite-region", sheet.path, sheet.frame_width, sheet.frame_height, frame),
        )
        return self.scaled_image(
            region,
            scale,
            ("sprite-scaled", sheet.path, sheet.frame_width, sheet.frame_height, frame),
        )

    def crop_image(
        self,
        image: object,
        source_x: int,
        source_y: int,
        width: int,
        height: int,
        cache_key: object,
    ) -> object:
        if cache_key in self._tk_images:
            return self._tk_images[cache_key]
        try:
            import tkinter as tk

            cropped = tk.PhotoImage(width=width, height=height)
            cropped.tk.call(
                cropped,
                "copy",
                image,
                "-from",
                source_x,
                source_y,
                source_x + width,
                source_y + height,
                "-to",
                0,
                0,
            )
        except Exception:
            return image
        self._tk_images[cache_key] = cropped
        return cropped

    def scaled_image(self, image: object, scale: float, cache_key: object) -> object:
        if scale <= 0:
            return image
        fraction = scale_fraction(scale)
        full_key = ("scaled", cache_key, fraction.numerator, fraction.denominator)
        if full_key in self._tk_images:
            return self._tk_images[full_key]
        if fraction.numerator == 1 and fraction.denominator == 1:
            return image
        try:
            scaled = image
            if fraction.numerator != 1:
                scaled = scaled.zoom(fraction.numerator, fraction.numerator)
            if fraction.denominator != 1:
                scaled = scaled.subsample(fraction.denominator, fraction.denominator)
        except Exception:
            return image
        self._tk_images[full_key] = scaled
        return scaled

    def image_dimensions(self, image: object | None, *, fallback: tuple[float, float]) -> tuple[float, float]:
        if image is None:
            return fallback
        width = getattr(image, "width", None)
        height = getattr(image, "height", None)
        try:
            return float(width()), float(height())
        except Exception:
            return fallback

    def resolve_asset_path(self, path: str) -> Path | None:
        candidates = [Path(path)]
        if self.bytecode_path is not None:
            candidates.append(self.bytecode_path.parent / path)
        source_path = Path(self.module.filename)
        if not source_path.is_absolute() and self.bytecode_path is not None:
            source_path = self.bytecode_path.parent / source_path
        candidates.append(source_path.parent / path)
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return candidates[1] if len(candidates) > 1 else candidates[0]

    def resolve_required_asset(self, vm: BytecodeVM, node: object, path: str, kind: str) -> Path:
        file_path = self.resolve_asset_path(path)
        if file_path is None or not file_path.exists():
            self.asset_error(
                vm,
                node,
                f"Missing {kind} asset: {path}. Put the file in the project's assets folder.",
            )
        if not file_path.is_file():
            self.asset_error(vm, node, f"{kind.capitalize()} asset is not a file: {file_path}")
        return file_path

    def required_png_dimensions(
        self,
        vm: BytecodeVM,
        node: object,
        file_path: Path,
        display_path: str,
        kind: str,
    ) -> tuple[int, int]:
        if file_path.suffix.lower() != ".png":
            self.asset_error(
                vm,
                node,
                f"The bytecode game runtime currently supports PNG {kind} assets only: {display_path}",
            )
        try:
            return png_dimensions(file_path)
        except ValueError as error:
            self.asset_error(vm, node, f"Invalid PNG {kind} asset {display_path}: {error}")

    def validate_audio_asset(
        self,
        vm: BytecodeVM,
        node: object,
        file_path: Path,
        display_path: str,
        kind: str,
    ) -> None:
        extension = file_path.suffix.lower()
        try:
            if extension == ".wav":
                with wave.open(str(file_path), "rb") as sound:
                    if sound.getnchannels() <= 0 or sound.getframerate() <= 0:
                        raise ValueError("WAV file has invalid channel count or sample rate.")
            elif extension == ".ogg":
                if file_path.read_bytes()[:4] != b"OggS":
                    raise ValueError("OGG files must start with an OggS header.")
            elif file_path.stat().st_size <= 0:
                raise ValueError("file is empty.")
        except (OSError, EOFError, wave.Error, ValueError) as error:
            self.asset_error(vm, node, f"Invalid {kind} asset {display_path}: {error}")

    def validate_font_asset(self, vm: BytecodeVM, node: object, file_path: Path, display_path: str) -> None:
        try:
            data = file_path.read_bytes()
        except OSError as error:
            self.asset_error(vm, node, f"Could not read font asset {display_path}: {error}")
        if not data:
            self.asset_error(vm, node, f"Invalid font asset {display_path}: file is empty.")
        extension = file_path.suffix.lower()
        if extension == ".fnt" and b"info " not in data[:256]:
            self.asset_error(vm, node, f"Invalid font asset {display_path}: expected a BMFont .fnt file.")
        if extension in {".ttf", ".otf"} and data[:4] not in {b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf"}:
            self.asset_error(vm, node, f"Invalid font asset {display_path}: expected a real TTF/OTF font.")

    def asset_error(self, vm: BytecodeVM, node: object, message: str) -> None:
        runtime_error = getattr(vm, "runtime_error", None)
        if callable(runtime_error):
            runtime_error(message)
        vm.type_error(node, message)

    @property
    def zoom(self) -> float:
        return self.camera.zoom if self.camera is not None else 1.0

    def transform(self, x: float, y: float) -> tuple[float, float]:
        if self.camera is None:
            return x, y
        return (x - self.camera.x) * self.camera.zoom, (y - self.camera.y) * self.camera.zoom

    def scale_size(self, width: float, height: float) -> tuple[float, float]:
        return width * self.zoom, height * self.zoom

    def action_keys(self, vm: BytecodeVM, action: object, node: object) -> list[str]:
        name = self.string(vm, action, node)
        return [normalize_key_name(key) for key in self.input_actions.get(name, [])]

    def color(self, vm: BytecodeVM, value: object, node: object) -> str:
        text = self.string(vm, value, node).lower()
        return COLORS.get(text, text)

    def string(self, vm: BytecodeVM, value: object, node: object) -> str:
        if not isinstance(value, str):
            vm.type_error(node, "Expected a string.")
        return value

    def number(self, vm: BytecodeVM, value: object, node: object) -> float:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            vm.type_error(node, "Expected a number.")
        return float(value)

    def integer(self, vm: BytecodeVM, value: object, node: object) -> int:
        if not isinstance(value, int) or isinstance(value, bool):
            vm.type_error(node, "Expected an integer.")
        return value

    def boolean(self, vm: BytecodeVM, value: object, node: object) -> bool:
        if not isinstance(value, bool):
            vm.type_error(node, "Expected a bool.")
        return value

    def texture(self, vm: BytecodeVM, value: object, node: object) -> TextureAsset:
        if not isinstance(value, TextureAsset):
            vm.type_error(node, "Expected a texture.")
        return value

    def spritesheet(self, vm: BytecodeVM, value: object, node: object) -> SpriteSheetAsset:
        if not isinstance(value, SpriteSheetAsset):
            vm.type_error(node, "Expected a spritesheet.")
        return value

    def font(self, vm: BytecodeVM, value: object, node: object) -> FontAsset:
        if not isinstance(value, FontAsset):
            vm.type_error(node, "Expected a font.")
        return value

    def tilemap(self, vm: BytecodeVM, value: object, node: object) -> TilemapAsset:
        if not isinstance(value, TilemapAsset):
            vm.type_error(node, "Expected a tilemap.")
        return value

    def camera_value(self, vm: BytecodeVM, value: object, node: object) -> Camera2D:
        if not isinstance(value, Camera2D):
            vm.type_error(node, "Expected a camera2d.")
        return value

    def animation(self, vm: BytecodeVM, value: object, node: object) -> AnimationState:
        if not isinstance(value, AnimationState):
            vm.type_error(node, "Expected an animation.")
        return value


def settings_from_module(module: BytecodeModule) -> GameSettings:
    data = module.game or {}
    name = str(data.get("name") or "E@SY Game")
    title = str(data.get("title") or name)
    width = _positive_int(data.get("width"), DEFAULT_WIDTH)
    height = _positive_int(data.get("height"), DEFAULT_HEIGHT)
    fps = _positive_int(data.get("fps"), DEFAULT_FPS)
    return GameSettings(name=name, title=title, width=width, height=height, fps=fps)


def _positive_int(value: object, default: int) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return default


def normalize_key_name(value: str) -> str:
    key = value.strip().lower()
    aliases = {
        "arrowleft": "left",
        "arrowright": "right",
        "arrowup": "up",
        "arrowdown": "down",
        "return": "enter",
        "esc": "escape",
    }
    return aliases.get(key, key)


def mouse_button_name(button: int) -> str:
    return {1: "left", 2: "middle", 3: "right"}.get(button, "")


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("missing PNG signature.")

    offset = len(PNG_SIGNATURE)
    width: int | None = None
    height: int | None = None
    seen_iend = False
    while offset + 12 <= len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        chunk_type = data[offset + 4 : offset + 8]
        chunk_start = offset + 8
        chunk_end = chunk_start + length
        crc_end = chunk_end + 4
        if crc_end > len(data):
            raise ValueError("truncated PNG chunk.")
        chunk = data[chunk_start:chunk_end]
        expected_crc = struct.unpack(">I", data[chunk_end:crc_end])[0]
        actual_crc = zlib.crc32(chunk_type + chunk) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            name = chunk_type.decode("ascii", errors="replace")
            raise ValueError(f"CRC check failed for {name} chunk.")
        if chunk_type == b"IHDR":
            if length != 13:
                raise ValueError("IHDR chunk has invalid length.")
            width, height = struct.unpack(">II", chunk[:8])
            if width <= 0 or height <= 0:
                raise ValueError("image width and height must be greater than 0.")
        elif chunk_type == b"IEND":
            seen_iend = True
            break
        offset = crc_end

    if width is None or height is None:
        raise ValueError("missing IHDR chunk.")
    if not seen_iend:
        raise ValueError("missing IEND chunk.")
    return width, height


def scale_fraction(scale: float) -> Fraction:
    if scale <= 0:
        return Fraction(1, 1)
    return Fraction(scale).limit_denominator(8)


def sprite_frame_rect(
    image_width: float,
    image_height: float,
    frame_width: int,
    frame_height: int,
    frame: int,
) -> tuple[int, int, int, int]:
    if frame_width <= 0:
        raise ValueError("Spritesheet frame width must be greater than 0.")
    if frame_height <= 0:
        raise ValueError("Spritesheet frame height must be greater than 0.")
    columns = int(image_width) // frame_width
    rows = int(image_height) // frame_height
    if columns <= 0 or rows <= 0:
        raise ValueError("Spritesheet image is smaller than one frame.")
    frame_count = columns * rows
    if frame < 0 or frame >= frame_count:
        raise ValueError(f"Sprite frame index {frame} is out of range for {frame_count} frame(s).")
    column = frame % columns
    row = frame // columns
    return column * frame_width, row * frame_height, frame_width, frame_height
