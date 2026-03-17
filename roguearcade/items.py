"""Equipment / item system.

Every piece of equipment is an instance of :class:`Item`.  Items live in
specific *slots* (sword, helmet, armor, legs …).  Each item has a **level**
which can be increased by spending XP.  The stat bonuses scale with level.

The sword has a separate upgrade system (:class:`SwordUpgrades`) where each
stat (damage, range, arc) is levelled independently and skill effects
(e.g. lifesteal) can be purchased.

The system is intentionally data-driven so new item types, slots, or sword
skills can be added by extending the registries.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, Optional, Set

from roguearcade.constants import (
    EQUIPMENT_SLOTS,
    SLOT_ARMOR,
    SLOT_BELT,
    SLOT_CLOAK,
    SLOT_FEET,
    SLOT_HELMET,
    SLOT_LEGS,
    SLOT_NECKLACE,
    SLOT_RING,
    SLOT_SHOULDERPADS,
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
    "basic_belt": ItemTemplate(
        slot=SLOT_BELT,
        name="Leather Belt",
        base_stats={"max_health": 12, "armor": 2},
        stat_growth={"max_health": 4, "armor": 1},
    ),
    "basic_cloak": ItemTemplate(
        slot=SLOT_CLOAK,
        name="Shadow Cloak",
        base_stats={"speed": 20, "armor": 1},
        stat_growth={"speed": 6, "armor": 0.5},
    ),
    "basic_shoulderpads": ItemTemplate(
        slot=SLOT_SHOULDERPADS,
        name="Iron Pauldrons",
        base_stats={"armor": 4, "max_health": 8},
        stat_growth={"armor": 2, "max_health": 3},
    ),
    "basic_feet": ItemTemplate(
        slot=SLOT_FEET,
        name="Leather Boots",
        base_stats={"speed": 25, "armor": 1},
        stat_growth={"speed": 8, "armor": 0.5},
    ),
    "basic_ring": ItemTemplate(
        slot=SLOT_RING,
        name="Ruby Ring",
        base_stats={"damage": 3, "max_health": 5},
        stat_growth={"damage": 1.5, "max_health": 2},
    ),
    "basic_necklace": ItemTemplate(
        slot=SLOT_NECKLACE,
        name="Emerald Amulet",
        base_stats={"max_health": 20, "armor": 1},
        stat_growth={"max_health": 7, "armor": 0.5},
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


# ---------------------------------------------------------------------------
# Sword upgrade system – per-stat levels and purchasable skills
# ---------------------------------------------------------------------------


@dataclass
class SwordStatDef:
    """Definition for one upgradeable sword stat."""

    display_name: str
    base_value: float
    growth: float
    base_cost: int = 15
    cost_exponent: float = 1.4


# Add new sword stats here to extend the system
SWORD_STAT_DEFS: Dict[str, SwordStatDef] = {
    "damage": SwordStatDef("Damage", SWORD_BASE_DAMAGE, 3),
    "range": SwordStatDef("Range", SWORD_BASE_RANGE, 2),
    "arc": SwordStatDef("Arc", SWORD_BASE_ARC, 2),
}


@dataclass
class SwordSkillDef:
    """Definition for a purchasable sword skill effect."""

    name: str
    description: str
    cost: int
    params: Dict[str, float] = field(default_factory=dict)


# Add new sword skills here to extend the system
SWORD_SKILL_DEFS: Dict[str, SwordSkillDef] = {
    "lifesteal": SwordSkillDef(
        "Lifesteal",
        "Heal 10% of damage dealt",
        40,
        {"percent": 0.10},
    ),
}


class SwordUpgrades:
    """Tracks independent stat levels and purchased skills for the sword."""

    def __init__(self) -> None:
        self.stat_levels: Dict[str, int] = {name: 1 for name in SWORD_STAT_DEFS}
        self.purchased_skills: Set[str] = set()

    def stat_value(self, name: str) -> float:
        defn = SWORD_STAT_DEFS[name]
        level = self.stat_levels.get(name, 1)
        return defn.base_value + defn.growth * (level - 1)

    def stat_upgrade_cost(self, name: str) -> int:
        defn = SWORD_STAT_DEFS[name]
        level = self.stat_levels.get(name, 1)
        return int(defn.base_cost * (level ** defn.cost_exponent))

    def upgrade_stat(self, name: str) -> None:
        self.stat_levels[name] = self.stat_levels.get(name, 1) + 1

    def has_skill(self, skill_id: str) -> bool:
        return skill_id in self.purchased_skills

    def purchase_skill(self, skill_id: str) -> None:
        self.purchased_skills.add(skill_id)

    def to_dict(self) -> dict:
        return {
            "stat_levels": dict(self.stat_levels),
            "skills": list(self.purchased_skills),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SwordUpgrades":
        obj = cls()
        for name in SWORD_STAT_DEFS:
            obj.stat_levels[name] = data.get("stat_levels", {}).get(name, 1)
        obj.purchased_skills = set(data.get("skills", []))
        return obj
