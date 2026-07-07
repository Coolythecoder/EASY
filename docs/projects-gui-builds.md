# Projects, Builds, and the GUI

E@SY projects use `easyconfig.json` to name the entry file, output bytecode
file, assets folder, and build folder.

Example:

```json
{
  "name": "MyGame",
  "entry": "main.easy",
  "output": "dist/MyGame.easyc",
  "assets": "assets",
  "build": "build"
}
```

## CLI

Compile a project:

```bash
python -m easylang compile MyGame
```

Package a release:

```bash
python -m easylang dist MyGame
python -m easylang dist MyGame --zip
```

## GUI

Launch:

```bash
python -m easylang gui
```

The GUI is a thin wrapper around the same compiler functions as the CLI.

Buttons:

- **Run Script** uses interpreter mode on the selected source file.
- **Compile Bytecode** writes `.easyc`.
- **Run Bytecode** compiles and then runs the `.easyc` file in the VM.
- **Dist / Package** creates a release folder containing bytecode and assets.
- **Doctor** shows project and compiler context.

The target selector chooses between the current editor file and the project
entry from `easyconfig.json`.
