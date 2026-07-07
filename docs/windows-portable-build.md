# Building The Windows Portable ZIP

This page is for E@SY developers who want to create `easy.exe`,
`E@SY Studio.exe`, and the portable ZIP.

## Install Dev Requirements

```bash
pip install -r requirements-dev.txt
```

This installs PyInstaller and CustomTkinter. CustomTkinter is required by
`E@SY Studio.exe` and by the source GUI.

## Build Executables

```bash
python tools/build_windows_exe.py
```

If PyInstaller is not installed, the script prints:

```text
PyInstaller is not installed.
Install it with:
pip install -r requirements-dev.txt
```

The expected output is:

```text
dist/windows/easy.exe
dist/windows/E@SY Studio.exe
```

## Build Portable ZIP

```bash
python tools/build_windows_portable.py
```

For a packaging smoke test that does not require PyInstaller output:

```bash
python tools/build_windows_portable.py --dry-run
```

The release folder is:

```text
dist/releases/EASY-v0.6.0-alpha-windows-portable/
```

The release zip is:

```text
dist/releases/EASY-v0.6.0-alpha-windows-portable.zip
```

## Portable Layout

```text
EASY-v0.6.0-alpha-windows-portable/
  easy.exe
  E@SY Studio.exe
  README.txt
  VERSION.txt
  LICENSE.txt
  CHANGELOG.md
  ROADMAP.md
  docs/
  examples/
  scripts/
```

## Optional Installer

An Inno Setup script is provided at:

```text
packaging/inno/easy_setup.iss
```

Build the portable folder first, then compile the installer script with Inno
Setup if you want an installer. The portable ZIP remains the main supported
public-alpha release method.
