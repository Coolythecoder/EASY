# Troubleshooting

## "Only .easy files are supported"

Use `run` or `compile` with source files ending in `.easy`.

```bash
python -m easylang compile examples/hello.easy
```

## "Only .easyc files are supported"

Use `exec` or `dis` with compiled bytecode files ending in `.easyc`.

```bash
python -m easylang exec examples/hello.easyc
```

## Game Window Does Not Open

Compile the game first, then execute the `.easyc` file:

```bash
python -m easylang compile examples/moving_square.easy
python -m easylang exec examples/moving_square.easyc
```

The game runtime uses Python's windowing support. On a headless machine with no
desktop session, game windows may not be available, but `examples-check` still
uses a headless runtime to verify game bytecode.

## "Missing easyconfig.json"

Project commands need a folder containing `easyconfig.json`.

Create a project:

```bash
python -m easylang new MyGame --template sprite
```

Or run a single file:

```bash
python -m easylang run examples/hello.easy
```

## Check The Setup

```bash
python -m easylang doctor
python -m easylang setup-check
python -m easylang examples-check
python -m easylang release-check
```

The current bytecode backend does not require a C compiler, LLVM, or native
build tools.
