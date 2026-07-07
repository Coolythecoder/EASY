# Public Alpha Notes

E@SY `0.6.0-alpha` is experimental.

Current alpha focus:

- beginner-friendly syntax
- interpreter mode
- direct bytecode compilation to `.easyc`
- bytecode VM execution
- experimental bytecode game runtime
- GUI wrapper around the same compiler pipeline
- project templates and release packaging

Known limitations:

- the old C backend has been removed
- the game runtime is Python-based and still early
- bytecode is JSON for readability, not performance
- syntax and project files may change before v1.0

Recommended checks before sharing a build:

```bash
python -m compileall easylang tests tools
python -m unittest discover tests
python -m easylang doctor
python -m easylang setup-check
python -m easylang examples-check
python -m easylang release-check
```
