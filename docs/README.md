# E@SY Beginner Docs

Start here if you are new to E@SY.

Recommended order:

1. [Getting Started](getting-started.md)
2. [Language Basics](language-basics.md)
3. [Projects, Builds, and the GUI](projects-gui-builds.md)
4. [E@SY File Types](file-types.md)
5. [E@SY Media Type Registration Specification](iana-media-type-registration.md)
6. [Compiler Tour](compiler-tour.md)
7. [Troubleshooting](troubleshooting.md)

Current compiler model:

```text
.easy source -> AST -> .easyc bytecode -> E@SY VM
```

The old C/native backend has been removed from the public compiler path.
