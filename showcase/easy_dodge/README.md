# E@SY Dodge

E@SY Dodge is a complete small showcase game for E@SY `0.6.0-alpha`.

It demonstrates:

- menu, play, and game-over scenes
- player movement through input actions
- falling hazards
- collision checks
- score and high score save data
- release-friendly shape-based art with no required assets

Generate C:

```bash
python -m easylang c showcase/easy_dodge
```

Build if raylib and a C compiler are configured:

```bash
python -m easylang build showcase/easy_dodge
```

Package:

```bash
python -m easylang dist showcase/easy_dodge
```
