from __future__ import annotations

import contextlib
import io
import json
import os
import queue
import re
import subprocess
import sys
import threading
import traceback
from dataclasses import dataclass
from pathlib import Path
from tkinter import (
    BOTH,
    END,
    HORIZONTAL,
    LEFT,
    RIGHT,
    VERTICAL,
    W,
    X,
    Y,
    Canvas,
    Menu,
    PanedWindow,
    Scrollbar,
    StringVar,
    Text,
    filedialog,
    messagebox,
    simpledialog,
)
from tkinter import ttk

import customtkinter as ctk

from . import BYTECODE_EXTENSION, LANGUAGE_NAME, SOURCE_EXTENSION, __version__
from .assets import ASSET_GROUPS, asset_reference_for_path, format_asset_scan, scan_asset_folder
from .ast_nodes import GameDeclaration
from .bytecode import load_bytecode
from .compiler_config import CONFIG_FILENAME, load_config
from .errors import EasyLangError
from .file_associations import register_file_associations as register_platform_file_associations
from .file_types import (
    classify_easy_file,
    open_file_dialog_filters,
    save_source_dialog_filters,
)
from .input_actions import default_input_actions_json
from .resources import copy_resource_tree, is_frozen, resource_path
from .templates import create_project as create_template_project, template_names
from .user_paths import examples_dir, mark_first_run_seen, projects_dir, should_show_first_run
from . import main as compiler_main
from .app_logging import log_exception, log_info


CUSTOMTKINTER_AVAILABLE = True

EASY_THEME = {
    "background": "#050B18",
    "panel": "#0A1428",
    "panel_alt": "#0E1D38",
    "panel_soft": "#10284D",
    "border": "#1E4B89",
    "accent": "#168BFF",
    "accent_hover": "#35B7FF",
    "cyan": "#48D6FF",
    "purple": "#7B3DFF",
    "magenta": "#D633B4",
    "danger": "#FF4D6D",
    "text": "#F1F6FF",
    "muted": "#91A8CD",
    "entry": "#081225",
}


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def Frame(master=None, **kwargs):
    padx = kwargs.pop("padx", None)
    pady = kwargs.pop("pady", None)
    kwargs.pop("background", None)
    kwargs.pop("bg", None)
    frame = ctk.CTkFrame(master, fg_color=EASY_THEME["panel"], corner_radius=0, **kwargs)
    frame._easy_padding = (padx, pady)  # type: ignore[attr-defined]
    return frame


def ThemedButton(master=None, **kwargs):
    return ctk.CTkButton(
        master,
        fg_color=EASY_THEME["accent"],
        hover_color=EASY_THEME["accent_hover"],
        text_color=EASY_THEME["text"],
        border_color=EASY_THEME["cyan"],
        border_width=1,
        corner_radius=8,
        **kwargs,
    )


def ThemedLabel(master=None, **kwargs):
    kwargs.pop("padx", None)
    return ctk.CTkLabel(master, text_color=EASY_THEME["text"], **kwargs)


def ThemedEntry(master=None, **kwargs):
    return ctk.CTkEntry(
        master,
        fg_color=EASY_THEME["entry"],
        text_color=EASY_THEME["text"],
        border_color=EASY_THEME["border"],
        corner_radius=8,
        **kwargs,
    )


def ThemedRadioButton(master=None, **kwargs):
    return ctk.CTkRadioButton(
        master,
        fg_color=EASY_THEME["accent"],
        hover_color=EASY_THEME["accent_hover"],
        text_color=EASY_THEME["text"],
        border_color=EASY_THEME["muted"],
        **kwargs,
    )


Button = ThemedButton
Label = ThemedLabel
Entry = ThemedEntry
Radiobutton = ThemedRadioButton
Tk = ctk.CTk
Toplevel = ctk.CTkToplevel


def apply_icon_theme(root) -> None:
    try:
        root.configure(fg_color=EASY_THEME["background"])
    except Exception:
        with contextlib.suppress(Exception):
            root.configure(bg=EASY_THEME["background"])

    icon = resource_path("assets/branding/easy.ico")
    if icon.exists():
        with contextlib.suppress(Exception):
            root.iconbitmap(str(icon))

    style = ttk.Style(root)
    with contextlib.suppress(Exception):
        style.theme_use("clam")
    style.configure(
        "Treeview",
        background=EASY_THEME["panel"],
        fieldbackground=EASY_THEME["panel"],
        foreground=EASY_THEME["text"],
        bordercolor=EASY_THEME["border"],
        rowheight=24,
    )
    style.map(
        "Treeview",
        background=[("selected", EASY_THEME["accent"])],
        foreground=[("selected", EASY_THEME["text"])],
    )
    style.configure(
        "Treeview.Heading",
        background=EASY_THEME["panel_alt"],
        foreground=EASY_THEME["text"],
        bordercolor=EASY_THEME["border"],
    )
    style.configure(
        "TNotebook",
        background=EASY_THEME["background"],
        bordercolor=EASY_THEME["border"],
    )
    style.configure(
        "TNotebook.Tab",
        background=EASY_THEME["panel_alt"],
        foreground=EASY_THEME["muted"],
        padding=(10, 5),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", EASY_THEME["accent"])],
        foreground=[("selected", EASY_THEME["text"])],
    )


def style_text_widget(widget: Text, *, subtle: bool = False) -> None:
    widget.configure(
        background=EASY_THEME["panel_alt"] if subtle else EASY_THEME["entry"],
        foreground=EASY_THEME["text"],
        insertbackground=EASY_THEME["cyan"],
        selectbackground=EASY_THEME["accent"],
        selectforeground=EASY_THEME["text"],
        relief="flat",
        borderwidth=0,
        highlightthickness=1,
        highlightbackground=EASY_THEME["border"],
        highlightcolor=EASY_THEME["cyan"],
    )


CONFIG_FIELDS = [
    "name",
    "entry",
    "output",
    "assets",
    "build",
]

TARGET_CURRENT = "current"
TARGET_PROJECT_ENTRY = "entry"

TAB_BUILD = "build"
TAB_ERRORS = "errors"
TAB_BYTECODE = "bytecode"
TAB_DOCTOR = "doctor"

GAME_INTERPRETER_NOTICE = (
    "This file is a game program. Interpreter mode does not run a native game loop.\n"
    'Use "Run Bytecode" to launch it with the bytecode game runtime.'
)


STARTER_MAIN = """game "E@SY Starter" {
    width = 800
    height = 600
    title = "E@SY Starter"
    fps = 60
}

let x: float = 100
let y: float = 260
let speed: float = 220

fn update(dt: float) -> void {
    if key_down("right") {
        x = x + speed * dt
    }

    if key_down("left") {
        x = x - speed * dt
    }
}

fn draw() -> void {
    clear("black")
    rect(x, y, 64, 64, "purple")
    text("Move with left and right arrows", 20, 20, 24, "white")
}
"""


@dataclass(frozen=True)
class GuiError:
    file: str
    line: int | None
    column: int | None
    message: str


@dataclass(frozen=True)
class BuildPlan:
    project_root: Path | None
    source_path: Path
    build_target: Path
    output_exe: Path
    uses_project_entry: bool
    target_mode: str


@dataclass(frozen=True)
class OutputRouting:
    output_tab: str
    select_tab: str


def default_project_config(project_name: str = "EASYGame") -> dict[str, object]:
    return {
        "name": project_name,
        "entry": "main.easy",
        "output": f"dist/{project_name}{BYTECODE_EXTENSION}",
        "assets": "assets",
        "build": "build",
        "input_actions": default_input_actions_json(),
    }


def create_default_project(
    project_dir: Path,
    project_name: str | None = None,
    *,
    template: str = "blank",
    force: bool = False,
) -> dict[str, object]:
    name = project_name or safe_project_name(project_dir.name)
    if name == project_dir.name:
        create_template_project(project_dir, template=template, force=force)
        config = load_project_config_json(project_dir)
    else:
        project_dir.mkdir(parents=True, exist_ok=True)
        config = default_project_config(name)
        (project_dir / "assets").mkdir(exist_ok=True)
        (project_dir / "build").mkdir(exist_ok=True)
        (project_dir / "dist").mkdir(exist_ok=True)
        (project_dir / "main.easy").write_text(STARTER_MAIN, encoding="utf-8")
        save_project_config(project_dir, config)
    return config


def load_project_config_json(project_dir: Path) -> dict[str, object]:
    path = project_dir / CONFIG_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{CONFIG_FILENAME} must contain a JSON object.")
    return data


def save_project_config(project_dir: Path, config: dict[str, object]) -> Path:
    project_dir.mkdir(parents=True, exist_ok=True)
    path = project_dir / CONFIG_FILENAME
    filtered = {key: config.get(key, "") for key in CONFIG_FIELDS if config.get(key, "") != ""}
    if config.get("input_actions"):
        filtered["input_actions"] = config["input_actions"]
    path.write_text(json.dumps(filtered, indent=2), encoding="utf-8")
    return path


def resolve_project_root(current_file: Path | None, opened_project_root: Path | None) -> Path | None:
    """Return the active E@SY project root without guessing from the file parent."""
    if opened_project_root is not None:
        opened_root = Path(opened_project_root)
        if (opened_root / CONFIG_FILENAME).exists():
            return opened_root

    for folder in project_root_search_paths(current_file):
        if (folder / CONFIG_FILENAME).exists():
            return folder
    return None


def project_root_search_paths(current_file: Path | None) -> list[Path]:
    if current_file is None:
        return []

    current = Path(current_file).parent
    try:
        current = current.resolve()
    except OSError:
        current = current.absolute()

    paths: list[Path] = []
    while True:
        paths.append(current)
        if current.parent == current:
            return paths
        current = current.parent


def missing_project_config_message(
    current_file: Path | None,
    opened_project_root: Path | None,
) -> str:
    checked_from = current_file or opened_project_root
    lines = [
        f"{LANGUAGE_NAME} error:",
        f"Could not find {CONFIG_FILENAME}.",
        "",
        "Checked from:",
        str(checked_from) if checked_from is not None else "No file or project folder is selected.",
    ]

    if opened_project_root is not None:
        lines.extend(["", "Opened project root:", str(opened_project_root)])

    searched = project_root_search_paths(current_file)
    if searched:
        lines.extend(["", "Searched parent folders:"])
        lines.extend(str(path) for path in searched)

    lines.extend(
        [
            "",
            f"If building a project, open the project root folder or create {CONFIG_FILENAME}.",
        ]
    )
    return "\n".join(lines)


def resolve_project_path(project_root: Path, value: str | None) -> Path | None:
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else project_root / path


def relative_project_path(project_root: Path, path: Path | None) -> str:
    if path is None:
        return ""
    try:
        return path.resolve().relative_to(project_root.resolve()).as_posix()
    except ValueError:
        return str(path)


def configured_entry_path(project_root: Path, config: dict[str, str]) -> Path:
    return resolve_project_path(project_root, config.get("entry")) or (project_root / "main.easy")


def configured_build_dir(project_root: Path, config: dict[str, str]) -> Path:
    return resolve_project_path(project_root, config.get("build")) or (project_root / "build")


def configured_dist_dir(project_root: Path, config: dict[str, str]) -> Path:
    output = resolve_project_path(project_root, config.get("output"))
    return output.parent if output is not None else (project_root / "dist")


def bytecode_path_for_entry(project_root: Path, config: dict[str, str]) -> Path:
    entry = configured_entry_path(project_root, config)
    return configured_build_dir(project_root, config) / f"{entry.stem}{BYTECODE_EXTENSION}"


def bytecode_path_for_source(
    source_path: Path,
    project_root: Path | None,
    config: dict[str, str] | None = None,
) -> Path:
    if project_root is not None:
        return configured_build_dir(project_root, config or {}) / f"{source_path.stem}{BYTECODE_EXTENSION}"
    return Path("build") / f"{source_path.stem}{BYTECODE_EXTENSION}"


def target_mode_description(target_mode: str) -> str:
    if target_mode == TARGET_PROJECT_ENTRY:
        return "project entry"
    return "current file"


def target_mode_control_label(target_mode: str) -> str:
    if target_mode == TARGET_PROJECT_ENTRY:
        return f"Use project entry from {CONFIG_FILENAME}"
    return "Use current editor file"


def same_path(left: Path, right: Path) -> bool:
    try:
        return left.resolve() == right.resolve()
    except OSError:
        return left == right


def output_path_for_source(
    source_path: Path,
    project_root: Path | None,
    config: dict[str, str] | None = None,
) -> Path:
    if project_root is None:
        return compiler_main.default_exe_path(source_path)

    config = config or {}
    configured_output = resolve_project_path(project_root, config.get("output"))
    entry = configured_entry_path(project_root, config)
    if (
        configured_output is not None
        and configured_output.suffix.lower() == BYTECODE_EXTENSION
        and same_path(source_path, entry)
    ):
        return configured_output
    return configured_dist_dir(project_root, config) / f"{source_path.stem}{BYTECODE_EXTENSION}"


def config_with_current_file_as_entry(
    project_root: Path,
    current_file: Path,
    config: dict[str, str],
) -> dict[str, str]:
    if current_file.suffix.lower() != SOURCE_EXTENSION:
        raise ValueError(f"Project entry must be a {SOURCE_EXTENSION} file.")
    updated = dict(config)
    updated["entry"] = relative_project_path(project_root, current_file)
    return updated


def target_summary_lines(
    current_file: Path | None,
    opened_project_root: Path | None,
    run_target_mode: str,
    build_target_mode: str,
    config: dict[str, str] | None = None,
) -> dict[str, str]:
    project_root = resolve_project_root(current_file, opened_project_root)
    project_entry: Path | None = None
    if project_root is not None:
        config = config or load_project_config_json(project_root)
        project_entry = configured_entry_path(project_root, config)

    return {
        "current": f"Current file: {_display_path(current_file)}",
        "entry": f"Project entry: {_display_path(project_entry)}",
        "active": (
            "Active target: "
            f"Run Script -> {target_mode_description(run_target_mode)}; "
            f"Bytecode -> {target_mode_description(build_target_mode)}"
        ),
    }


def select_action_source(
    current_file: Path | None,
    opened_project_root: Path | None,
    target_mode: str,
    config: dict[str, str] | None = None,
) -> Path | None:
    project_root = resolve_project_root(current_file, opened_project_root)
    if target_mode == TARGET_PROJECT_ENTRY and project_root is not None:
        return configured_entry_path(project_root, config or load_project_config_json(project_root))

    if current_file is not None and current_file.suffix.lower() == SOURCE_EXTENSION:
        return current_file

    if project_root is not None:
        return configured_entry_path(project_root, config or load_project_config_json(project_root))
    return None


def select_run_source(
    current_file: Path | None,
    opened_project_root: Path | None,
    config: dict[str, str] | None = None,
) -> Path | None:
    return select_action_source(current_file, opened_project_root, TARGET_CURRENT, config)


def build_plan_for_action(
    current_file: Path | None,
    opened_project_root: Path | None,
    target_mode: str = TARGET_PROJECT_ENTRY,
) -> BuildPlan | None:
    project_root = resolve_project_root(current_file, opened_project_root)
    if target_mode == TARGET_PROJECT_ENTRY and project_root is not None:
        config = load_config(project_root)
        source_path = compiler_main.project_entry_path(config)
        output_exe = compiler_main.project_output_path(config, source_path)
        return BuildPlan(project_root, source_path, project_root, output_exe, True, TARGET_PROJECT_ENTRY)

    if current_file is not None and current_file.suffix.lower() == SOURCE_EXTENSION:
        config = load_project_config_json(project_root) if project_root is not None else {}
        return BuildPlan(
            project_root,
            current_file,
            current_file,
            output_path_for_source(current_file, project_root, config),
            False,
            TARGET_CURRENT,
        )

    if project_root is not None:
        config = load_config(project_root)
        source_path = compiler_main.project_entry_path(config)
        output_exe = compiler_main.project_output_path(config, source_path)
        return BuildPlan(project_root, source_path, project_root, output_exe, True, TARGET_PROJECT_ENTRY)
    return None


def build_target_for_action(
    current_file: Path | None,
    opened_project_root: Path | None,
    target_mode: str = TARGET_PROJECT_ENTRY,
) -> Path | None:
    plan = build_plan_for_action(current_file, opened_project_root, target_mode)
    return plan.build_target if plan is not None else None


def is_game_program(source_text: str, filename: str = "<gui>") -> bool:
    try:
        program = compiler_main.parse_source(source_text, filename)
    except EasyLangError:
        return False
    return any(isinstance(statement, GameDeclaration) for statement in program.statements)


def run_script_action(path: Path) -> int:
    print(f"Source file: {path}")
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"{LANGUAGE_NAME} error: Could not read {path}: {error}", file=sys.stderr)
        return 1

    if is_game_program(source, str(path)):
        print(GAME_INTERPRETER_NOTICE)
        return 0
    return compiler_main.run_file(path)


def format_build_plan(plan: BuildPlan) -> str:
    lines = [
        f"Project root: {_display_path(plan.project_root)}",
        f"Target mode: {target_mode_description(plan.target_mode)}",
        f"Entry file: {_display_path(plan.source_path)}",
        f"Output bytecode: {_display_path(plan.output_exe)}",
    ]
    return "\n".join(lines)


def run_build_plan(plan: BuildPlan, *, build_file=None) -> int:
    build_file = build_file or compiler_main.build_file
    return build_file(plan.build_target, plan.output_exe)


def build_and_run_game_action(
    plan: BuildPlan,
    *,
    build_file=None,
    launcher=None,
) -> int:
    build_file = build_file or compiler_main.build_file
    launcher = launcher or run_bytecode_output
    print(format_build_plan(plan))
    result = run_build_plan(plan, build_file=build_file)
    if result != 0:
        print(f"{LANGUAGE_NAME} error: Bytecode compilation failed.", file=sys.stderr)
        return result

    print(f"Executing bytecode: {plan.output_exe}")
    return launcher(plan.source_path, plan.output_exe, plan.project_root)


def run_bytecode_output(
    source_path: Path,
    bytecode_path: Path,
    project_root: Path | None = None,
) -> int:
    try:
        source = source_path.read_text(encoding="utf-8")
    except OSError:
        source = ""
    if source and is_game_program(source, str(source_path)):
        command = [sys.executable, "-m", "easylang", "exec", str(bytecode_path)]
        cwd = project_root or bytecode_path.parent
        subprocess.Popen(command, cwd=str(cwd))
        print(f"Launched game runtime process: {' '.join(command)}")
        return 0
    return compiler_main.exec_bytecode_file(bytecode_path)


def output_routing_for_action(title: str) -> OutputRouting:
    if title == "Doctor":
        return OutputRouting(TAB_DOCTOR, TAB_DOCTOR)
    if title == "Open Compiled File":
        return OutputRouting(TAB_BUILD, TAB_BUILD)
    if title == "Compile Bytecode":
        return OutputRouting(TAB_BUILD, TAB_BYTECODE)
    return OutputRouting(TAB_BUILD, TAB_BUILD)


def gui_doctor_report(current_file: Path | None, opened_project_root: Path | None) -> str:
    project_root = resolve_project_root(current_file, opened_project_root)
    config_path = project_root / CONFIG_FILENAME if project_root is not None else None
    config = load_project_config_json(project_root) if project_root is not None else {}
    entry = configured_entry_path(project_root, config) if project_root is not None else current_file
    build_dir = configured_build_dir(project_root, config) if project_root is not None else Path("build")
    output = resolve_project_path(project_root, config.get("output")) if project_root is not None else None
    dist_dir = configured_dist_dir(project_root, config) if project_root is not None else Path("dist")
    asset_root = resolve_project_path(project_root, config.get("assets")) if project_root is not None else None
    asset_scan = scan_asset_folder(asset_root)

    lines = [
        f"{LANGUAGE_NAME} GUI project context",
        f"{LANGUAGE_NAME} version: {__version__}",
        f"Opened project root: {_display_path(opened_project_root)}",
        f"Resolved project root: {_display_path(project_root)}",
        f"{CONFIG_FILENAME} path: {_display_path(config_path)}",
        f"Current file: {_display_path(current_file)}",
        f"Entry file: {_display_path(entry)}",
        f"Build folder: {_display_path(build_dir)}",
        f"Output path: {_display_path(output)}",
        f"Dist folder: {_display_path(dist_dir)}",
        f"Assets folder: {_display_path(asset_root)}",
        f"Assets folder exists: {'yes' if asset_scan.exists else 'no'}",
        f"Supported texture files: {asset_scan.texture_count}",
        f"Supported font files: {asset_scan.font_count}",
        f"Supported sound files: {asset_scan.sound_count}",
        f"Supported music files: {asset_scan.music_count}",
        f"Unsupported asset files: {asset_scan.unsupported_count}",
        f"Configured input actions: {_input_action_summary(config.get('input_actions'))}",
        f"Available templates: {', '.join(template_names())}",
        "Package command: python -m easylang dist .",
    ]
    return "\n".join(lines)


def _input_action_summary(raw_actions: object) -> str:
    if isinstance(raw_actions, dict) and raw_actions:
        return ", ".join(sorted(str(name) for name in raw_actions))
    return "defaults"


def _display_path(path: Path | None) -> str:
    if path is None:
        return "not detected"
    try:
        return str(path.resolve())
    except OSError:
        return str(path)


def discover_project_items(project_root: Path, config: dict[str, str]) -> list[Path]:
    paths: list[Path] = []
    config_path = project_root / CONFIG_FILENAME
    if config_path.exists():
        paths.append(config_path)
    paths.extend(sorted(project_root.rglob(f"*{SOURCE_EXTENSION}")))
    assets = resolve_project_path(project_root, config.get("assets"))
    if assets is not None and assets.exists():
        paths.append(assets)
        paths.extend(sorted(path for path in assets.rglob("*") if path.is_file()))
    return unique_paths(paths)


def parse_compiler_errors(text: str) -> list[GuiError]:
    errors: list[GuiError] = []
    easy_pattern = re.compile(
        r"(?P<header>E@SY [^:\n]+) in (?P<file>.+?) at line "
        r"(?P<line>\d+), column (?P<column>\d+):\n(?P<message>[^\n]+)",
        re.MULTILINE,
    )
    for match in easy_pattern.finditer(text):
        errors.append(
            GuiError(
                match.group("file"),
                int(match.group("line")),
                int(match.group("column")),
                match.group("message"),
            )
        )

    c_pattern = re.compile(
        r"(?P<file>[A-Za-z]:[^:\n]+|[^:\n]+):(?P<line>\d+):(?P<column>\d+):\s*"
        r"(?:(?:fatal\s+)?error|warning):\s*(?P<message>[^\n]+)",
        re.IGNORECASE,
    )
    for match in c_pattern.finditer(text):
        errors.append(
            GuiError(
                match.group("file"),
                int(match.group("line")),
                int(match.group("column")),
                match.group("message"),
            )
        )

    if not errors and "E@SY" in text and "error" in text.lower():
        first_line = next((line.strip() for line in text.splitlines() if line.strip()), text.strip())
        errors.append(GuiError("", None, None, first_line))
    return errors


def open_folder(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.startfile(path)  # type: ignore[attr-defined]
        return
    import subprocess

    command = ["open", str(path)] if sys.platform == "darwin" else ["xdg-open", str(path)]
    subprocess.Popen(command)


def open_external_path(path: Path) -> None:
    if os.name == "nt":
        os.startfile(path)  # type: ignore[attr-defined]
        return
    command = ["open", str(path)] if sys.platform == "darwin" else ["xdg-open", str(path)]
    subprocess.Popen(command)


def bundled_docs_index() -> Path:
    docs_readme = resource_path("docs/README.md")
    return docs_readme if docs_readme.exists() else resource_path("README.md")


def examples_folder_for_gui() -> Path:
    bundled_examples = resource_path("examples")
    if not is_frozen():
        return bundled_examples
    destination = examples_dir(create=True)
    if not any(destination.iterdir()) and bundled_examples.exists():
        copy_resource_tree("examples", destination)
    return destination


def safe_project_name(name: str) -> str:
    cleaned = re.sub(r"\W+", "", name)
    return cleaned or "EASYGame"


def unique_paths(paths: list[Path]) -> list[Path]:
    seen = set()
    unique = []
    for path in paths:
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def toolbar_button_width(label: str) -> int:
    return max(58, min(150, len(label) * 7 + 26))


@dataclass
class TaskResult:
    title: str
    returncode: int
    stdout: str
    stderr: str
    bytecode_path: Path | None = None
    output_tab: str = TAB_BUILD
    select_tab: str = TAB_BUILD


class EasyGuiApp:
    def __init__(self, root: Tk, initial_path: Path | None = None) -> None:
        self.root = root
        self.project_root: Path | None = None
        self.project_config: dict[str, str] = {}
        self.current_file: Path | None = None
        self.dirty = False
        self.task_queue: queue.Queue[TaskResult] = queue.Queue()

        self.root.title(f"{LANGUAGE_NAME} GUI Compiler")
        self.root.geometry("1360x860")
        self.root.minsize(980, 640)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.report_callback_exception = self._report_callback_exception
        apply_icon_theme(self.root)

        self.editor_font = ("Cascadia Mono", 11)
        self.ui_font = ("Segoe UI", 10)
        self.settings_vars = {field: StringVar() for field in CONFIG_FIELDS}
        self.run_target_mode = StringVar(value=TARGET_CURRENT)
        self.build_target_mode = StringVar(value=TARGET_PROJECT_ENTRY)
        self.target_summary_vars = {
            "current": StringVar(value="Current file: not detected"),
            "entry": StringVar(value="Project entry: not detected"),
            "active": StringVar(value="Active target: not detected"),
        }
        self.run_target_mode.trace_add("write", lambda *_args: self._update_target_summary())
        self.build_target_mode.trace_add("write", lambda *_args: self._update_target_summary())

        self._build_menu()
        self._build_toolbar()
        self._build_layout()
        self._build_status()
        self._bind_shortcuts()
        self._bind_drop_support()
        self._update_line_numbers()
        self._update_target_summary()
        self._update_title()
        self._poll_tasks()
        self.root.after(400, self.auto_register_file_associations)
        self.root.after(250, self._show_first_run_if_needed)
        if initial_path is not None:
            self.root.after(0, lambda path=initial_path: self.open_path(path))

    def _build_menu(self) -> None:
        menubar = Menu(self.root)
        file_menu = Menu(menubar, tearoff=False)
        file_menu.add_command(label="New Project", command=self._command(self.new_project))
        file_menu.add_command(label="Open Project", command=self._command(self.open_project))
        file_menu.add_command(label="Open File", accelerator="Ctrl+O", command=self._command(self.open_file))
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self._command(self.save_file))
        file_menu.add_command(label="Save As", command=self._command(self.save_file_as))
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._command(self.close))
        menubar.add_cascade(label="File", menu=file_menu)

        build_menu = Menu(menubar, tearoff=False)
        build_menu.add_command(label="Run Script", accelerator="F5", command=self._command(self.run_current))
        build_menu.add_command(label="Compile Bytecode", accelerator="F6", command=self._command(self.compile_bytecode_current))
        build_menu.add_command(label="Run Bytecode", accelerator="F7", command=self._command(self.build_current))
        build_menu.add_command(label="Package Bytecode", command=self._command(self.package_project))
        build_menu.add_command(label="Dist / Package", command=self._command(self.package_project))
        build_menu.add_command(label="Package ZIP", command=self._command(self.package_project_zip))
        build_menu.add_separator()
        build_menu.add_command(label="Setup Check", command=self._command(self.run_setup_check))
        build_menu.add_command(label="Examples Check", command=self._command(self.run_examples_check))
        build_menu.add_command(label="Release Check", command=self._command(self.run_release_check))
        build_menu.add_command(label="Doctor", command=self._command(self.run_doctor))
        menubar.add_cascade(label="Build", menu=build_menu)
        help_menu = Menu(menubar, tearoff=False)
        help_menu.add_command(label="Open Docs", command=self._command(self.open_docs))
        help_menu.add_command(label="Open Examples Folder", command=self._command(self.open_examples_folder))
        help_menu.add_command(label="Open Project Folder", command=self._command(self.open_project_folder))
        menubar.add_cascade(label="Help", menu=help_menu)
        self.root.config(menu=menubar)

    def _build_toolbar(self) -> None:
        toolbar = Frame(self.root, padx=8, pady=6)
        toolbar.pack(fill=X)
        button_rows = [
            [
                ("New Project", self.new_project),
                ("Open Project", self.open_project),
                ("Open File", self.open_file),
                ("Save", self.save_file),
                ("Save As", self.save_file_as),
                ("Run Script", self.run_current),
                ("Compile Bytecode", self.compile_bytecode_current),
                ("Run Bytecode", self.build_current),
            ],
            [
                ("Package Bytecode", self.package_project),
                ("Package ZIP", self.package_project_zip),
                ("Setup Check", self.run_setup_check),
                ("Examples Check", self.run_examples_check),
                ("Release Check", self.run_release_check),
                ("Doctor", self.run_doctor),
            ],
            [
                ("Open Docs", self.open_docs),
                ("Open Examples Folder", self.open_examples_folder),
                ("Open Project Folder", self.open_project_folder),
                ("Open Build Folder", self.open_build_folder),
                ("Open Dist Folder", self.open_dist_folder),
            ],
        ]
        for row_index, buttons in enumerate(button_rows):
            row = Frame(toolbar)
            row.pack(fill=X, pady=(0, 4 if row_index < len(button_rows) - 1 else 2))
            for label, callback in buttons:
                Button(
                    row,
                    text=label,
                    command=self._command(callback),
                    font=self.ui_font,
                    width=toolbar_button_width(label),
                ).pack(
                    side=LEFT,
                    padx=(0, 6),
                    pady=(0, 2),
                )

        target_row = Frame(toolbar)
        target_row.pack(fill=X, pady=(2, 0))
        Label(target_row, text="Script target:", font=self.ui_font).pack(side=LEFT, padx=(0, 2))
        Radiobutton(
            target_row,
            text=target_mode_control_label(TARGET_CURRENT),
            variable=self.run_target_mode,
            value=TARGET_CURRENT,
            font=self.ui_font,
        ).pack(side=LEFT)
        Radiobutton(
            target_row,
            text=target_mode_control_label(TARGET_PROJECT_ENTRY),
            variable=self.run_target_mode,
            value=TARGET_PROJECT_ENTRY,
            font=self.ui_font,
        ).pack(side=LEFT, padx=(0, 8))
        Label(target_row, text="Bytecode target:", font=self.ui_font).pack(side=LEFT, padx=(0, 2))
        Radiobutton(
            target_row,
            text=target_mode_control_label(TARGET_PROJECT_ENTRY),
            variable=self.build_target_mode,
            value=TARGET_PROJECT_ENTRY,
            font=self.ui_font,
        ).pack(side=LEFT)
        Radiobutton(
            target_row,
            text=target_mode_control_label(TARGET_CURRENT),
            variable=self.build_target_mode,
            value=TARGET_CURRENT,
            font=self.ui_font,
        ).pack(side=LEFT)

    def _build_layout(self) -> None:
        main = PanedWindow(self.root, orient=HORIZONTAL, sashrelief="raised")
        main.pack(fill=BOTH, expand=True)

        left = Frame(main)
        Label(left, text="Project", anchor=W, font=self.ui_font).pack(fill=X, padx=6, pady=(6, 2))
        project_frame = Frame(left)
        project_frame.pack(fill=BOTH, expand=True, padx=6, pady=(0, 6))
        self.project_tree = ttk.Treeview(project_frame, show="tree")
        project_scroll = Scrollbar(project_frame, orient=VERTICAL, command=self.project_tree.yview)
        self.project_tree.configure(yscrollcommand=project_scroll.set)
        self.project_tree.pack(side=LEFT, fill=BOTH, expand=True)
        project_scroll.pack(side=RIGHT, fill=Y)
        self.project_tree.bind("<Double-1>", self._open_selected_project_item)
        Label(left, text="Assets", anchor=W, font=self.ui_font).pack(fill=X, padx=6, pady=(4, 2))
        asset_frame = Frame(left)
        asset_frame.pack(fill=BOTH, expand=False, padx=6, pady=(0, 4))
        self.asset_tree = ttk.Treeview(asset_frame, show="tree", height=8)
        asset_scroll = Scrollbar(asset_frame, orient=VERTICAL, command=self.asset_tree.yview)
        self.asset_tree.configure(yscrollcommand=asset_scroll.set)
        self.asset_tree.pack(side=LEFT, fill=BOTH, expand=True)
        asset_scroll.pack(side=RIGHT, fill=Y)
        asset_buttons = Frame(left)
        asset_buttons.pack(fill=X, padx=6, pady=(0, 6))
        Button(asset_buttons, text="Refresh Assets", command=self._command(self.refresh_assets), font=self.ui_font).pack(fill=X)
        Button(asset_buttons, text='Insert asset("...")', command=self._command(self.insert_selected_asset), font=self.ui_font).pack(fill=X)
        Button(asset_buttons, text='Copy asset("...")', command=self._command(self.copy_selected_asset), font=self.ui_font).pack(fill=X)
        Button(asset_buttons, text="Open Assets Folder", command=self._command(self.open_assets_folder), font=self.ui_font).pack(fill=X)

        center = PanedWindow(main, orient=VERTICAL, sashrelief="raised")
        editor_outer = Frame(center)
        self.file_label = Label(editor_outer, text="No file open", anchor=W, font=self.ui_font)
        self.file_label.pack(fill=X, padx=6, pady=(6, 2))
        editor_frame = Frame(editor_outer)
        editor_frame.pack(fill=BOTH, expand=True, padx=6, pady=(0, 6))
        self.line_numbers = Text(
            editor_frame,
            width=5,
            padx=4,
            takefocus=0,
            border=0,
            state="disabled",
            font=self.editor_font,
        )
        style_text_widget(self.line_numbers, subtle=True)
        self.editor = Text(editor_frame, wrap="none", undo=True, font=self.editor_font, padx=8, pady=6)
        style_text_widget(self.editor)
        self.editor_scrollbar = Scrollbar(editor_frame, orient=VERTICAL, command=self._editor_yview)
        editor_x = Scrollbar(editor_frame, orient=HORIZONTAL, command=self.editor.xview)
        self.editor.configure(yscrollcommand=self._editor_yscroll, xscrollcommand=editor_x.set)
        self.line_numbers.pack(side=LEFT, fill=Y)
        self.editor.pack(side=LEFT, fill=BOTH, expand=True)
        self.editor_scrollbar.pack(side=RIGHT, fill=Y)
        editor_x.pack(side="bottom", fill=X)
        self.editor.bind("<<Modified>>", self._mark_dirty)
        self.editor.bind("<KeyRelease>", lambda event: self._update_line_numbers())
        self.editor.bind("<MouseWheel>", lambda event: self.root.after_idle(self._update_line_numbers))
        self.editor.bind("<ButtonRelease-1>", lambda event: self.root.after_idle(self._update_line_numbers))

        bottom = Frame(center)
        summary = Frame(bottom)
        summary.pack(fill=X, padx=6, pady=(6, 2))
        for key in ("current", "entry", "active"):
            Label(
                summary,
                textvariable=self.target_summary_vars[key],
                anchor=W,
                font=self.ui_font,
            ).pack(fill=X)
        self.bottom_tabs = ttk.Notebook(bottom)
        self.build_output = self._tab_text("Build Output")
        self.error_tree = self._error_tab()
        self.bytecode_preview = self._tab_text("Bytecode Preview")
        self.doctor_output = self._tab_text("Doctor")
        self.bottom_tabs.pack(fill=BOTH, expand=True)
        center.add(editor_outer, minsize=360)
        center.add(bottom, minsize=180)

        right = Frame(main)
        Label(right, text="Project Settings", anchor=W, font=self.ui_font).pack(fill=X, padx=8, pady=(8, 4))
        for field in CONFIG_FIELDS:
            Label(right, text=field, anchor=W, font=self.ui_font).pack(fill=X, padx=8)
            Entry(right, textvariable=self.settings_vars[field], font=self.ui_font).pack(fill=X, padx=8, pady=(0, 6))
        Button(right, text="Save easyconfig.json", command=self._command(self.save_settings), font=self.ui_font).pack(
            fill=X,
            padx=8,
            pady=(4, 8),
        )
        Button(
            right,
            text="Set Current File as Project Entry",
            command=self._command(self.set_current_file_as_project_entry),
            font=self.ui_font,
        ).pack(fill=X, padx=8, pady=(0, 8))

        main.add(left, minsize=190)
        main.add(center, minsize=520)
        main.add(right, minsize=260)

    def _tab_text(self, name: str) -> Text:
        frame = Frame(self.bottom_tabs)
        text = Text(frame, wrap="word", height=10, font=self.editor_font, state="disabled", padx=8, pady=8)
        style_text_widget(text)
        scroll = Scrollbar(frame, orient=VERTICAL, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)
        self.bottom_tabs.add(frame, text=name)
        return text

    def _error_tab(self) -> ttk.Treeview:
        frame = Frame(self.bottom_tabs)
        columns = ("file", "line", "column", "message")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=8)
        for column, width in {"file": 220, "line": 60, "column": 70, "message": 520}.items():
            tree.heading(column, text=column.title())
            tree.column(column, width=width, anchor=W)
        scroll = Scrollbar(frame, orient=VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)
        tree.bind("<Double-1>", self._jump_to_selected_error)
        self.bottom_tabs.add(frame, text="Errors")
        return tree

    def _build_status(self) -> None:
        self.status = Label(self.root, text="Ready", anchor=W, padx=8, font=self.ui_font)
        self.status.pack(fill=X)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-s>", lambda event: self._safe_call(self.save_file))
        self.root.bind("<Control-o>", lambda event: self._safe_call(self.open_file))
        self.root.bind("<F5>", lambda event: self._safe_call(self.run_current))
        self.root.bind("<F6>", lambda event: self._safe_call(self.compile_bytecode_current))
        self.root.bind("<F7>", lambda event: self._safe_call(self.build_current))

    def _bind_drop_support(self) -> None:
        drop_register = getattr(self.root, "drop_target_register", None)
        dnd_bind = getattr(self.root, "dnd_bind", None)
        if not callable(drop_register) or not callable(dnd_bind):
            return
        try:
            drop_register("DND_Files")
            dnd_bind("<<Drop>>", self._handle_drop_event)
        except Exception:
            log_info("Drag/drop registration is not available in this Tk build.")

    def _handle_drop_event(self, event) -> None:
        data = getattr(event, "data", "")
        for raw_path in self.root.tk.splitlist(data):
            path = Path(raw_path)
            if classify_easy_file(path) is not None:
                self.open_path(path)
                return
        self._show_error(f"Drop a {SOURCE_EXTENSION} or {BYTECODE_EXTENSION} file.")

    def new_project(self) -> None:
        default_projects = projects_dir(create=True)
        directory = filedialog.askdirectory(
            title="Create E@SY project",
            initialdir=str(default_projects),
        )
        if not directory:
            return
        project_dir = Path(directory)
        template = simpledialog.askstring(
            LANGUAGE_NAME,
            f"Template ({', '.join(template_names())})",
            initialvalue="blank",
        )
        if template is None:
            return
        template = template.strip() or "blank"
        try:
            config = create_default_project(project_dir, template=template)
        except EasyLangError as error:
            self._show_error(str(error))
            return
        self.load_project(project_dir, config)
        self.open_path(project_dir / config["entry"])
        self._append_text(
            self.build_output,
            f"{LANGUAGE_NAME} project created: {project_dir} using template '{template}'\n",
        )

    def open_project(self) -> None:
        directory = filedialog.askdirectory(title="Open E@SY project")
        if not directory:
            return
        project_dir = Path(directory)
        config_path = project_dir / CONFIG_FILENAME
        if not config_path.exists():
            create = messagebox.askyesno(
                LANGUAGE_NAME,
                f"No {CONFIG_FILENAME} found. Create a default E@SY project here?",
            )
            if not create:
                self._show_error(f"Missing {CONFIG_FILENAME} in {project_dir}.")
                return
            config = create_default_project(project_dir)
        else:
            try:
                config = load_project_config_json(project_dir)
            except (OSError, json.JSONDecodeError, ValueError) as error:
                self._show_error(str(error))
                return
        self.load_project(project_dir, config)
        entry = configured_entry_path(project_dir, config)
        if entry.exists():
            self.open_path(entry)

    def load_project(self, project_root: Path, config: dict[str, str] | None = None) -> None:
        self.project_root = project_root
        self.project_config = config if config is not None else load_project_config_json(project_root)
        self._load_settings(self.project_config)
        self.refresh_project_tree()
        self.refresh_asset_tree()
        self._update_target_summary()
        self._set_status(f"Project loaded: {project_root}")

    def refresh_project_tree(self) -> None:
        self.project_tree.delete(*self.project_tree.get_children())
        if self.project_root is None:
            return
        root_id = self.project_tree.insert("", END, text=str(self.project_root), open=True, values=(str(self.project_root),))
        for path in discover_project_items(self.project_root, self.project_config):
            label = relative_project_path(self.project_root, path)
            self.project_tree.insert(root_id, END, text=label, values=(str(path),))

    def refresh_assets(self) -> None:
        asset_root = self._assets_folder_path()
        if asset_root is not None and not asset_root.exists():
            create = messagebox.askyesno(
                LANGUAGE_NAME,
                f"Assets folder does not exist:\n{asset_root}\n\nCreate it now?",
            )
            if create:
                asset_root.mkdir(parents=True, exist_ok=True)
        self.refresh_asset_tree()

    def refresh_asset_tree(self) -> None:
        if not hasattr(self, "asset_tree"):
            return
        self.asset_tree.delete(*self.asset_tree.get_children())
        asset_root = self._assets_folder_path()
        scan = scan_asset_folder(asset_root)
        if asset_root is None:
            self.asset_tree.insert("", END, text="No assets folder configured", values=("", ""))
            return
        root_id = self.asset_tree.insert("", END, text=str(asset_root), open=True, values=("", ""))
        if not scan.exists:
            self.asset_tree.insert(root_id, END, text="Missing assets folder", values=("", ""))
            return
        for group in ASSET_GROUPS:
            files = scan.groups[group]
            group_id = self.asset_tree.insert(root_id, END, text=f"{group} ({len(files)})", open=bool(files), values=("", ""))
            for asset in files:
                label = asset.relative_path if asset.supported else f"{asset.relative_path} (unsupported)"
                self.asset_tree.insert(group_id, END, text=label, values=(str(asset.path), asset.relative_path))

    def insert_selected_asset(self) -> None:
        reference = self._selected_asset_reference()
        if reference is None:
            self._show_error("Select a supported asset first.")
            return
        self.editor.insert("insert", reference)
        self.dirty = True
        self._update_editor_labels()

    def copy_selected_asset(self) -> None:
        reference = self._selected_asset_reference()
        if reference is None:
            self._show_error("Select a supported asset first.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(reference)
        self._append_text(self.build_output, f"Copied {reference}\n")

    def open_assets_folder(self) -> None:
        asset_root = self._assets_folder_path()
        if asset_root is None:
            self._show_error("Configure an assets folder first.")
            return
        if not asset_root.exists():
            create = messagebox.askyesno(
                LANGUAGE_NAME,
                f"Assets folder does not exist:\n{asset_root}\n\nCreate it now?",
            )
            if not create:
                return
            asset_root.mkdir(parents=True, exist_ok=True)
            self.refresh_asset_tree()
        open_folder(asset_root)

    def open_file(self) -> None:
        if not self._confirm_discard_changes():
            return
        filename = filedialog.askopenfilename(
            title="Open E@SY file",
            filetypes=open_file_dialog_filters(),
        )
        if filename:
            self.open_path(Path(filename))

    def open_path(self, path: Path) -> None:
        file_kind = classify_easy_file(path)
        if file_kind == "bytecode":
            self.open_bytecode_file(path)
            return
        if file_kind != "source":
            self._show_error(f"Unsupported file type: {path}. Open a {SOURCE_EXTENSION} or {BYTECODE_EXTENSION} file.")
            return
        if not self._confirm_discard_changes():
            return
        if path.is_dir():
            return
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            self._show_error(f"Could not open {path}: {error}")
            return
        self.current_file = path
        self.editor.delete("1.0", END)
        self.editor.insert("1.0", text)
        self.editor.edit_modified(False)
        self.dirty = False
        if self.project_root is None:
            project_root = resolve_project_root(path, None)
            if project_root is not None:
                self.load_project(project_root)
        self._update_editor_labels()
        self._update_target_summary()
        self._update_line_numbers()

    def open_bytecode_file(self, path: Path) -> None:
        if not path.exists():
            self._show_error(f"Compiled file does not exist: {path}")
            return
        try:
            load_bytecode(path)
        except EasyLangError as error:
            self._show_error(str(error))
            return
        self._start_task(
            "Open Compiled File",
            lambda path=path: compiler_main.exec_bytecode_file(path),
            bytecode_path=path,
            clear_output=True,
        )

    def save_file(self) -> bool:
        if self.current_file is None:
            return self.save_file_as()
        return self._write_current_file(self.current_file)

    def save_file_as(self) -> bool:
        filename = filedialog.asksaveasfilename(
            title="Save E@SY source",
            defaultextension=SOURCE_EXTENSION,
            filetypes=save_source_dialog_filters(),
        )
        if not filename:
            return False
        path = Path(filename)
        if path.suffix.lower() != SOURCE_EXTENSION:
            path = path.with_suffix(SOURCE_EXTENSION)
        return self._write_current_file(path)

    def save_settings(self) -> None:
        project_root = self._resolved_project_root()
        if project_root is None:
            self._show_error(missing_project_config_message(self.current_file, self.project_root))
            return
        config = dict(self.project_config)
        config.update({field: self.settings_vars[field].get().strip() for field in CONFIG_FIELDS})
        save_project_config(project_root, config)
        self._set_project_context(project_root, config)
        self.project_config = config
        self.refresh_project_tree()
        self._update_target_summary()
        self._append_text(self.build_output, f"Saved {project_root / CONFIG_FILENAME}\n")

    def set_current_file_as_project_entry(self) -> None:
        if self.current_file is None or self.current_file.suffix.lower() != SOURCE_EXTENSION:
            self._show_error("Open a .easy file before setting the project entry.")
            return
        project_root = self._resolved_project_root()
        if project_root is None:
            self._show_error(missing_project_config_message(self.current_file, self.project_root))
            return
        config = self._load_project_config_for_root(project_root)
        if config is None:
            return
        try:
            updated = config_with_current_file_as_entry(project_root, self.current_file, config)
        except ValueError as error:
            self._show_error(str(error))
            return
        answer = messagebox.askyesno(
            LANGUAGE_NAME,
            f"Set {self.current_file} as the project entry and save {CONFIG_FILENAME}?",
        )
        if not answer:
            return
        save_project_config(project_root, updated)
        self.settings_vars["entry"].set(updated["entry"])
        self._set_project_context(project_root, updated)
        self._append_text(
            self.build_output,
            f"Project entry set to {configured_entry_path(project_root, updated)}\n",
        )

    def auto_register_file_associations(self) -> None:
        try:
            message = register_platform_file_associations()
        except Exception as error:
            self._append_text(
                self.build_output,
                f"{LANGUAGE_NAME} warning: Could not register file associations automatically: {error}\n",
            )
            return
        self._append_text(self.build_output, f"{message}\n")
        self._set_status("File associations ready")

    def run_current(self) -> None:
        path = self._prepare_current_source(self.run_target_mode.get())
        if path is None:
            return
        self._start_task("Run Script", lambda path=path: run_script_action(path), bytecode=False)

    def compile_bytecode_current(self) -> None:
        path = self._target_source_path(self.build_target_mode.get())
        if path is None:
            return
        if not self._save_if_modified():
            return
        project_root = self._resolved_project_root()
        project_config: dict[str, str] = {}
        compiler_config = None
        if project_root is not None:
            loaded_config = self._load_project_config_for_root(project_root)
            if loaded_config is None:
                return
            project_config = loaded_config
            compiler_config = self._compiler_config_for_project(project_root)
            if compiler_config is None:
                return
        bytecode_path = bytecode_path_for_source(path, project_root, project_config)
        self._start_task(
            "Compile Bytecode",
            lambda path=path, bytecode_path=bytecode_path, compiler_config=compiler_config: (
                print(f"Source file: {path}")
                or print(f"Bytecode file: {bytecode_path}")
                or (
                    0
                    if compiler_main.compile_bytecode_file(
                        path,
                        bytecode_path,
                        config=compiler_config,
                    )
                    is not None
                    else 1
                )
            ),
            bytecode=True,
            bytecode_path=bytecode_path,
        )

    def build_current(self) -> None:
        plan = self._build_plan()
        if plan is None:
            return
        if not self._save_if_modified():
            return
        bytecode_path = (
            bytecode_path_for_entry(plan.project_root, self.project_config)
            if plan.uses_project_entry and plan.project_root is not None
            else bytecode_path_for_source(plan.source_path, plan.project_root, self.project_config)
        )
        self._start_task(
            "Run Bytecode",
            lambda plan=plan: (
                print(format_build_plan(plan))
                or run_build_plan(plan)
                or compiler_main.exec_bytecode_file(plan.output_exe)
            ),
            bytecode=True,
            bytecode_path=bytecode_path,
        )

    def build_and_run_game(self) -> None:
        plan = self._build_plan()
        if plan is None:
            return
        if not self._save_if_modified():
            return
        bytecode_path = (
            bytecode_path_for_entry(plan.project_root, self.project_config)
            if plan.uses_project_entry and plan.project_root is not None
            else bytecode_path_for_source(plan.source_path, plan.project_root, self.project_config)
        )
        self._start_task(
            "Run Bytecode",
            lambda plan=plan: build_and_run_game_action(plan),
            bytecode=True,
            bytecode_path=bytecode_path,
        )

    def package_project(self) -> None:
        project_root = self._resolved_project_root()
        if project_root is None:
            self._show_error(missing_project_config_message(self.current_file, self.project_root))
            return
        if not self._save_if_modified():
            return
        self._start_task(
            "Dist / Package",
            lambda project_root=project_root: compiler_main.dist_project(project_root),
            clear_output=False,
        )

    def package_project_zip(self) -> None:
        project_root = self._resolved_project_root()
        if project_root is None:
            self._show_error(missing_project_config_message(self.current_file, self.project_root))
            return
        if not self._save_if_modified():
            return
        self._start_task(
            "Package ZIP",
            lambda project_root=project_root: compiler_main.dist_project(project_root, zip_release=True),
            clear_output=False,
        )

    def run_setup_check(self) -> None:
        start = self._resolved_project_root() or self.current_file or Path.cwd()
        self._start_task(
            "Setup Check",
            lambda start=start: compiler_main.setup_check_command(start),
            clear_output=False,
        )

    def run_examples_check(self) -> None:
        self._start_task(
            "Examples Check",
            lambda: compiler_main.examples_check_command(),
            clear_output=False,
        )

    def run_release_check(self) -> None:
        self._start_task(
            "Release Check",
            lambda: compiler_main.release_check_command(),
            clear_output=False,
        )

    def run_doctor(self) -> None:
        current_file = self.current_file
        opened_project_root = self.project_root
        project_root = resolve_project_root(current_file, opened_project_root)
        doctor_start = project_root or current_file or Path.cwd()

        def action() -> int:
            print(gui_doctor_report(current_file, opened_project_root))
            print()
            return compiler_main.doctor(doctor_start)

        self._start_task("Doctor", action, clear_output=True)

    def open_docs(self) -> None:
        open_external_path(bundled_docs_index())

    def open_examples_folder(self) -> None:
        try:
            open_folder(examples_folder_for_gui())
        except OSError as error:
            self._show_error(f"Could not open examples folder: {error}")

    def open_project_folder(self) -> None:
        project_root = self._resolved_project_root()
        if project_root is None:
            self._show_error(missing_project_config_message(self.current_file, self.project_root))
            return
        open_folder(project_root)

    def open_build_folder(self) -> None:
        project_root = self._resolved_project_root()
        if project_root is None:
            open_folder(Path("build"))
            return
        project_config = self._load_project_config_for_root(project_root)
        if project_config is None:
            return
        open_folder(configured_build_dir(project_root, project_config))

    def open_dist_folder(self) -> None:
        project_root = self._resolved_project_root()
        if project_root is None:
            open_folder(Path("dist"))
            return
        project_config = self._load_project_config_for_root(project_root)
        if project_config is None:
            return
        open_folder(configured_dist_dir(project_root, project_config))

    def _show_first_run_if_needed(self) -> None:
        if not should_show_first_run():
            return
        mark_first_run_seen()
        dialog = Toplevel(self.root)
        dialog.title(f"Welcome to {LANGUAGE_NAME}")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        Label(dialog, text=f"Welcome to {LANGUAGE_NAME}", font=("Segoe UI", 14, "bold")).pack(
            padx=18,
            pady=(16, 8),
            anchor=W,
        )
        Label(
            dialog,
            justify=LEFT,
            text=(
                "This is alpha software.\n"
                "E@SY now compiles directly to .easyc bytecode.\n"
                "Game windows are not supported by the bytecode VM yet."
            ),
            font=self.ui_font,
        ).pack(padx=18, pady=(0, 12), anchor=W)
        buttons = Frame(dialog)
        buttons.pack(fill=X, padx=18, pady=(0, 16))

        def run_and_close(callback) -> None:
            dialog.destroy()
            self._safe_call(callback)

        Button(
            buttons,
            text="Create Sprite Project",
            command=lambda: run_and_close(self._first_run_create_sprite_project),
            font=self.ui_font,
        ).pack(fill=X, pady=2)
        Button(
            buttons,
            text="Open Example",
            command=lambda: run_and_close(self.open_examples_folder),
            font=self.ui_font,
        ).pack(fill=X, pady=2)
        Button(
            buttons,
            text="Run Setup Check",
            command=lambda: run_and_close(self.run_setup_check),
            font=self.ui_font,
        ).pack(fill=X, pady=2)
        Button(
            buttons,
            text="Open Docs",
            command=lambda: run_and_close(self.open_docs),
            font=self.ui_font,
        ).pack(fill=X, pady=2)
        Button(buttons, text="Close", command=dialog.destroy, font=self.ui_font).pack(fill=X, pady=(8, 2))

    def _first_run_create_sprite_project(self) -> None:
        directory = filedialog.askdirectory(
            title="Create E@SY sprite project",
            initialdir=str(projects_dir(create=True)),
        )
        if not directory:
            return
        project_dir = Path(directory)
        try:
            config = create_default_project(project_dir, template="sprite")
        except EasyLangError as error:
            self._show_error(str(error))
            return
        self.load_project(project_dir, config)
        self.open_path(project_dir / config["entry"])

    def close(self) -> None:
        if self._confirm_discard_changes():
            self.root.destroy()

    def _start_task(
        self,
        title: str,
        action,
        *,
        bytecode: bool = False,
        bytecode_path: Path | None = None,
        clear_output: bool = False,
    ) -> None:
        routing = output_routing_for_action(title)
        output_widget = self._tab_widget(routing.output_tab)
        if clear_output:
            self._set_text(output_widget, "")
        self._select_output_tab(routing.output_tab)
        self._set_status(f"{title} running...")
        self._append_text(output_widget, f"\n== {title} ==\n")
        expected_bytecode_path = bytecode_path if bytecode_path is not None else (
            self._expected_bytecode_path() if bytecode else None
        )

        def worker() -> None:
            stdout = io.StringIO()
            stderr = io.StringIO()
            returncode = 1
            try:
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    returncode = action()
            except Exception as error:
                stderr.write(f"{LANGUAGE_NAME} GUI error: {error}\n")
                stderr.write("".join(traceback.format_exception(type(error), error, error.__traceback__)))
            self.task_queue.put(
                TaskResult(
                    title,
                    returncode,
                    stdout.getvalue(),
                    stderr.getvalue(),
                    expected_bytecode_path,
                    routing.output_tab,
                    routing.select_tab,
                )
            )

        threading.Thread(target=worker, daemon=True).start()

    def _poll_tasks(self) -> None:
        try:
            while True:
                result = self.task_queue.get_nowait()
                self._finish_task(result)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_tasks)

    def _finish_task(self, result: TaskResult) -> None:
        text = result.stdout + result.stderr
        target = self._tab_widget(result.output_tab)
        if text:
            self._append_text(target, text)
            if result.title == "Doctor" and result.returncode != 0:
                self._append_text(self.build_output, text)
        errors = parse_compiler_errors(text)
        self._set_errors(errors)
        final_tab = result.select_tab
        if result.bytecode_path is not None and result.bytecode_path.exists():
            self._load_bytecode_preview(result.bytecode_path)
        elif final_tab == TAB_BYTECODE:
            final_tab = result.output_tab
        self._select_output_tab(final_tab)
        self.refresh_project_tree()
        if result.title == "Doctor":
            status = "Doctor finished - see Doctor tab" if result.returncode == 0 else "Doctor failed - see Doctor tab"
        else:
            status = f"{result.title} {'finished' if result.returncode == 0 else 'failed'}"
        self._set_status(status)

    def _prepare_current_source(self, target_mode: str) -> Path | None:
        path = self._target_source_path(target_mode)
        if path is None:
            return None
        if not self._save_if_modified():
            return None
        return path

    def _target_source_path(self, target_mode: str = TARGET_CURRENT) -> Path | None:
        project_root = self._resolved_project_root()
        if project_root is not None:
            project_config = self._load_project_config_for_root(project_root)
            if project_config is None:
                return None
            path = select_action_source(self.current_file, project_root, target_mode, project_config)
        else:
            path = select_action_source(self.current_file, None, target_mode)
        if path is not None:
            return path
        self._show_error("Open a .easy file or configure a project entry file first.")
        return None

    def _build_plan(self) -> BuildPlan | None:
        try:
            plan = build_plan_for_action(self.current_file, self.project_root, self.build_target_mode.get())
        except (EasyLangError, OSError, json.JSONDecodeError, ValueError) as error:
            self._show_error(str(error))
            return None
        if plan is None:
            self._show_error("Open a .easy file or project first.")
            return None
        if plan.project_root is not None:
            config = self._load_project_config_for_root(plan.project_root)
            if config is None:
                return None
        return plan

    def _tab_widget(self, tab: str) -> Text:
        if tab == TAB_DOCTOR:
            return self.doctor_output
        if tab == TAB_BYTECODE:
            return self.bytecode_preview
        return self.build_output

    def _select_output_tab(self, tab: str) -> None:
        index_by_tab = {
            TAB_BUILD: 0,
            TAB_ERRORS: 1,
            TAB_BYTECODE: 2,
            TAB_DOCTOR: 3,
        }
        index = index_by_tab.get(tab, 0)
        with contextlib.suppress(Exception):
            self.bottom_tabs.select(index)

    def _expected_bytecode_path(self) -> Path | None:
        source = select_action_source(
            self.current_file,
            self.project_root,
            self.build_target_mode.get(),
            self.project_config,
        )
        if source is None:
            return None
        project_root = self._resolved_project_root()
        project_config = self.project_config if project_root is not None else {}
        return bytecode_path_for_source(source, project_root, project_config)

    def _load_bytecode_preview(self, path: Path) -> None:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            self._append_text(self.build_output, f"{LANGUAGE_NAME} error: Could not read {path}: {error}\n")
            return
        self._set_text(self.bytecode_preview, text)

    def _save_if_modified(self) -> bool:
        if self.dirty or self.current_file is None:
            return self.save_file()
        return True

    def _write_current_file(self, path: Path) -> bool:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")
        except OSError as error:
            self._show_error(f"Could not save {path}: {error}")
            return False
        self.current_file = path
        self.dirty = False
        self.editor.edit_modified(False)
        self._update_editor_labels()
        self._update_target_summary()
        self.refresh_project_tree()
        self.refresh_asset_tree()
        self._set_status(f"Saved {path}")
        return True

    def _resolved_project_root(self) -> Path | None:
        return resolve_project_root(self.current_file, self.project_root)

    def _load_project_config_for_root(self, project_root: Path) -> dict[str, str] | None:
        try:
            config = load_project_config_json(project_root)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            self._show_error(f"Could not load {project_root / CONFIG_FILENAME}: {error}")
            return None
        self._set_project_context(project_root, config)
        return config

    def _resolved_project_context(self) -> tuple[Path | None, dict[str, str]]:
        project_root = self._resolved_project_root()
        if project_root is None:
            return None, {}
        config = self._load_project_config_for_root(project_root)
        if config is None:
            return project_root, {}
        return project_root, config

    def _compiler_config_for_project(self, project_root: Path | None):
        if project_root is None:
            return None
        try:
            return load_config(project_root)
        except EasyLangError as error:
            self._show_error(str(error))
            return None

    def _set_project_context(self, project_root: Path, config: dict[str, str]) -> None:
        changed = self.project_root is None or self.project_root.resolve() != project_root.resolve()
        self.project_root = project_root
        self.project_config = config
        self._load_settings(config)
        if changed:
            self._update_title()
        self.refresh_project_tree()
        self.refresh_asset_tree()
        self._update_target_summary()

    def _assets_folder_path(self) -> Path | None:
        project_root = self._resolved_project_root()
        if project_root is None:
            return None
        config = self.project_config or {}
        return resolve_project_path(project_root, config.get("assets")) or (project_root / "assets")

    def _selected_asset_reference(self) -> str | None:
        selected = self.asset_tree.selection()
        if not selected:
            return None
        values = self.asset_tree.item(selected[0], "values")
        if not values or not values[0]:
            return None
        asset_root = self._assets_folder_path()
        if asset_root is None:
            return None
        try:
            return asset_reference_for_path(asset_root, Path(values[0]))
        except ValueError:
            return None

    def _update_target_summary(self) -> None:
        if not hasattr(self, "target_summary_vars"):
            return
        try:
            lines = target_summary_lines(
                self.current_file,
                self.project_root,
                self.run_target_mode.get(),
                self.build_target_mode.get(),
                self.project_config,
            )
        except (OSError, json.JSONDecodeError, ValueError):
            lines = {
                "current": f"Current file: {_display_path(self.current_file)}",
                "entry": "Project entry: not detected",
                "active": (
                    "Active target: "
                    f"Run Script -> {target_mode_description(self.run_target_mode.get())}; "
                    f"Bytecode -> {target_mode_description(self.build_target_mode.get())}"
                ),
            }
        for key, text in lines.items():
            self.target_summary_vars[key].set(text)

    def _load_settings(self, config: dict[str, str]) -> None:
        for field in CONFIG_FIELDS:
            self.settings_vars[field].set(config.get(field, ""))

    def _find_config_for_file(self, path: Path) -> Path | None:
        project_root = resolve_project_root(path, None)
        return project_root / CONFIG_FILENAME if project_root is not None else None

    def _open_selected_project_item(self, event=None) -> None:
        selected = self.project_tree.selection()
        if not selected:
            return
        values = self.project_tree.item(selected[0], "values")
        if values:
            self.open_path(Path(values[0]))

    def _jump_to_selected_error(self, event=None) -> None:
        selected = self.error_tree.selection()
        if not selected:
            return
        file_name, line, _column, _message = self.error_tree.item(selected[0], "values")
        if file_name:
            path = Path(file_name)
            if path.exists():
                self.open_path(path)
        if line:
            self.editor.mark_set("insert", f"{line}.0")
            self.editor.see(f"{line}.0")
            self.editor.focus_set()

    def _set_errors(self, errors: list[GuiError]) -> None:
        self.error_tree.delete(*self.error_tree.get_children())
        for error in errors:
            self.error_tree.insert(
                "",
                END,
                values=(
                    error.file,
                    "" if error.line is None else str(error.line),
                    "" if error.column is None else str(error.column),
                    error.message,
                ),
            )

    def _mark_dirty(self, event=None) -> None:
        if self.editor.edit_modified():
            self.dirty = True
            self.editor.edit_modified(False)
            self._update_editor_labels()
            self._update_line_numbers()

    def _editor_yview(self, *args) -> None:
        self.editor.yview(*args)
        self.line_numbers.yview(*args)

    def _editor_yscroll(self, first: str, last: str) -> None:
        self.editor_scrollbar.set(first, last)
        self.line_numbers.yview_moveto(first)
        self._update_line_numbers()

    def _update_line_numbers(self) -> None:
        if not hasattr(self, "line_numbers"):
            return
        line_count = int(self.editor.index("end-1c").split(".")[0])
        numbers = "\n".join(str(index) for index in range(1, line_count + 1))
        self.line_numbers.configure(state="normal")
        self.line_numbers.delete("1.0", END)
        self.line_numbers.insert("1.0", numbers)
        self.line_numbers.configure(state="disabled")

    def _update_editor_labels(self) -> None:
        marker = "*" if self.dirty else ""
        path = str(self.current_file) if self.current_file is not None else "No file open"
        self.file_label.configure(text=f"{marker}{path}")
        self._update_title()

    def _update_title(self) -> None:
        project = f" - {self.project_root}" if self.project_root is not None else ""
        self.root.title(f"{LANGUAGE_NAME} GUI Compiler{project}")

    def _append_text(self, widget: Text, text: str) -> None:
        widget.configure(state="normal")
        widget.insert(END, text)
        widget.see(END)
        widget.configure(state="disabled")

    def _set_text(self, widget: Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", END)
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def _show_error(self, message: str) -> None:
        display = message if message.lstrip().startswith(f"{LANGUAGE_NAME} error:") else f"{LANGUAGE_NAME} error: {message}"
        self._append_text(self.build_output, f"{display}\n")
        self._set_status("Error")
        with contextlib.suppress(Exception):
            messagebox.showerror(LANGUAGE_NAME, display)

    def _set_status(self, text: str) -> None:
        self.status.configure(text=text)

    def _confirm_discard_changes(self) -> bool:
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel(
            f"Unsaved {LANGUAGE_NAME} changes",
            "Save changes before continuing?",
        )
        if answer is None:
            return False
        if answer:
            return self.save_file()
        return True

    def _command(self, callback):
        return lambda: self._safe_call(callback)

    def _safe_call(self, callback) -> None:
        try:
            callback()
        except Exception as error:
            self._handle_exception(error)

    def _report_callback_exception(self, exc_type, exc_value, exc_traceback) -> None:
        self._handle_exception(exc_value, exc_traceback)

    def _handle_exception(self, error: Exception, trace=None) -> None:
        log_exception("GUI error: %s", error)
        text = f"{LANGUAGE_NAME} GUI error: {error}\n"
        text += "".join(traceback.format_exception(type(error), error, trace or error.__traceback__))
        self._append_text(self.build_output, text)
        self._set_errors(parse_compiler_errors(text))
        self._set_status("GUI error")
        with contextlib.suppress(Exception):
            messagebox.showerror(LANGUAGE_NAME, f"{LANGUAGE_NAME} GUI error:\n{error}")


def launch_gui(initial_path: Path | None = None) -> int:
    log_info("GUI startup")
    try:
        root = Tk()
    except Exception as error:
        log_exception("GUI failed to create Tk root: %s", error)
        print(f"{LANGUAGE_NAME} GUI error: {error}", file=sys.stderr)
        return 1

    try:
        EasyGuiApp(root, initial_path)
    except Exception as error:
        log_exception("GUI startup failed: %s", error)
        print(f"{LANGUAGE_NAME} GUI error: {error}", file=sys.stderr)
        traceback.print_exception(type(error), error, error.__traceback__, file=sys.stderr)
        with contextlib.suppress(Exception):
            messagebox.showerror(LANGUAGE_NAME, f"{LANGUAGE_NAME} GUI error:\n{error}")
        with contextlib.suppress(Exception):
            root.destroy()
        return 1

    root.mainloop()
    return 0
