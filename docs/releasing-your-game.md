# Releasing Your E@SY Project

The current release artifact is E@SY bytecode, not a native executable.

Compile and package:

```bash
python -m easylang compile MyGame
python -m easylang dist MyGame
python -m easylang dist MyGame --zip
```

The release folder contains:

- `<ProjectName>.easyc`
- `assets/` when configured
- `README.txt`
- `VERSION.txt`
- `LICENSE.txt` when available

Run the bytecode with:

```bash
python -m easylang exec dist/release/MyGame/MyGame.easyc
```

The packaged Windows CLI can run it with:

```bat
easy.exe exec MyGame.easyc
```

Native executable packaging can be revisited later from the bytecode runtime.
