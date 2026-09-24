"""Shared sprite loading for UI and world objects: ``assets/sprites/<name>.png``."""

from __future__ import annotations

import os
from typing import Dict, Optional, Tuple

import arcade

from roguearcade.constants import SPRITE_DIR

_cache: Dict[Tuple[str, bool], Optional[arcade.Texture]] = {}


def get_sprite(name: str, flipped: bool = False) -> Optional[arcade.Texture]:
    """Load a sprite by name (cached).  Returns None if the file is missing.

    ``flipped`` gives the sprite mirrored left-right (for facing left).
    """
    key = (name, flipped)
    if key not in _cache:
        if flipped:
            tex = get_sprite(name)
            _cache[key] = tex.flip_left_right() if tex is not None else None
        else:
            path = os.path.join(SPRITE_DIR, f"{name}.png")
            _cache[key] = arcade.load_texture(path) if os.path.exists(path) else None
    return _cache[key]


def item_sprite(item_slot: str) -> Optional[arcade.Texture]:
    """Items share one sprite per slot type: item_<slot>.png."""
    return get_sprite(f"item_{item_slot}")


def equip_sprite(slot: str) -> Optional[arcade.Texture]:
    """Equipment overlay drawn on the player model: equip_<equipment slot>.png."""
    return get_sprite(f"equip_{slot}")
