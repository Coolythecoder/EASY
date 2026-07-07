# Installing E@SY

## From Source

Requirements:

- Python 3.11+
- standard library for the language runtime
- `customtkinter` only if you want to run the GUI from source

Install development GUI/packaging helpers:

```bash
pip install -r requirements-dev.txt
```

Run checks:

```bash
python -m easylang doctor
python -m easylang setup-check
```

## Windows Portable Build

The portable app contains:

- `easy.exe`
- `E@SY Studio.exe`
- examples
- docs

The current compiler emits `.easyc` bytecode. It does not require bundled C
compilers or native SDK libraries.

Example packaged commands:

```bat
easy.exe doctor
easy.exe setup-check
easy.exe compile examples\hello.easy
easy.exe exec examples\hello.easyc
easy.exe gui
```
