from __future__ import annotations

from dataclasses import dataclass


ANY_TYPE = "any"
NUMBER_TYPE = "number"

PRIMITIVE_TYPES = {"int", "float", "bool", "string", "void"}
GAME_TYPES = {
    "vec2",
    "color",
    "texture",
    "spritesheet",
    "font",
    "sound",
    "music",
    "camera2d",
    "tilemap",
    "animation",
}
VALUE_TYPES = PRIMITIVE_TYPES | GAME_TYPES


@dataclass(frozen=True)
class VarSymbol:
    name: str
    type_name: str
    is_const: bool = False


@dataclass(frozen=True)
class FunctionSymbol:
    name: str
    param_types: list[str]
    return_type: str
    game_only: bool = False
    builtin: bool = False


class Scope:
    def __init__(self, parent: Scope | None = None) -> None:
        self.parent = parent
        self.variables: dict[str, VarSymbol] = {}

    def define(self, name: str, type_name: str, *, is_const: bool = False) -> None:
        self.variables[name] = VarSymbol(name, type_name, is_const)

    def resolve_current(self, name: str) -> VarSymbol | None:
        return self.variables.get(name)

    def resolve(self, name: str) -> VarSymbol | None:
        if name in self.variables:
            return self.variables[name]
        if self.parent is not None:
            return self.parent.resolve(name)
        return None

    def assignable(self, name: str) -> VarSymbol | None:
        return self.resolve(name)
