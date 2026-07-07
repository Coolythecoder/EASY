# Contributing

Thanks for helping with E@SY.

E@SY is currently experimental alpha software. The best contributions are:

- clear bug reports with the `.easy` source that failed
- beginner-doc improvements
- small tests that reproduce confusing behavior
- examples that compile without requiring private assets
- error-message improvements

## Local Checks

Run:

```bash
python -m compileall easylang tests
python -m unittest discover tests
python -m easylang release-check
python -m easylang examples-check
```

Native builds require a C compiler and raylib, but tests should not require
either one.

## Design Direction

Keep E@SY small and readable. Prefer simple compiler changes, clear diagnostics,
and beginner-friendly examples over clever abstractions.
