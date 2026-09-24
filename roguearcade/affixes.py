"""Elite enemy affixes.

Naturally spawned enemies can roll as elites: tougher, bigger, worth more XP,
guaranteed to drop an item, and carrying one or more affixes.  The elite
chance and the number of affixes grow with difficulty.

Add new affixes by adding entries to ``AFFIX_DEFS``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from roguearcade.constants import (
    ELITE_BASE_CHANCE,
    ELITE_CHANCE_PER_DIFFICULTY,
    ELITE_EXTRA_AFFIX_EVERY,
    ELITE_MAX_CHANCE,
)


@dataclass
class AffixDef:
    """Definition for an elite affix."""
    name: str
    color: Tuple[int, int, int]
    # Stat multipliers applied when the affix is rolled
    health_mult: float = 1.0
    damage_mult: float = 1.0
    speed_mult: float = 1.0
    cooldown_mult: float = 1.0
    # Heals this fraction of the damage it deals to the player
    lifesteal_pct: float = 0.0
    # Slows the player while inside the radius
    aura_radius: float = 0.0
    aura_player_speed_mult: float = 1.0
    # Spawns this many weaker copies on death
    split_count: int = 0
    # Multiplies damage the elite takes (e.g. 0.65 = 35% less)
    damage_taken_mult: float = 1.0
    # Explodes when killed: (radius, multiple of its damage)
    death_explosion: Optional[Tuple[float, float]] = None
    # Only rolled at or beyond this difficulty
    min_difficulty: float = 0.0


# Add new affixes here to extend the system
AFFIX_DEFS: Dict[str, AffixDef] = {
    "vampiric": AffixDef("Vampiric", (220, 40, 70), lifesteal_pct=0.5),
    "hasted": AffixDef("Hasted", (255, 220, 80), speed_mult=1.4, cooldown_mult=0.7),
    "frost_aura": AffixDef(
        "Frost Aura", (140, 210, 255), aura_radius=170, aura_player_speed_mult=0.6,
    ),
    "splitting": AffixDef("Splitting", (120, 220, 120), split_count=2),
    # Only past the lava
    "warded": AffixDef("Warded", (170, 190, 255), damage_taken_mult=0.65, min_difficulty=8.0),
    "volatile": AffixDef("Volatile", (255, 130, 40), death_explosion=(120, 1.5),
                         min_difficulty=8.0),
}


def elite_chance(difficulty: float) -> float:
    return min(ELITE_MAX_CHANCE, ELITE_BASE_CHANCE + ELITE_CHANCE_PER_DIFFICULTY * difficulty)


def roll_affixes(difficulty: float, force: bool = False, bonus_chance: float = 0.0,
                 extra: int = 0) -> List[str]:
    """Return affix ids for a new enemy (empty list = not an elite).

    *force* always makes an elite (e.g. a cursed chest ambush).  Biomes add
    *bonus_chance* to the elite chance and *extra* affixes per elite.
    """
    if not force and random.random() > elite_chance(difficulty) + bonus_chance:
        return []
    pool = [aid for aid, a in AFFIX_DEFS.items() if difficulty >= a.min_difficulty]
    count = min(len(pool), 1 + int(difficulty // ELITE_EXTRA_AFFIX_EVERY) + extra)
    return random.sample(pool, count)
