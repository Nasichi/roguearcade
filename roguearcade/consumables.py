"""Consumables – potions and bombs used from the hotbar (keys 1-3).

Each consumable carries effects whose ``on_use`` hook runs when it is used
(see ``effects.py``).  Enemies drop them with ``CONSUMABLE_DROP_CHANCE``.

Add new consumables by adding entries to ``CONSUMABLE_DEFS``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from roguearcade.effects import Effect


@dataclass
class ConsumableDef:
    name: str
    description: str
    color: Tuple[int, int, int]
    sprite_name: str
    drop_weight: float
    effects: List[Effect] = field(default_factory=list)


# Add new consumables here to extend the system
CONSUMABLE_DEFS: Dict[str, ConsumableDef] = {
    "health_potion": ConsumableDef(
        "Health Potion", "Restore 40% HP", (220, 50, 60), "potion_health", 5,
        [Effect("heal", {"pct": 0.4})],
    ),
    "haste_potion": ConsumableDef(
        "Haste Potion", "+50% speed for 6s", (80, 200, 255), "potion_haste", 3,
        [Effect("buff", {"buff": "haste", "duration": 6.0})],
    ),
    "aegis_draught": ConsumableDef(
        "Aegis Draught", "Invulnerable for 3s", (255, 225, 110), "potion_aegis", 2,
        [Effect("buff", {"buff": "invulnerable", "duration": 3.0})],
    ),
    "bomb": ConsumableDef(
        "Bomb", "Explode for 4x sword damage around you", (110, 110, 120), "bomb", 3,
        [Effect("bomb", {"radius": 160, "damage_mult": 4.0})],
    ),
}


def roll_consumable() -> str:
    ids = list(CONSUMABLE_DEFS)
    return random.choices(ids, weights=[CONSUMABLE_DEFS[c].drop_weight for c in ids])[0]
