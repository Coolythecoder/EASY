# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files


project_root = Path.cwd()
icon = project_root / "assets" / "branding" / "easy.ico"
datas = [
    (str(project_root / "README.md"), "."),
    (str(project_root / "LICENSE"), "."),
    (str(project_root / "CHANGELOG.md"), "."),
    (str(project_root / "ROADMAP.md"), "."),
    (str(project_root / "docs"), "docs"),
    (str(project_root / "examples"), "examples"),
    (str(project_root / "scripts"), "scripts"),
]
datas = [(src, dest) for src, dest in datas if Path(src).exists()]
datas += collect_data_files("customtkinter")

a = Analysis(
    [str(project_root / "easylang" / "cli_entry.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=datas,
    hiddenimports=["customtkinter", "easylang.gui", "easylang.gui_app"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tests"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="easy",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon) if icon.exists() else None,
)
