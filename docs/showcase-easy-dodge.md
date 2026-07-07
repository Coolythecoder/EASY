# Showcase: E@SY Dodge

`showcase/easy_dodge` is a larger example project that exercises game-language
syntax, structs, arrays, scenes, input actions, and save helpers.

Compile it to bytecode:

```bash
python -m easylang compile showcase/easy_dodge
```

Disassemble the bytecode:

```bash
python -m easylang dis showcase/easy_dodge/build/main.easyc
```

Run it with the bytecode game runtime:

```bash
python -m easylang exec showcase/easy_dodge/build/main.easyc
```

This uses the experimental Python runtime, so it is still simpler than a native
game engine, but it exercises parser, type-checker, bytecode compiler, VM,
input actions, scenes, drawing, and save helpers together.
