from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import LANGUAGE_NAME


TEXTURE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tga", ".qoi"}
FONT_EXTENSIONS = {".ttf", ".otf", ".fnt"}
SOUND_EXTENSIONS = {".wav", ".ogg", ".mp3", ".qoa", ".flac"}
MUSIC_EXTENSIONS = {".ogg", ".mp3", ".wav", ".flac", ".xm", ".mod", ".qoa"}
TILEMAP_EXTENSIONS = {".csv", ".txt"}
SUPPORTED_EXTENSIONS = TEXTURE_EXTENSIONS | FONT_EXTENSIONS | SOUND_EXTENSIONS | MUSIC_EXTENSIONS | TILEMAP_EXTENSIONS

ASSET_LOADER_EXTENSIONS = {
    "load_texture": TEXTURE_EXTENSIONS,
    "load_spritesheet": TEXTURE_EXTENSIONS,
    "load_font": FONT_EXTENSIONS,
    "load_sound": SOUND_EXTENSIONS,
    "load_music": MUSIC_EXTENSIONS,
    "load_tilemap": TILEMAP_EXTENSIONS,
}

ASSET_GROUPS = ("Textures", "Sprite sheets", "Tilemaps", "Fonts", "Sounds", "Music", "Other")


@dataclass(frozen=True)
class AssetFile:
    path: Path
    relative_path: str
    group: str
    supported: bool


@dataclass
class AssetScan:
    assets_root: Path | None
    exists: bool
    groups: dict[str, list[AssetFile]] = field(
        default_factory=lambda: {group: [] for group in ASSET_GROUPS}
    )

    @property
    def texture_count(self) -> int:
        return len(self.groups["Textures"]) + len(self.groups["Sprite sheets"])

    @property
    def font_count(self) -> int:
        return len(self.groups["Fonts"])

    @property
    def tilemap_count(self) -> int:
        return len(self.groups["Tilemaps"])

    @property
    def sound_count(self) -> int:
        return len(self.groups["Sounds"])

    @property
    def music_count(self) -> int:
        return len(self.groups["Music"])

    @property
    def unsupported_count(self) -> int:
        return len(self.groups["Other"])

    @property
    def supported_files(self) -> list[AssetFile]:
        files: list[AssetFile] = []
        for group in ASSET_GROUPS:
            if group != "Other":
                files.extend(self.groups[group])
        return files

    @property
    def unsupported_files(self) -> list[AssetFile]:
        return list(self.groups["Other"])


def normalize_asset_path(raw_path: str) -> str:
    normalized = raw_path.replace("\\", "/")
    if not normalized or normalized.startswith("/"):
        raise ValueError("asset(path) must be a relative path inside the asset folder.")
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    if not parts:
        raise ValueError("asset(path) must be a relative path inside the asset folder.")
    if any(part == ".." for part in parts):
        raise ValueError("asset(path) cannot escape the asset folder using '..'.")
    if ":" in parts[0]:
        raise ValueError("asset(path) must not include a drive or absolute path.")
    return "/".join(parts)


def validate_asset_path(raw_path: str) -> str:
    return normalize_asset_path(raw_path)


def validate_asset_extension(relative_path: str, loader_name: str) -> None:
    expected = ASSET_LOADER_EXTENSIONS.get(loader_name)
    if expected is None:
        return
    extension = Path(relative_path).suffix.lower()
    if extension not in expected:
        supported = ", ".join(sorted(expected))
        raise ValueError(
            f"{loader_name} does not support '{extension or '<none>'}' assets. "
            f"Supported extensions: {supported}."
        )


def group_for_asset(relative_path: str) -> str:
    path = Path(relative_path)
    extension = path.suffix.lower()
    parts = {part.lower() for part in path.parts}
    stem = path.stem.lower()
    if extension in TEXTURE_EXTENSIONS:
        if "sprites" in parts or "spritesheets" in parts or "sheet" in stem or "spritesheet" in stem:
            return "Sprite sheets"
        return "Textures"
    if extension in TILEMAP_EXTENSIONS and (
        extension == ".csv" or "maps" in parts or "tilemaps" in parts or "map" in stem or "level" in stem
    ):
        return "Tilemaps"
    if extension in FONT_EXTENSIONS:
        return "Fonts"
    if extension in MUSIC_EXTENSIONS and (
        "music" in parts or "bgm" in stem or "theme" in stem or "music" in stem
    ):
        return "Music"
    if extension in SOUND_EXTENSIONS:
        return "Sounds"
    if extension in MUSIC_EXTENSIONS:
        return "Music"
    return "Other"


def scan_asset_folder(assets_root: Path | None) -> AssetScan:
    scan = AssetScan(assets_root, bool(assets_root is not None and assets_root.exists()))
    if assets_root is None or not assets_root.exists():
        return scan

    for path in sorted(assets_root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(assets_root).as_posix()
        group = group_for_asset(relative)
        supported = group != "Other"
        scan.groups[group].append(AssetFile(path, relative, group, supported))
    return scan


def asset_reference(relative_path: str) -> str:
    return f'asset("{normalize_asset_path(relative_path)}")'


def asset_reference_for_path(assets_root: Path, path: Path) -> str:
    try:
        relative = path.resolve().relative_to(assets_root.resolve()).as_posix()
    except ValueError as error:
        raise ValueError(f"Asset is not inside the configured assets folder: {path}") from error
    return asset_reference(relative)


def format_asset_scan(scan: AssetScan) -> str:
    lines = [
        f"{LANGUAGE_NAME} assets",
        f"Assets folder: {scan.assets_root or 'not configured'}",
        f"Assets folder exists: {'yes' if scan.exists else 'no'}",
        f"Texture files: {scan.texture_count}",
        f"Tilemap files: {scan.tilemap_count}",
        f"Font files: {scan.font_count}",
        f"Sound files: {scan.sound_count}",
        f"Music files: {scan.music_count}",
        f"Unsupported asset files: {scan.unsupported_count}",
    ]
    if scan.exists:
        for group in ASSET_GROUPS:
            lines.append("")
            lines.append(f"{group}:")
            files = scan.groups[group]
            if not files:
                lines.append("  none")
            for asset in files:
                marker = "" if asset.supported else " (unsupported)"
                lines.append(f"  {asset.relative_path}{marker}")
                if asset.supported:
                    lines.append(f"    {asset_reference(asset.relative_path)}")
    return "\n".join(lines)
