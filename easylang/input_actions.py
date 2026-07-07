from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .errors import RuntimeError as EasyRuntimeError


DEFAULT_INPUT_ACTIONS: dict[str, list[str]] = {
    "move_left": ["left", "a"],
    "move_right": ["right", "d"],
    "move_up": ["up", "w"],
    "move_down": ["down", "s"],
    "jump": ["space"],
    "shoot": ["space"],
    "pause": ["escape"],
}

ACTION_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def normalize_input_actions(raw: Any | None) -> dict[str, list[str]]:
    """Validate easyconfig.json input_actions and return lowercase key names."""
    if raw is None:
        return {name: list(keys) for name, keys in DEFAULT_INPUT_ACTIONS.items()}
    if not isinstance(raw, Mapping):
        raise EasyRuntimeError("easyconfig.json field 'input_actions' must be an object.")

    normalized: dict[str, list[str]] = {}
    for action, keys in raw.items():
        if not isinstance(action, str) or not ACTION_NAME_PATTERN.match(action):
            raise EasyRuntimeError(
                "easyconfig.json input action names must be strings like 'move_right'."
            )
        if not isinstance(keys, list) or not keys:
            raise EasyRuntimeError(
                f"easyconfig.json input action '{action}' must be a non-empty list of keys."
            )
        normalized_keys: list[str] = []
        for key in keys:
            if not isinstance(key, str) or not key.strip():
                raise EasyRuntimeError(
                    f"easyconfig.json input action '{action}' contains an invalid key."
                )
            normalized_keys.append(key.strip().lower())
        normalized[action] = normalized_keys

    defaults = {name: list(keys) for name, keys in DEFAULT_INPUT_ACTIONS.items()}
    defaults.update(normalized)
    return defaults


def default_input_actions_json() -> dict[str, list[str]]:
    return {name: list(keys) for name, keys in DEFAULT_INPUT_ACTIONS.items()}
