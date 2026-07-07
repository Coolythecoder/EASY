import struct
import unittest
from pathlib import Path

from easylang.bytecode import BytecodeChunk, BytecodeModule
from easylang.game_runtime import (
    AnimationState,
    GameRuntime,
    SpriteSheetAsset,
    TextureAsset,
    scale_fraction,
    sprite_frame_rect,
)


class FakeImage:
    def __init__(self, width: int, height: int, name: str = "image") -> None:
        self._width = width
        self._height = height
        self.name = name

    def width(self) -> int:
        return self._width

    def height(self) -> int:
        return self._height

    def zoom(self, x: int, y: int = 0):
        return FakeImage(self._width * x, self._height * (y or x), f"{self.name}.zoom")

    def subsample(self, x: int, y: int = 0):
        return FakeImage(max(1, self._width // x), max(1, self._height // (y or x)), f"{self.name}.sub")


class FakeCanvas:
    def __init__(self) -> None:
        self.images: list[tuple[float, float, object, str]] = []
        self.rectangles: list[tuple[float, float, float, float, str, str]] = []

    def create_image(self, x: float, y: float, *, image: object, anchor: str):
        self.images.append((x, y, image, anchor))

    def create_rectangle(self, x1: float, y1: float, x2: float, y2: float, *, fill: str, outline: str):
        self.rectangles.append((x1, y1, x2, y2, fill, outline))


class FakeVM:
    def runtime_error(self, message: str) -> None:
        raise RuntimeError(message)

    def type_error(self, _node: object, message: str) -> None:
        raise TypeError(message)


def runtime() -> GameRuntime:
    return GameRuntime(BytecodeModule(BytecodeChunk()), headless=True)


def png_size(path: str) -> tuple[int, int]:
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError(f"{path} is not a PNG file")
    return struct.unpack(">II", data[16:24])


class GameRuntimeImageTests(unittest.TestCase):
    def test_bundled_player_assets_are_valid_png_files(self):
        self.assertEqual(png_size("assets/player.png"), (32, 32))
        self.assertEqual(png_size("assets/player_sheet.png"), (128, 32))

    def test_sprite_frame_rect_uses_rows_and_columns(self):
        self.assertEqual(sprite_frame_rect(128, 64, 32, 32, 0), (0, 0, 32, 32))
        self.assertEqual(sprite_frame_rect(128, 64, 32, 32, 3), (96, 0, 32, 32))
        self.assertEqual(sprite_frame_rect(128, 64, 32, 32, 4), (0, 32, 32, 32))

    def test_sprite_frame_rect_rejects_bad_frame_dimensions(self):
        with self.assertRaises(ValueError) as width_context:
            sprite_frame_rect(64, 64, 0, 32, 0)
        self.assertIn("frame width", str(width_context.exception))

        with self.assertRaises(ValueError) as height_context:
            sprite_frame_rect(64, 64, 32, 0, 0)
        self.assertIn("frame height", str(height_context.exception))

    def test_sprite_frame_rect_rejects_sheet_smaller_than_frame(self):
        with self.assertRaises(ValueError) as context:
            sprite_frame_rect(16, 32, 32, 32, 0)

        self.assertIn("smaller than one frame", str(context.exception))

    def test_sprite_frame_rect_rejects_negative_frame(self):
        with self.assertRaises(ValueError) as context:
            sprite_frame_rect(64, 32, 32, 32, -1)

        self.assertIn("out of range", str(context.exception))

    def test_sprite_frame_rect_rejects_out_of_range_frame(self):
        with self.assertRaises(ValueError) as context:
            sprite_frame_rect(64, 32, 32, 32, 2)

        self.assertIn("out of range", str(context.exception))

    def test_scale_fraction_supports_fractional_sprite_scales(self):
        self.assertEqual(scale_fraction(1.5).numerator, 3)
        self.assertEqual(scale_fraction(1.5).denominator, 2)

    def test_scaled_image_is_cached(self):
        app = runtime()
        image = FakeImage(16, 16)

        first = app.scaled_image(image, 2, ("image", "player.png"))
        second = app.scaled_image(image, 2, ("image", "player.png"))

        self.assertIs(first, second)
        self.assertEqual(first.width(), 32)

    def test_texture_draw_uses_loaded_image(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: FakeImage(16, 16)

        app.draw_texture_asset(FakeVM(), object(), TextureAsset("assets/player.png"), 10, 20, 2)

        self.assertEqual(len(app.canvas.images), 1)
        self.assertEqual(len(app.canvas.rectangles), 0)
        self.assertEqual(app.canvas.images[0][0:2], (10, 20))
        self.assertEqual(app.canvas.images[0][2].width(), 32)

    def test_texture_draw_scaled_supports_integer_scale(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: FakeImage(16, 10)

        app.draw_texture_scaled(FakeVM(), [TextureAsset("assets/player.png"), 3, 4, 3], object())

        self.assertEqual(len(app.canvas.images), 1)
        self.assertEqual(app.canvas.images[0][2].width(), 48)
        self.assertEqual(app.canvas.images[0][2].height(), 30)

    def test_texture_draw_scaled_supports_fractional_scale(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: FakeImage(16, 10)

        app.draw_texture_scaled(FakeVM(), [TextureAsset("assets/player.png"), 3, 4, 1.5], object())

        self.assertEqual(len(app.canvas.images), 1)
        self.assertEqual(app.canvas.images[0][2].width(), 24)
        self.assertEqual(app.canvas.images[0][2].height(), 15)

    def test_texture_region_uses_crop_coordinates(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: FakeImage(64, 64)
        crops: list[tuple[int, int, int, int, object]] = []

        def crop(_image: object, sx: int, sy: int, width: int, height: int, cache_key: object):
            crops.append((sx, sy, width, height, cache_key))
            return FakeImage(width, height, "crop")

        app.crop_image = crop

        app.draw_texture_region_asset(FakeVM(), object(), TextureAsset("assets/player.png"), 4, 8, 12, 16, 20, 24)

        self.assertEqual(crops[0][0:4], (4, 8, 12, 16))
        self.assertEqual(app.canvas.images[0][0:2], (20, 24))
        self.assertEqual(app.canvas.images[0][2].width(), 12)

    def test_texture_region_rejects_non_positive_size(self):
        app = runtime()

        with self.assertRaises(TypeError) as context:
            app.draw_texture_region(FakeVM(), [TextureAsset("x.png"), 0, 0, 0, 16, 0, 0], object())

        self.assertIn("width and height", str(context.exception))

    def test_texture_region_rejects_region_outside_loaded_image(self):
        app = runtime()

        with self.assertRaises(TypeError) as context:
            app.draw_texture_region(FakeVM(), [TextureAsset("x.png", 32, 32), 24, 0, 16, 16, 0, 0], object())

        self.assertIn("outside", str(context.exception))

    def test_sprite_draw_uses_cropped_scaled_frame_image(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: FakeImage(128, 64)
        crops: list[tuple[int, int, int, int, object]] = []

        def crop(_image: object, sx: int, sy: int, width: int, height: int, cache_key: object):
            crops.append((sx, sy, width, height, cache_key))
            return FakeImage(width, height, "sprite-frame")

        app.crop_image = crop

        app.draw_sprite(FakeVM(), object(), SpriteSheetAsset("assets/player_sheet.png", 32, 32), 5, 7, 9, 2)

        self.assertEqual(len(app.canvas.images), 1)
        self.assertEqual(len(app.canvas.rectangles), 0)
        self.assertEqual(app.canvas.images[0][0:2], (7, 9))
        self.assertEqual(crops[0][0:4], (32, 32, 32, 32))
        self.assertEqual(app.canvas.images[0][2].width(), 64)

    def test_sprite_frame_scaled_supports_fractional_scale(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: FakeImage(128, 32)

        def crop(_image: object, _sx: int, _sy: int, width: int, height: int, _cache_key: object):
            return FakeImage(width, height, "sprite-frame")

        app.crop_image = crop

        app.draw_sprite_frame_scaled(
            FakeVM(),
            [SpriteSheetAsset("assets/player_sheet.png", 32, 32), 1, 7, 9, 1.5],
            object(),
        )

        self.assertEqual(len(app.canvas.images), 1)
        self.assertEqual(app.canvas.images[0][2].width(), 48)
        self.assertEqual(app.canvas.images[0][2].height(), 48)

    def test_animation_draw_uses_real_spritesheet_frame_path(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: FakeImage(128, 64)
        crops: list[tuple[int, int, int, int, object]] = []

        def crop(_image: object, sx: int, sy: int, width: int, height: int, cache_key: object):
            crops.append((sx, sy, width, height, cache_key))
            return FakeImage(width, height, "animation-frame")

        app.crop_image = crop
        animation = AnimationState(SpriteSheetAsset("assets/player_sheet.png", 32, 32), 4, 2, 8, True, current_frame=5)

        app.draw_animation(FakeVM(), [animation, 11, 12], object())

        self.assertEqual(crops[0][0:4], (32, 32, 32, 32))
        self.assertEqual(len(app.canvas.images), 1)

    def test_missing_texture_reports_asset_error(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: None

        with self.assertRaises(RuntimeError) as context:
            app.draw_texture_asset(FakeVM(), object(), TextureAsset("assets/missing.png"), 1, 2, 3)

        self.assertIn("Could not render texture", str(context.exception))

    def test_broken_texture_reports_asset_error(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: None

        with self.assertRaises(RuntimeError) as context:
            app.draw_texture_asset(FakeVM(), object(), TextureAsset("assets/broken.png"), 0, 0, 1)

        self.assertIn("Could not render texture", str(context.exception))

    def test_negative_sprite_frame_reports_clear_error(self):
        app = runtime()

        with self.assertRaises(TypeError) as context:
            app.draw_sprite(FakeVM(), object(), SpriteSheetAsset("sheet.png", 32, 32), -1, 0, 0, 1)

        self.assertIn("frame index", str(context.exception))

    def test_bad_spritesheet_frame_width_reports_clear_error(self):
        app = runtime()

        with self.assertRaises(TypeError) as context:
            app.draw_sprite(FakeVM(), object(), SpriteSheetAsset("sheet.png", 0, 32), 0, 0, 0, 1)

        self.assertIn("frame width", str(context.exception))

    def test_bad_spritesheet_frame_height_reports_clear_error(self):
        app = runtime()

        with self.assertRaises(TypeError) as context:
            app.draw_sprite(FakeVM(), object(), SpriteSheetAsset("sheet.png", 32, 0), 0, 0, 0, 1)

        self.assertIn("frame height", str(context.exception))

    def test_out_of_range_sprite_frame_reports_clear_error(self):
        app = runtime()
        app.tk_image = lambda _path: FakeImage(64, 32)

        with self.assertRaises(TypeError) as context:
            app.draw_sprite(FakeVM(), object(), SpriteSheetAsset("sheet.png", 32, 32, 64, 32), 2, 0, 0, 1)

        self.assertIn("out of range", str(context.exception))

    def test_missing_spritesheet_reports_asset_error(self):
        app = runtime()
        app.canvas = FakeCanvas()
        app.tk_image = lambda _path: None

        with self.assertRaises(RuntimeError) as context:
            app.draw_sprite(FakeVM(), object(), SpriteSheetAsset("missing.png", 32, 32), 1, 5, 6, 2)

        self.assertIn("Could not render spritesheet", str(context.exception))


if __name__ == "__main__":
    unittest.main()
