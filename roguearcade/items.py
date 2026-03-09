"""Equipment / item system.

Every piece of equipment is an instance of :class:`Item`.  Items live in
specific *slots* (sword, helmet, armor, legs …).  Each item has a **level**
which can be increased by spending XP.  The stat bonuses scale with level.

The system is intentionally data-driven so new item types or slots can be
added by extending ``ITEM_TEMPLATES``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, Optional

from roguearcade.constants import (
    EQUIPMENT_SLOTS,
    SLOT_ARMOR,
    SLOT_HELMET,
    SLOT_LEGS,
    SLOT_SWORD,
    SWORD_BASE_ARC,
    SWORD_BASE_DAMAGE,
    SWORD_BASE_RANGE,
)


# ---------------------------------------------------------------------------
# Item template registry – add new templates here to extend the game
# ---------------------------------------------------------------------------


@dataclass
class ItemTemplate:
    """Blueprint for a type of item."""

    slot: str
    name: str
    base_stats: Dict[str, float] = field(default_factory=dict)
    # How much each stat grows per level (multiplier added per level)
    stat_growth: Dict[str, float] = field(default_factory=dict)
    # XP cost to reach the *next* level: cost = base_cost * level ^ exponent
    upgrade_base_cost: int = 20
    upgrade_cost_exponent: float = 1.4


# Built-in item templates
ITEM_TEMPLATES: Dict[str, ItemTemplate] = {
    "basic_sword": ItemTemplate(
        slot=SLOT_SWORD,
        name="Sword",
        base_stats={
            "damage": SWORD_BASE_DAMAGE,
            "range": SWORD_BASE_RANGE,
            "arc": SWORD_BASE_ARC,
        },
        stat_growth={"damage": 3, "range": 2, "arc": 2},
        upgrade_base_cost=15,
    ),
    "basic_helmet": ItemTemplate(
        slot=SLOT_HELMET,
        name="Iron Helmet",
        base_stats={"armor": 3, "max_health": 10},
        stat_growth={"armor": 1.5, "max_health": 5},
    ),
    "basic_armor": ItemTemplate(
        slot=SLOT_ARMOR,
        name="Iron Armor",
        base_stats={"armor": 5, "max_health": 15},
        stat_growth={"armor": 2, "max_health": 8},
    ),
    "basic_legs": ItemTemplate(
        slot=SLOT_LEGS,
        name="Iron Legs",
        base_stats={"armor": 2, "speed": 15},
        stat_growth={"armor": 1, "speed": 5},
    ),
}


# ---------------------------------------------------------------------------
# Item instance
# ---------------------------------------------------------------------------


@dataclass
class Item:
    template_id: str
    level: int = 1

    @property
    def template(self) -> ItemTemplate:
        return ITEM_TEMPLATES[self.template_id]

    @property
    def slot(self) -> str:
        return self.template.slot

    @property
    def name(self) -> str:
        return self.template.name

    def stat(self, stat_name: str) -> float:
        """Return the current value of *stat_name* (base + growth * (level-1))."""
        base = self.template.base_stats.get(stat_name, 0)
        growth = self.template.stat_growth.get(stat_name, 0)
        return base + growth * (self.level - 1)

    def upgrade_cost(self) -> int:
        """XP cost to level up this item."""
        t = self.template
        return int(t.upgrade_base_cost * (self.level**t.upgrade_cost_exponent))

    def level_up(self) -> None:
        self.level += 1

    # Serialisation helpers (for persistence)
    def to_dict(self) -> dict:
        return {"template_id": self.template_id, "level": self.level}

    @classmethod
    def from_dict(cls, data: dict) -> "Item":
        return cls(template_id=data["template_id"], level=data["level"])


# ---------------------------------------------------------------------------
# Equipment set (player inventory)
# ---------------------------------------------------------------------------


class Equipment:
    """Container that maps slots to equipped :class:`Item` instances."""

    def __init__(self) -> None:
        self.slots: Dict[str, Optional[Item]] = {s: None for s in EQUIPMENT_SLOTS}

    def equip(self, item: Item) -> Optional[Item]:
        """Equip *item*, returning the previously equipped item (or None)."""
        old = self.slots.get(item.slot)
        self.slots[item.slot] = item
        return old

    def unequip(self, slot: str) -> Optional[Item]:
        old = self.slots.get(slot)
        self.slots[slot] = None
        return old

    def get(self, slot: str) -> Optional[Item]:
        return self.slots.get(slot)

    def total_stat(self, stat_name: str) -> float:
        """Sum a stat across all equipped items."""
        return sum(it.stat(stat_name) for it in self.slots.values() if it is not None)

    def clear_non_sword(self) -> None:
        """Remove everything except the sword (called on death)."""
        for slot in EQUIPMENT_SLOTS:
            if slot != SLOT_SWORD:
                self.slots[slot] = None

    def equipped_items(self):
        """Yield (slot, item) for every occupied slot."""
        for slot, item in self.slots.items():
            if item is not None:
                yield slot, item
