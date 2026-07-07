from __future__ import annotations


class Environment:
    """A chain of variable scopes."""

    def __init__(self, parent: Environment | None = None) -> None:
        self.parent = parent
        self.values: dict[str, object] = {}
        self.constants: set[str] = set()

    def define(self, name: str, value: object, *, is_const: bool = False) -> None:
        self.values[name] = value
        if is_const:
            self.constants.add(name)

    def assign(self, name: str, value: object) -> None:
        if name in self.values:
            if name in self.constants:
                raise PermissionError(name)
            self.values[name] = value
            return
        if self.parent is not None:
            self.parent.assign(name, value)
            return
        raise KeyError(name)

    def get(self, name: str) -> object:
        if name in self.values:
            return self.values[name]
        if self.parent is not None:
            return self.parent.get(name)
        raise KeyError(name)

    def is_const(self, name: str) -> bool:
        if name in self.values:
            return name in self.constants
        if self.parent is not None:
            return self.parent.is_const(name)
        raise KeyError(name)
