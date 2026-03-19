"""Equipment / item system.

Every piece of equipment is an instance of :class:`Item`.  Items live in
specific *slots* (sword, helmet, armor, legs …).  Each item has a **level**
which can be increased by spending XP.  The stat bonuses scale with level.

Items have a **rarity** that multiplies their base stats, may belong to an
equipment **set** that grants bonuses when 3+ pieces are equipped, can carry
a random **enchantment** (fire / thorns / health regen), and may be **cursed**
(boosted stats with a drawback, cleansable at shrines).

The sword has a separate upgrade system (:class:`SwordUpgrades`) where each
stat (damage, range, arc) is levelled independently and skill effects
(e.g. lifesteal) can be purchased.

The system is intentionally data-driven so new item types, slots, or sword
skills can be added by extending the registries.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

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
# Rarity system
# ---------------------------------------------------------------------------


@dataclass
class RarityDef:
    """Definition for an item rarity tier."""
    name: str
    stat_multiplier: float
    color: Tuple[int, int, int]
    base_weight: float  # base probability weight


RARITY_DEFS: Dict[str, RarityDef] = {
    "common": RarityDef("Common", 1.0, (200, 200, 200), 55),
    "uncommon": RarityDef("Uncommon", 1.25, (80, 220, 80), 25),
    "rare": RarityDef("Rare", 1.5, (80, 120, 255), 13),
    "epic": RarityDef("Epic", 1.85, (180, 80, 255), 5),
    "legendary": RarityDef("Legendary", 2.2, (255, 170, 40), 2),
}

RARITY_ORDER = ["common", "uncommon", "rare", "epic", "legendary"]


def roll_rarity(difficulty: float = 0.0) -> str:
    """Roll a rarity id.  Higher difficulty shifts toward rarer tiers."""
    weights: Dict[str, float] = {}
    for rid, rdef in RARITY_DEFS.items():
        w = rdef.base_weight
        # Difficulty nudges higher rarities up
        idx = RARITY_ORDER.index(rid)
        w *= 1.0 + difficulty * 0.08 * idx
        weights[rid] = max(0.1, w)
    total = sum(weights.values())
    r = random.random() * total
    cumulative = 0.0
    for rid, w in weights.items():
        cumulative += w
        if r <= cumulative:
            return rid
    return "common"


# ---------------------------------------------------------------------------
# Enchantment system
# ---------------------------------------------------------------------------


@dataclass
class EnchantmentDef:
    """Definition for an item enchantment."""
    name: str
    description: str
    color: Tuple[int, int, int]
    enchant_type: str  # "fire", "thorns", "health_regen"
    params: Dict[str, float] = field(default_factory=dict)


ENCHANTMENT_DEFS: Dict[str, EnchantmentDef] = {
    "fire": EnchantmentDef(
        "Fire",
        "+25% bonus damage on sword hits",
        (255, 100, 30),
        "fire",
        {"bonus_damage_pct": 0.25},
    ),
    "thorns": EnchantmentDef(
        "Thorns",
        "Reflect 20% of damage taken",
        (180, 220, 80),
        "thorns",
        {"reflect_pct": 0.20},
    ),
    "health_regen": EnchantmentDef(
        "Health Regen",
        "Regenerate 2 HP/sec",
        (80, 220, 180),
        "health_regen",
        {"hp_per_sec": 2.0},
    ),
}

ENCHANTMENT_CHANCE = 0.25  # 25% of drops get an enchantment


def roll_enchantment() -> Optional[str]:
    """Roll for an enchantment.  Returns enchantment id or None."""
    if random.random() > ENCHANTMENT_CHANCE:
        return None
    return random.choice(list(ENCHANTMENT_DEFS.keys()))


# ---------------------------------------------------------------------------
# Curse system
# ---------------------------------------------------------------------------


@dataclass
class CursePenaltyDef:
    """Definition for a curse drawback."""
    name: str
    description: str
    # Stat penalties: key -> additive modifier (negative values)
    stat_penalties: Dict[str, float] = field(default_factory=dict)
    # Multiplicative penalties applied to player derived stats
    speed_mult: float = 1.0
    damage_taken_mult: float = 1.0


CURSE_PENALTIES: List[CursePenaltyDef] = [
    CursePenaltyDef(
        "Sluggish", "Speed -20%",
        speed_mult=0.80,
    ),
    CursePenaltyDef(
        "Fragile", "Max HP -15%",
        stat_penalties={"max_health": -15},
    ),
    CursePenaltyDef(
        "Vulnerable", "Damage taken +20%",
        damage_taken_mult=1.20,
    ),
]

CURSE_CHANCE = 0.10  # 10% of drops are cursed
CURSE_STAT_MULTIPLIER = 1.5  # cursed items have 1.5x stats


def roll_curse() -> Optional[CursePenaltyDef]:
    """Roll for a curse.  Returns a CursePenaltyDef or None."""
    if random.random() > CURSE_CHANCE:
        return None
    return random.choice(CURSE_PENALTIES)


# ---------------------------------------------------------------------------
# Equipment set system
# ---------------------------------------------------------------------------


@dataclass
class SetDef:
    """Definition for an equipment set."""
    name: str
    pieces_required: int  # how many pieces for the bonus
    color: Tuple[int, int, int]
    bonus_description: str
    # Stat bonuses granted when set is active
    stat_bonuses: Dict[str, float] = field(default_factory=dict)
    # Special effect flags
    speed_bonus: float = 0.0
    damage_bonus: float = 0.0
    regen_per_sec: float = 0.0


ITEM_SETS: Dict[str, SetDef] = {
    "bone": SetDef(
        "Bone Set", 3, (200, 200, 190),
        "+5 Damage, +10 Armor",
        stat_bonuses={"armor": 10},
        damage_bonus=5,
    ),
    "slime": SetDef(
        "Slime Set", 3, (80, 200, 80),
        "Regenerate 3 HP/sec",
        regen_per_sec=3.0,
    ),
    "shadow": SetDef(
        "Shadow Set", 3, (160, 80, 180),
        "+50 Speed",
        speed_bonus=50,
    ),
    "hunter": SetDef(
        "Hunter Set", 3, (200, 160, 100),
        "+3 Damage, +30 Range",
        damage_bonus=3,
    ),
}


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
    # Optional set membership
    set_id: Optional[str] = None


# Built-in item templates (basic / no set)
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

    # ── Bone Set (skeleton drops): helmet, armor, shoulderpads ──
    "bone_helmet": ItemTemplate(
        slot=SLOT_HELMET, name="Bone Helm",
        base_stats={"armor": 4, "max_health": 8},
        stat_growth={"armor": 2, "max_health": 4},
        set_id="bone",
    ),
    "bone_armor": ItemTemplate(
        slot=SLOT_ARMOR, name="Bone Chestplate",
        base_stats={"armor": 6, "max_health": 12},
        stat_growth={"armor": 2.5, "max_health": 6},
        set_id="bone",
    ),
    "bone_shoulderpads": ItemTemplate(
        slot=SLOT_SHOULDERPADS, name="Bone Pauldrons",
        base_stats={"armor": 5, "max_health": 6},
        stat_growth={"armor": 2.5, "max_health": 3},
        set_id="bone",
    ),

    # ── Slime Set (slime drops): belt, ring, necklace ──
    "slime_belt": ItemTemplate(
        slot=SLOT_BELT, name="Slime Sash",
        base_stats={"max_health": 15, "armor": 1},
        stat_growth={"max_health": 5, "armor": 0.5},
        set_id="slime",
    ),
    "slime_ring": ItemTemplate(
        slot=SLOT_RING, name="Slime Band",
        base_stats={"max_health": 10, "armor": 2},
        stat_growth={"max_health": 4, "armor": 1},
        set_id="slime",
    ),
    "slime_necklace": ItemTemplate(
        slot=SLOT_NECKLACE, name="Slime Pendant",
        base_stats={"max_health": 25, "armor": 1},
        stat_growth={"max_health": 8, "armor": 0.5},
        set_id="slime",
    ),

    # ── Shadow Set (bat drops): cloak, legs, feet ──
    "shadow_cloak": ItemTemplate(
        slot=SLOT_CLOAK, name="Shadow Mantle",
        base_stats={"speed": 25, "armor": 1},
        stat_growth={"speed": 8, "armor": 0.5},
        set_id="shadow",
    ),
    "shadow_legs": ItemTemplate(
        slot=SLOT_LEGS, name="Shadow Greaves",
        base_stats={"speed": 20, "armor": 2},
        stat_growth={"speed": 6, "armor": 1},
        set_id="shadow",
    ),
    "shadow_feet": ItemTemplate(
        slot=SLOT_FEET, name="Shadow Boots",
        base_stats={"speed": 30, "armor": 1},
        stat_growth={"speed": 10, "armor": 0.5},
        set_id="shadow",
    ),

    # ── Hunter Set (archer drops): helmet, legs, ring ──
    # Overlaps with Bone (helmet), Shadow (legs), Slime (ring)
    "hunter_helmet": ItemTemplate(
        slot=SLOT_HELMET, name="Hunter's Hood",
        base_stats={"damage": 2, "armor": 2, "max_health": 5},
        stat_growth={"damage": 1, "armor": 1, "max_health": 3},
        set_id="hunter",
    ),
    "hunter_legs": ItemTemplate(
        slot=SLOT_LEGS, name="Hunter's Leggings",
        base_stats={"speed": 15, "damage": 1, "armor": 2},
        stat_growth={"speed": 4, "damage": 0.5, "armor": 1},
        set_id="hunter",
    ),
    "hunter_ring": ItemTemplate(
        slot=SLOT_RING, name="Hunter's Signet",
        base_stats={"damage": 4, "max_health": 3},
        stat_growth={"damage": 2, "max_health": 1},
        set_id="hunter",
    ),
}

# Mapping: enemy template id -> list of item template ids that enemy drops
ENEMY_DROP_TABLE: Dict[str, List[str]] = {
    "skeleton": ["bone_helmet", "bone_armor", "bone_shoulderpads"],
    "slime": ["slime_belt", "slime_ring", "slime_necklace"],
    "bat": ["shadow_cloak", "shadow_legs", "shadow_feet"],
    "archer": ["hunter_helmet", "hunter_legs", "hunter_ring"],
}


# ---------------------------------------------------------------------------
# Item instance
# ---------------------------------------------------------------------------


@dataclass
class Item:
    template_id: str
    level: int = 1
    rarity: str = "common"
    enchantment: Optional[str] = None  # key into ENCHANTMENT_DEFS
    cursed: bool = False
    curse_penalty: Optional[CursePenaltyDef] = None

    @property
    def template(self) -> ItemTemplate:
        return ITEM_TEMPLATES[self.template_id]

    @property
    def slot(self) -> str:
        return self.template.slot

    @property
    def set_id(self) -> Optional[str]:
        return self.template.set_id

    @property
    def name(self) -> str:
        return self.template.name

    @property
    def rarity_def(self) -> RarityDef:
        return RARITY_DEFS[self.rarity]

    @property
    def rarity_color(self) -> Tuple[int, int, int]:
        return self.rarity_def.color

    @property
    def display_name(self) -> str:
        """Name with rarity, enchantment, and curse prefix."""
        parts: List[str] = []
        if self.cursed:
            parts.append("Cursed")
        if self.enchantment:
            parts.append(ENCHANTMENT_DEFS[self.enchantment].name)
        parts.append(self.template.name)
        return " ".join(parts)

    def stat(self, stat_name: str) -> float:
        """Return the current value of *stat_name* with rarity and curse multipliers."""
        base = self.template.base_stats.get(stat_name, 0)
        growth = self.template.stat_growth.get(stat_name, 0)
        value = base + growth * (self.level - 1)
        # Rarity multiplier
        value *= self.rarity_def.stat_multiplier
        # Curse boost
        if self.cursed:
            value *= CURSE_STAT_MULTIPLIER
        return value

    def upgrade_cost(self) -> int:
        """XP cost to level up this item."""
        t = self.template
        return int(t.upgrade_base_cost * (self.level**t.upgrade_cost_exponent))

    def level_up(self) -> None:
        self.level += 1

    def cleanse(self) -> None:
        """Remove curse from this item (keeps boosted stats removed)."""
        self.cursed = False
        self.curse_penalty = None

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
        """Sum a stat across all equipped items (including set bonuses)."""
        total = sum(it.stat(stat_name) for it in self.slots.values() if it is not None)
        # Add set bonuses
        for set_id, set_def in self.active_set_bonuses().items():
            total += set_def.stat_bonuses.get(stat_name, 0)
        # Add curse penalties (stat-based)
        for _, item in self.equipped_items():
            if item.cursed and item.curse_penalty:
                total += item.curse_penalty.stat_penalties.get(stat_name, 0)
        return total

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

    def set_piece_counts(self) -> Dict[str, int]:
        """Return dict of set_id -> number of equipped pieces."""
        counts: Dict[str, int] = {}
        for _, item in self.equipped_items():
            sid = item.set_id
            if sid is not None:
                counts[sid] = counts.get(sid, 0) + 1
        return counts

    def active_set_bonuses(self) -> Dict[str, SetDef]:
        """Return dict of set_id -> SetDef for all active set bonuses."""
        result: Dict[str, SetDef] = {}
        for sid, count in self.set_piece_counts().items():
            if sid in ITEM_SETS and count >= ITEM_SETS[sid].pieces_required:
                result[sid] = ITEM_SETS[sid]
        return result

    def total_speed_bonus(self) -> float:
        """Extra speed from set bonuses."""
        return sum(s.speed_bonus for s in self.active_set_bonuses().values())

    def total_damage_bonus(self) -> float:
        """Extra damage from set bonuses."""
        return sum(s.damage_bonus for s in self.active_set_bonuses().values())

    def total_regen_per_sec(self) -> float:
        """HP regen per second from set bonuses + enchantments."""
        regen = sum(s.regen_per_sec for s in self.active_set_bonuses().values())
        # Enchantment-based regen
        for _, item in self.equipped_items():
            if item.enchantment == "health_regen":
                regen += ENCHANTMENT_DEFS["health_regen"].params["hp_per_sec"]
        return regen

    def total_thorns_pct(self) -> float:
        """Total thorns reflect percentage from enchantments."""
        pct = 0.0
        for _, item in self.equipped_items():
            if item.enchantment == "thorns":
                pct += ENCHANTMENT_DEFS["thorns"].params["reflect_pct"]
        return pct

    def total_fire_bonus_pct(self) -> float:
        """Total fire bonus damage percentage from enchantments."""
        pct = 0.0
        for _, item in self.equipped_items():
            if item.enchantment == "fire":
                pct += ENCHANTMENT_DEFS["fire"].params["bonus_damage_pct"]
        return pct

    def curse_speed_mult(self) -> float:
        """Combined speed multiplier from all curse penalties."""
        mult = 1.0
        for _, item in self.equipped_items():
            if item.cursed and item.curse_penalty:
                mult *= item.curse_penalty.speed_mult
        return mult

    def curse_damage_taken_mult(self) -> float:
        """Combined damage-taken multiplier from all curse penalties."""
        mult = 1.0
        for _, item in self.equipped_items():
            if item.cursed and item.curse_penalty:
                mult *= item.curse_penalty.damage_taken_mult
        return mult

    def has_cursed_items(self) -> bool:
        """Return True if any equipped item is cursed."""
        return any(item.cursed for _, item in self.equipped_items())

    def cleanse_one(self) -> Optional[Item]:
        """Cleanse one cursed item.  Returns the item that was cleansed, or None."""
        for _, item in self.equipped_items():
            if item.cursed:
                item.cleanse()
                return item
        return None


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
