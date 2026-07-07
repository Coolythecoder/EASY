from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import BYTECODE_EXTENSION, LANGUAGE_NAME
from .errors import RuntimeError as EasyRuntimeError
from .input_actions import default_input_actions_json


PROJECT_NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")


@dataclass(frozen=True)
class ProjectTemplate:
    name: str
    description: str
    source: str


def available_templates() -> dict[str, ProjectTemplate]:
    return {
        "blank": ProjectTemplate(
            "blank",
            "Small moving-square starter project.",
            BLANK_SOURCE,
        ),
        "sprite": ProjectTemplate(
            "sprite",
            "A sprite-style character moved with input actions.",
            SPRITE_SOURCE,
        ),
        "shooter": ProjectTemplate(
            "shooter",
            "Player, bullets, score, and simple enemy targets.",
            SHOOTER_SOURCE,
        ),
        "platformer": ProjectTemplate(
            "platformer",
            "Gravity, ground collision, camera, and notes for adding tilemap assets.",
            PLATFORMER_SOURCE,
        ),
    }


def template_names() -> list[str]:
    return sorted(available_templates())


def create_project(
    project_dir: Path,
    *,
    template: str = "blank",
    force: bool = False,
) -> Path:
    project_dir = Path(project_dir)
    project_name = project_dir.name
    if not PROJECT_NAME_PATTERN.match(project_name):
        raise EasyRuntimeError(
            "Invalid project name. Use letters, numbers, underscores, or hyphens, and start with a letter."
        )

    templates = available_templates()
    if template not in templates:
        allowed = ", ".join(template_names())
        raise EasyRuntimeError(f"Unknown template '{template}'. Available templates: {allowed}.")

    if project_dir.exists() and any(project_dir.iterdir()) and not force:
        raise EasyRuntimeError(
            f"Project folder already exists and is not empty: {project_dir}. Use --force to overwrite starter files."
        )

    spec = templates[template]
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "assets").mkdir(exist_ok=True)
    (project_dir / "build").mkdir(exist_ok=True)
    (project_dir / "dist").mkdir(exist_ok=True)

    config = default_project_config(project_name)
    (project_dir / "easyconfig.json").write_text(
        json.dumps(config, indent=2),
        encoding="utf-8",
    )
    (project_dir / "main.easy").write_text(
        spec.source.replace("__PROJECT_NAME__", project_name),
        encoding="utf-8",
    )
    (project_dir / "README.md").write_text(
        project_readme(project_name, spec),
        encoding="utf-8",
    )
    return project_dir


def default_project_config(project_name: str) -> dict[str, object]:
    return {
        "name": project_name,
        "entry": "main.easy",
        "output": f"dist/{project_name}{BYTECODE_EXTENSION}",
        "assets": "assets",
        "build": "build",
        "input_actions": default_input_actions_json(),
    }


def project_readme(project_name: str, template: ProjectTemplate) -> str:
    return f"""# {project_name}

This is an {LANGUAGE_NAME} project created from the `{template.name}` template.

## Run The Compiler

```bash
python -m easylang compile .
python -m easylang dist . --skip-build
```

Check the project setup with:

```bash
python -m easylang doctor
```

## Template

{template.description}

The `assets/` folder is ready for images, sounds, music, fonts, and tilemaps.
Starter examples use shape drawing first so projects compile immediately.
Add real PNG, WAV, font, and tilemap files when you switch to asset loaders.
"""


BLANK_SOURCE = '''game "__PROJECT_NAME__" {
    width = 800
    height = 600
    title = "__PROJECT_NAME__"
    fps = 60
}

let x: float = 100
let y: float = 260
let speed: float = 240

fn update(dt: float) -> void {
    if action_down("move_right") {
        x = x + speed * dt
    }

    if action_down("move_left") {
        x = x - speed * dt
    }
}

fn draw() -> void {
    clear("black")
    rect(x, y, 64, 64, "purple")
    text("Move with left/right or A/D", 20, 20, 24, "white")
}
'''


SPRITE_SOURCE = '''game "__PROJECT_NAME__" {
    width = 960
    height = 540
    title = "__PROJECT_NAME__"
    fps = 60
}

struct Player {
    x: float
    y: float
    speed: float
}

let player: Player = Player {
    x = 120
    y = 240
    speed = 260
}

fn update(dt: float) -> void {
    if action_down("move_right") {
        player.x = player.x + player.speed * dt
    }

    if action_down("move_left") {
        player.x = player.x - player.speed * dt
    }
}

fn draw() -> void {
    clear("black")
    rect(player.x, player.y, 48, 48, "green")
    text("Sprite template: replace the square with a texture later", 20, 20, 22, "white")
}
'''


SHOOTER_SOURCE = '''game "__PROJECT_NAME__" {
    width = 960
    height = 540
    title = "__PROJECT_NAME__"
    fps = 60
}

struct Bullet {
    x: float
    y: float
    speed: float
    active: bool
}

let player_x: float = 450
let bullets: array<Bullet> = []
let score: int = 0

fn fire() -> void {
    bullets.push(Bullet {
        x = player_x + 18
        y = 450
        speed = 420
        active = true
    })
}

fn update(dt: float) -> void {
    if action_down("move_left") {
        player_x = player_x - 260 * dt
    }

    if action_down("move_right") {
        player_x = player_x + 260 * dt
    }

    if action_pressed("shoot") {
        fire()
    }

    for bullet in bullets {
        bullet.y = bullet.y - bullet.speed * dt
        if bullet.y < 80 and bullet.active {
            bullet.active = false
            score = score + 10
        }
    }
}

fn draw() -> void {
    clear("black")
    rect(player_x, 470, 52, 28, "blue")
    for bullet in bullets {
        if bullet.active {
            rect(bullet.x, bullet.y, 8, 18, "yellow")
        }
    }
    text("Score", 20, 20, 24, "white")
    text(score, 100, 20, 24, "white")
}
'''


PLATFORMER_SOURCE = '''game "__PROJECT_NAME__" {
    width = 960
    height = 540
    title = "__PROJECT_NAME__"
    fps = 60
}

let camera: camera2d = create_camera2d(0, 0, 1)
let x: float = 120
let y: float = 320
let vy: float = 0
let on_ground: bool = false
const GRAVITY: float = 900
const GROUND_Y: float = 420

fn update(dt: float) -> void {
    if action_down("move_left") {
        x = x - 260 * dt
    }

    if action_down("move_right") {
        x = x + 260 * dt
    }

    if action_pressed("jump") and on_ground {
        vy = -460
        on_ground = false
    }

    vy = vy + GRAVITY * dt
    y = y + vy * dt

    if y > GROUND_Y {
        y = GROUND_Y
        vy = 0
        on_ground = true
    }

    camera = create_camera2d(x - 380, 0, 1)
}

fn draw() -> void {
    clear("black")
    begin_camera(camera)
    rect(-2000, GROUND_Y + 48, 4000, 80, "green")
    rect(x, y, 44, 48, "orange")
    end_camera()
    text("Platformer template: add a tilemap CSV in assets later", 20, 20, 22, "white")
}
'''
