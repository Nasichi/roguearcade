"""Timed player buffs.

A buff grants a list of effects for a duration (see ``effects.py``).  Buffs
are applied with ``Player.add_buff`` — usually from the ``buff`` /
``buff_on_kill`` effects of consumables and enchantments.

Add new buffs by adding entries to ``BUFF_DEFS``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from roguearcade.effects import Effect


@dataclass
class BuffDef:
    name: str
    color: Tuple[int, int, int]
    effects: List[Effect] = field(default_factory=list)


# Add new buffs here to extend the system
BUFF_DEFS: Dict[str, BuffDef] = {
    "momentum": BuffDef("Momentum", (255, 200, 90), [Effect("stat_mult", {"speed": 1.25})]),
    "haste": BuffDef("Haste", (120, 220, 255), [Effect("stat_mult", {"speed": 1.5})]),
    "invulnerable": BuffDef(
        "Invulnerable", (255, 250, 160), [Effect("stat_mult", {"damage_taken": 0.0})],
    ),
    "blessed": BuffDef(
        "Blessed", (120, 200, 255),
        [Effect("stat_mult", {"damage": 1.2}), Effect("regen", {"hp_per_sec": 3.0})],
    ),
    "chilled": BuffDef("Chilled", (140, 210, 255), [Effect("stat_mult", {"speed": 0.65})]),
    "war_cry": BuffDef(
        "War Cry", (255, 90, 60), [Effect("stat_mult", {"damage": 1.3, "speed": 1.2})],
    ),
}


@dataclass
class ActiveBuff:
    buff_id: str
    remaining: float

    @property
    def defn(self) -> BuffDef:
        return BUFF_DEFS[self.buff_id]
