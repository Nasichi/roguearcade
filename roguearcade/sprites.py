"""Shared sprite loading for UI and world objects: ``assets/sprites/<name>.png``."""

from __future__ import annotations

import os
from typing import Dict, Optional

import arcade

from roguearcade.constants import SPRITE_DIR

_cache: Dict[str, Optional[arcade.Texture]] = {}


def get_sprite(name: str) -> Optional[arcade.Texture]:
    """Load a sprite by name (cached).  Returns None if the file is missing."""
    if name not in _cache:
        path = os.path.join(SPRITE_DIR, f"{name}.png")
        _cache[name] = arcade.load_texture(path) if os.path.exists(path) else None
    return _cache[name]


def item_sprite(item_slot: str) -> Optional[arcade.Texture]:
    """Items share one sprite per slot type: item_<slot>.png."""
    return get_sprite(f"item_{item_slot}")
