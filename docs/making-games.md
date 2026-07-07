# Making Games

E@SY still has game-language syntax such as `game`, `init`, `update`, and
`draw`, plus many game-oriented type-checker rules.

Important alpha note: the old C backend has been removed from the current
compiler path. Game programs now compile to `.easyc` bytecode and run through
the experimental bytecode game runtime.

Compile and run a game:

```bash
python -m easylang compile examples/moving_square.easy
python -m easylang exec examples/moving_square.easyc
```

The runtime opens a Python window, calls `init()` once if it exists, then calls
`update(dt)` and `draw()` at the FPS configured in the `game` block.

## PNG Textures And Spritesheets

PNG textures and spritesheets can be loaded from your project `assets/`
folder with `asset("file.png")`. E@SY uses the bytecode game runtime to draw
the real PNG. If the file is missing or broken, the runtime reports a clear
asset error so you know exactly what to fix.

Draw a texture at its original size:

```easy
let player: texture = load_texture(asset("player.png"))

fn draw() -> void {
    clear("black")
    draw_texture(player, 100, 120)
}
```

Draw the same texture scaled up:

```easy
let player: texture = load_texture(asset("player.png"))

fn draw() -> void {
    clear("black")
    draw_texture_scaled(player, 100, 120, 2)
}
```

Fractional scales are supported too:

```easy
draw_texture_scaled(player, 100, 120, 1.5)
```

Draw a rectangular region from a texture:

```easy
let tiles: texture = load_texture(asset("tiles.png"))

fn draw() -> void {
    clear("black")
    draw_texture_region(tiles, 32, 0, 32, 32, 200, 120)
}
```

Spritesheets divide one PNG into equal-sized frames. Frames are counted from
left to right, then top to bottom.

```easy
let sheet: spritesheet = load_spritesheet(asset("player_sheet.png"), 32, 32)

fn draw() -> void {
    clear("black")
    draw_sprite_frame(sheet, 0, 200, 120)
    draw_sprite_frame_scaled(sheet, 1, 260, 120, 2)
}
```

Animations build on spritesheet frames:

```easy
let sheet: spritesheet = load_spritesheet(asset("player_sheet.png"), 32, 32)
let walk: animation = create_animation(sheet, 0, 4, 10, true)

fn update(dt: float) -> void {
    walk = update_animation(walk, dt)
}

fn draw() -> void {
    clear("black")
    draw_animation_scaled(walk, 100, 120, 3)
}
```

## Sound, Music, And Font Assets

The examples include small real assets for beginner tests and demos:

- `assets/jump.wav` for `load_sound(...)`
- `assets/music/theme.wav` for `load_music(...)`
- `assets/fonts/main.fnt` for `load_font(...)`

```easy
let jump: sound = load_sound(asset("jump.wav"))
let bgm: music = load_music(asset("music/theme.wav"))
let ui_font: font = load_font(asset("fonts/main.fnt"), 32)

fn init() -> void {
    play_music(bgm)
}

fn update(dt: float) -> void {
    update_music(bgm)

    if key_pressed("space") {
        play_sound(jump)
    }
}

fn draw() -> void {
    clear("black")
    text_font(ui_font, "Real asset files are loaded", 20, 80, 32, "white")
}
```

Audio playback is still minimal in the bytecode runtime, but the asset files are
valid and missing or broken files are reported as clear runtime errors.

Keyboard input, scenes, animations, camera transforms, simple assets, and save
helpers are implemented in Python for now.
