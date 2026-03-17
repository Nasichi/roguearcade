"""Persistence – save / load sword upgrades across runs."""

from __future__ import annotations

import json
from pathlib import Path

from roguearcade.constants import SAVE_FILE
from roguearcade.items import SwordUpgrades


def _save_path() -> Path:
    """Return the path next to the running script (or cwd)."""
    return Path(SAVE_FILE)


def save_sword(sword_upgrades: SwordUpgrades) -> None:
    """Persist sword upgrades to disk."""
    data = {"sword_upgrades": sword_upgrades.to_dict()}
    _save_path().write_text(json.dumps(data, indent=2))


def load_sword() -> SwordUpgrades:
    """Load sword upgrades from disk, or return fresh defaults.

    Handles migration from the old single-level format.
    """
    path = _save_path()
    if path.exists():
        try:
            data = json.loads(path.read_text())
            # New format
            if "sword_upgrades" in data:
                return SwordUpgrades.from_dict(data["sword_upgrades"])
            # Old format migration: single level -> all stats at that level
            if "sword" in data:
                old_level = data["sword"].get("level", 1)
                upgrades = SwordUpgrades()
                for name in upgrades.stat_levels:
                    upgrades.stat_levels[name] = old_level
                return upgrades
        except (json.JSONDecodeError, KeyError):
            pass
    return SwordUpgrades()
