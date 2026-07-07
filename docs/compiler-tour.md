# Compiler Tour

This page is for people who want to understand or extend E@SY.

## Pipeline

```text
.easy source
  -> lexer
  -> parser
  -> AST
  -> type checker
  -> bytecode compiler
  -> .easyc JSON bytecode
  -> bytecode VM
```

The interpreter also walks the same AST directly:

```text
.easy source -> lexer -> parser -> AST -> interpreter
```

## Important Files

- `easylang/token.py`: token definitions and keywords
- `easylang/lexer.py`: characters to tokens
- `easylang/parser.py`: tokens to AST
- `easylang/ast_nodes.py`: AST dataclasses
- `easylang/type_checker.py`: semantic and type checks
- `easylang/interpreter.py`: direct AST execution
- `easylang/compiler.py`: AST to bytecode
- `easylang/bytecode.py`: bytecode instructions and JSON format
- `easylang/vm.py`: stack-based bytecode VM
- `easylang/disassembler.py`: readable bytecode output

## Adding Syntax

1. Add tokens in `token.py`.
2. Add an AST node in `ast_nodes.py`.
3. Parse it in `parser.py`.
4. Check it in `type_checker.py`.
5. Execute it in `interpreter.py`.
6. Compile it in `compiler.py`.
7. Run it in `vm.py`.
8. Add tests.

## Bytecode

Compiled files use `.easyc` and JSON for now. The format is intentionally easy
to inspect while the language is young.

Useful commands:

```bash
python -m easylang compile examples/hello.easy
python -m easylang dis examples/hello.easyc
python -m easylang exec examples/hello.easyc
```

## Game Blocks

`game` blocks parse, type-check, and compile to bytecode metadata. When game
bytecode is executed, the VM starts the experimental Python game runtime, which
calls `init()`, `update(dt)`, and `draw()`.

The old C backend has been removed, so future game runtime work should happen
in or above the bytecode VM.
