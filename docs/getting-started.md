# Getting Started

E@SY source files end in `.easy`.

## Run A Script

```bash
python -m easylang run examples/hello.easy
```

## Compile To Bytecode

```bash
python -m easylang compile examples/hello.easy
```

This creates:

```text
examples/hello.easyc
```

## Run Bytecode

```bash
python -m easylang exec examples/hello.easyc
```

## Inspect Bytecode

```bash
python -m easylang dis examples/hello.easyc
```

## Create A Project

```bash
python -m easylang new MyGame --template sprite
python -m easylang compile MyGame
python -m easylang dist MyGame
```

## GUI

```bash
python -m easylang gui
```

The GUI can run scripts, compile bytecode, execute bytecode, and package a
bytecode release.

## Setup Checks

```bash
python -m easylang doctor
python -m easylang setup-check
```

No C compiler or native toolchain is required for the bytecode compiler path.
