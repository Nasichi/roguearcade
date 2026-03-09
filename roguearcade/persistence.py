"""Persistence – save / load the sword level across runs."""

from __future__ import annotations

import json
import os
from pathlib import Path

from roguearcade.constants import SAVE_FILE, SLOT_SWORD
from roguearcade.items import Equipment, Item


def _save_path() -> Path:
    """Return the path next to the running script (or cwd)."""
    return Path(SAVE_FILE)


def save_sword(equipment: Equipment) -> None:
    """Persist only the sword to disk."""
    sword = equipment.get(SLOT_SWORD)
    if sword is None:
        return
    data = {"sword": sword.to_dict()}
    _save_path().write_text(json.dumps(data, indent=2))


def load_sword() -> Item:
    """Load the sword from disk, or return a fresh level-1 sword."""
    path = _save_path()
    if path.exists():
        try:
            data = json.loads(path.read_text())
            return Item.from_dict(data["sword"])
        except (json.JSONDecodeError, KeyError):
            pass
    return Item(template_id="basic_sword", level=1)
