"""Equipment / item system.

Every piece of equipment is an instance of :class:`Item`.  Items live in
specific *slots* (sword, helmet, armor, legs …).  Each item has a **level**
which can be increased by spending XP.  The stat bonuses scale with level.

Items have a **rarity** that multiplies their base stats, may belong to an
equipment **set** whose bonuses unlock in tiers (2 and 3 pieces), can carry
a random **enchantment**, and may be **cursed** (boosted stats with a
drawback, cleansable at shrines; some curses lift after enough kills).
**Unique** items are hand-authored legendaries with named effects that only
drop from dens and portals.

The sword has a separate upgrade system (:class:`SwordUpgrades`) where each
stat (damage, range, arc) is levelled independently and ranked skills from a
small tree (e.g. Lifesteal -> Second Wind) are bought with XP.

Every bonus or drawback (enchantments, set bonuses, curses, sword skills) is
expressed as a list of :class:`~roguearcade.effects.Effect` entries, so new
behaviour is added by registering effects rather than editing the player or
game loop.

The system is intentionally data-driven so new item types, slots, or sword
skills can be added by extending the registries.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

from roguearcade.constants import (
    EQUIPMENT_SLOTS,
    RARITY_FADE,
    RARITY_UNLOCK_WIDTH,
    SLOT_ARMOR,
    SLOT_BELT,
    SLOT_CLOAK,
    SLOT_FEET,
    SLOT_HELMET,
    SLOT_LEGS,
    SLOT_NECKLACE,
    SLOT_ACCEPTS,
    SLOT_RING,
    SLOT_SHOULDERPADS,
    SLOT_SWORD,
    SWORD_BASE_ARC,
    SWORD_BASE_DAMAGE,
    SWORD_BASE_RANGE,
    UNIQUE_COLOR,
)
from roguearcade.effects import Effect


# ---------------------------------------------------------------------------
# Rarity system
# ---------------------------------------------------------------------------


@dataclass
class RarityDef:
    """Definition for an item rarity tier."""
    name: str
    stat_multiplier: float  # multiplies the item's level 1 stats
    growth_multiplier: float  # multiplies the stats gained per item level
    color: Tuple[int, int, int]
    base_weight: float  # drop weight once the tier is fully unlocked
    # Difficulty (distance / 1000) where the tier reaches half its weight;
    # None = always available.  Below it the tier all but never drops.
    appears_at: Optional[float] = None
    # Relative weight lost per difficulty, so lower tiers thin out far away
    fade_per_difficulty: float = 0.0
    # Hard gate: never drops where the location's difficulty is lower
    # (reward bonuses don't count, see roll_rarity)
    min_difficulty: float = 0.0


# Rarer items gain far more per level, so leveling a rare find from level 1
# soon overtakes a well-leveled common one.  Tiers unlock by biome: rare in the
# cave, epic in the graveyard, legendary in the lava fields.
RARITY_DEFS: Dict[str, RarityDef] = {
    "common": RarityDef("Common", 1.0, 1.0, (200, 200, 200), 60,
                        fade_per_difficulty=2 * RARITY_FADE),
    "uncommon": RarityDef("Uncommon", 1.25, 1.6, (80, 220, 80), 30,
                          fade_per_difficulty=RARITY_FADE),
    "rare": RarityDef("Rare", 1.5, 2.4, (80, 120, 255), 22, appears_at=2.5),
    "epic": RarityDef("Epic", 1.85, 3.4, (180, 80, 255), 14, appears_at=4.5),
    "legendary": RarityDef("Legendary", 2.2, 4.6, (255, 170, 40), 8, appears_at=6.5),
    # Only past the lava (difficulty is softened there, see enemies.difficulty_at)
    "mythic": RarityDef("Mythic", 2.6, 6.0, (80, 240, 220), 7, appears_at=8.9,
                        min_difficulty=8.0),
}

RARITY_ORDER = ["common", "uncommon", "rare", "epic", "legendary", "mythic"]
# Forges and lifted curses can raise an item up to this rarity, not beyond (Mythic only drops)
MAX_UPGRADED_RARITY = "legendary"


def rarity_weight(rdef: RarityDef, difficulty: float) -> float:
    """Drop weight of a rarity tier at *difficulty*."""
    w = rdef.base_weight * math.exp(-rdef.fade_per_difficulty * difficulty)
    if rdef.appears_at is not None:
        # Smooth unlock: ~0 well before appears_at, full weight well after
        w /= 1 + math.exp(-(difficulty - rdef.appears_at) / RARITY_UNLOCK_WIDTH)
    return w


def roll_rarity(difficulty: float = 0.0, bonus: float = 0.0) -> str:
    """Roll a rarity id.  Rarer tiers unlock with distance from the origin.

    *bonus* rolls as if further out (vaults, dens, bosses), but tiers gated by
    ``min_difficulty`` only check the real *difficulty* of the location.
    """
    weights = {rid: rarity_weight(rdef, difficulty + bonus) if difficulty >= rdef.min_difficulty
               else 0.0 for rid, rdef in RARITY_DEFS.items()}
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
    effects: List[Effect] = field(default_factory=list)


ENCHANTMENT_DEFS: Dict[str, EnchantmentDef] = {
    "fire": EnchantmentDef(
        "Fire",
        "Sword hits burn for 30% of hit damage over 3s",
        (255, 100, 30),
        [Effect("apply_status", {"status": "burn", "duration": 3.0, "potency_pct": 0.10})],
    ),
    "thorns": EnchantmentDef(
        "Thorns",
        "Reflect 20% of damage taken",
        (180, 220, 80),
        [Effect("thorns", {"reflect_pct": 0.20})],
    ),
    "health_regen": EnchantmentDef(
        "Health Regen",
        "Regenerate 2 HP/sec",
        (80, 220, 180),
        [Effect("regen", {"hp_per_sec": 2.0})],
    ),
    "frost": EnchantmentDef(
        "Frost",
        "Sword hits slow enemies by 40% for 2s",
        (140, 210, 255),
        [Effect("apply_status", {"status": "slow", "duration": 2.0, "potency": 0.4})],
    ),
    "venom": EnchantmentDef(
        "Venom",
        "Sword hits poison for 5% of hit damage/s for 4s (stacks)",
        (110, 210, 60),
        [Effect("apply_status", {"status": "poison", "duration": 4.0, "potency_pct": 0.05})],
    ),
    "vampiric": EnchantmentDef(
        "Vampiric",
        "Heal 5% of damage dealt",
        (200, 40, 70),
        [Effect("lifesteal", {"percent": 0.05})],
    ),
    "executioner": EnchantmentDef(
        "Executioner",
        "+50% damage to enemies below 30% HP",
        (255, 150, 110),
        [Effect("execute", {"threshold": 0.3, "bonus_pct": 0.5})],
    ),
    "static": EnchantmentDef(
        "Static",
        "25% chance: a spark jumps to 2 nearby enemies for 50% damage",
        (170, 220, 255),
        [Effect("static_spark", {"chance": 0.25, "chains": 2, "radius": 220,
                                 "damage_pct": 0.5})],
    ),
    "magnet": EnchantmentDef(
        "Magnet",
        "+120 pickup radius",
        (200, 200, 220),
        [Effect("stat_add", {"pickup_radius": 120})],
    ),
    "momentum": EnchantmentDef(
        "Momentum",
        "Kills grant +25% speed for 3s",
        (255, 200, 90),
        [Effect("buff_on_kill", {"buff": "momentum", "duration": 3.0})],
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
    effects: List[Effect] = field(default_factory=list)
    # Curses with lift_after_kills > 0 break after that many kills: the item
    # keeps its boosted stats and gains lift_enchantment (or a rarity tier if
    # it is already enchanted).  0 = permanent until cleansed at a shrine.
    lift_after_kills: int = 0
    lift_enchantment: Optional[str] = None


CURSE_PENALTIES: List[CursePenaltyDef] = [
    CursePenaltyDef(
        "Sluggish", "Speed -20%",
        [Effect("stat_mult", {"speed": 0.80})],
    ),
    CursePenaltyDef(
        "Fragile", "Max HP -15",
        [Effect("stat_add", {"max_health": -15})],
    ),
    CursePenaltyDef(
        "Vulnerable", "Damage taken +20%",
        [Effect("stat_mult", {"damage_taken": 1.20})],
    ),
    CursePenaltyDef(
        "Blood Oath", "Damage taken +30%",
        [Effect("stat_mult", {"damage_taken": 1.30})],
        lift_after_kills=50, lift_enchantment="vampiric",
    ),
    CursePenaltyDef(
        "Hunger", "Max HP -25",
        [Effect("stat_add", {"max_health": -25})],
        lift_after_kills=40, lift_enchantment="health_regen",
    ),
]

CURSE_CHANCE = 0.10  # 10% of drops are cursed
CURSE_STAT_MULTIPLIER = 1.5  # cursed items have 1.5x stats


def roll_curse(chance: float = CURSE_CHANCE) -> Optional[CursePenaltyDef]:
    """Roll for a curse with *chance*.  Returns a CursePenaltyDef or None."""
    if random.random() >= chance:
        return None
    return random.choice(CURSE_PENALTIES)


# ---------------------------------------------------------------------------
# Equipment set system
# ---------------------------------------------------------------------------


@dataclass
class SetTier:
    """A set bonus that unlocks at *pieces* equipped pieces (tiers stack)."""
    pieces: int
    description: str
    effects: List[Effect] = field(default_factory=list)


@dataclass
class SetDef:
    """Definition for an equipment set."""
    name: str
    color: Tuple[int, int, int]
    tiers: List[SetTier] = field(default_factory=list)

    @property
    def max_pieces(self) -> int:
        return max(t.pieces for t in self.tiers)

    def active_tiers(self, count: int) -> List[SetTier]:
        return [t for t in self.tiers if count >= t.pieces]


ITEM_SETS: Dict[str, SetDef] = {
    "bone": SetDef("Bone Set", (200, 200, 190), [
        SetTier(2, "+5 Armor", [Effect("stat_add", {"armor": 5})]),
        SetTier(3, "+5 Damage, +5 Armor", [Effect("stat_add", {"damage": 5, "armor": 5})]),
    ]),
    "slime": SetDef("Slime Set", (80, 200, 80), [
        SetTier(2, "Regenerate 1 HP/sec", [Effect("regen", {"hp_per_sec": 1.0})]),
        SetTier(3, "Regenerate 2 more HP/sec", [Effect("regen", {"hp_per_sec": 2.0})]),
    ]),
    "shadow": SetDef("Shadow Set", (160, 80, 180), [
        SetTier(2, "+20 Speed", [Effect("stat_add", {"speed": 20})]),
        SetTier(3, "+30 Speed", [Effect("stat_add", {"speed": 30})]),
    ]),
    "hunter": SetDef("Hunter Set", (200, 160, 100), [
        SetTier(2, "+15 Range", [Effect("stat_add", {"range": 15})]),
        SetTier(3, "+3 Damage, +15 Range", [Effect("stat_add", {"damage": 3, "range": 15})]),
    ]),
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
    # Unique items: never in normal loot pools, always active effects
    unique: bool = False
    # Only dropped by the boss that names it (EnemyTemplate.boss_unique)
    boss_only: bool = False
    description: str = ""
    effects: List[Effect] = field(default_factory=list)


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

    # ── Unique items (dens / portals only) ──
    "unique_lich_crown": ItemTemplate(
        slot=SLOT_HELMET, name="Crown of the Lich",
        base_stats={"armor": 4, "max_health": 20},
        stat_growth={"armor": 1.5, "max_health": 6},
        unique=True,
        description="20% of kills rise as allies for 10s",
        effects=[Effect("raise_dead", {"chance": 0.2, "lifetime": 10.0})],
    ),
    "unique_ember_boots": ItemTemplate(
        slot=SLOT_FEET, name="Boots of Embers",
        base_stats={"speed": 25, "armor": 2},
        stat_growth={"speed": 5, "armor": 1},
        unique=True,
        description="Leave a burning trail that scorches enemies",
        effects=[Effect("ember_trail", {"interval": 0.15, "radius": 30,
                                        "dps_pct": 0.5, "lifetime": 2.0})],
    ),
    "unique_bloodthirst_band": ItemTemplate(
        slot=SLOT_RING, name="Bloodthirst Band",
        base_stats={"damage": 4, "max_health": 10},
        stat_growth={"damage": 2, "max_health": 3},
        unique=True,
        description="Heal 8% of damage dealt; +50% damage below 30% HP",
        effects=[Effect("lifesteal", {"percent": 0.08}),
                 Effect("execute", {"threshold": 0.3, "bonus_pct": 0.5})],
    ),
    "unique_stormcaller": ItemTemplate(
        slot=SLOT_NECKLACE, name="Stormcaller Amulet",
        base_stats={"max_health": 15, "armor": 2},
        stat_growth={"max_health": 5, "armor": 1},
        unique=True,
        description="40% chance: sparks jump to 3 enemies for 60% damage",
        effects=[Effect("static_spark", {"chance": 0.4, "chains": 3, "radius": 250,
                                         "damage_pct": 0.6})],
    ),
    "unique_glacial_aegis": ItemTemplate(
        slot=SLOT_ARMOR, name="Glacial Aegis",
        base_stats={"armor": 8, "max_health": 20},
        stat_growth={"armor": 2.5, "max_health": 8},
        unique=True,
        description="35% chance to freeze melee attackers for 1.5s",
        effects=[Effect("retaliate_status", {"status": "freeze", "duration": 1.5,
                                             "chance": 0.35})],
    ),

    # ── Boss uniques (only from the bosses past the lava, as Mythic) ──
    "unique_frostbrand": ItemTemplate(
        slot=SLOT_CLOAK, name="Frostbrand Mantle",
        base_stats={"speed": 30, "armor": 4},
        stat_growth={"speed": 6, "armor": 1.5},
        unique=True, boss_only=True,
        description="Sword hits slow enemies 40% for 2s; 15% chance to freeze for 1s",
        effects=[Effect("apply_status", {"status": "slow", "duration": 2.0, "potency": 0.4}),
                 Effect("apply_status", {"status": "freeze", "duration": 1.0, "chance": 0.15})],
    ),
    "unique_umbral_band": ItemTemplate(
        slot=SLOT_RING, name="Umbral Band",
        base_stats={"damage": 8, "max_health": 10},
        stat_growth={"damage": 3, "max_health": 3},
        unique=True, boss_only=True,
        description="See 200 further in darkness; 20% chance to deal double damage",
        effects=[Effect("stat_add", {"vision": 200}), Effect("crit", {"chance": 0.2, "mult": 2.0})],
    ),
    "unique_abyssal_heart": ItemTemplate(
        slot=SLOT_NECKLACE, name="Heart of the Abyss",
        base_stats={"max_health": 40, "armor": 4},
        stat_growth={"max_health": 12, "armor": 1.5},
        unique=True, boss_only=True,
        description="+25% damage; kills heal 3% of max HP",
        effects=[Effect("stat_mult", {"damage": 1.25}), Effect("heal_on_kill", {"pct": 0.03})],
    ),
}


def droppable_template_ids(exclude: Iterable[str] = ()) -> List[str]:
    """Template ids for normal loot: no swords, no uniques, none in *exclude*."""
    excluded = set(exclude)
    return [
        tid for tid, t in ITEM_TEMPLATES.items()
        if t.slot != SLOT_SWORD and not t.unique and tid not in excluded
    ]


def roll_unique(exclude: Iterable[str] = ()) -> Optional[str]:
    """Pick a random unique template id not in *exclude* (None if none left)."""
    excluded = set(exclude)
    candidates = [tid for tid, t in ITEM_TEMPLATES.items()
                  if t.unique and not t.boss_only and tid not in excluded]
    return random.choice(candidates) if candidates else None

# Mapping: enemy template id -> list of item template ids that enemy drops
ENEMY_DROP_TABLE: Dict[str, List[str]] = {
    "skeleton": ["bone_helmet", "bone_armor", "bone_shoulderpads"],
    "slime": ["slime_belt", "slime_ring", "slime_necklace"],
    "bat": ["shadow_cloak", "shadow_legs", "shadow_feet"],
    "archer": ["hunter_helmet", "hunter_legs", "hunter_ring"],
    "big_slime": ["slime_belt", "slime_ring", "slime_necklace"],
    "skeleton_guard": ["bone_helmet", "bone_armor", "bone_shoulderpads"],
    "wraith": ["shadow_cloak", "shadow_legs", "shadow_feet"],
    "frost_wolf": ["hunter_helmet", "hunter_legs", "hunter_ring"],
    "ice_golem": ["hunter_helmet", "hunter_legs", "hunter_ring"],
    "shade": ["shadow_cloak", "shadow_legs", "shadow_feet"],
    "void_caster": ["shadow_cloak", "shadow_legs", "shadow_feet"],
    "abyssal_horror": ["bone_helmet", "bone_armor", "bone_shoulderpads"],
    "soul_reaper": ["bone_helmet", "bone_armor", "bone_shoulderpads"],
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
    curse_kills: int = 0  # progress toward lifting a liftable curse
    curse_lifted: bool = False  # lifted curses keep the boosted stats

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
    def rarity_rank(self) -> int:
        """Position in RARITY_ORDER: 0 = common, higher = rarer."""
        return RARITY_ORDER.index(self.rarity)

    @property
    def is_unique(self) -> bool:
        return self.template.unique

    @property
    def rarity_color(self) -> Tuple[int, int, int]:
        return UNIQUE_COLOR if self.is_unique else self.rarity_def.color

    @property
    def rarity_label(self) -> str:
        return "Unique" if self.is_unique else self.rarity_def.name

    @property
    def curse_text(self) -> str:
        """Curse description, with lifting progress for liftable curses."""
        cp = self.curse_penalty
        if not self.cursed or cp is None:
            return ""
        if cp.lift_after_kills > 0:
            left = cp.lift_after_kills - self.curse_kills
            return f"{cp.description} (lifts in {left} kills)"
        return cp.description

    def benefit_lines(self) -> List[str]:
        """Human-readable lines for the item's unique power and enchantment."""
        lines: List[str] = []
        if self.template.description:
            lines.append(f"[Unique: {self.template.description}]")
        if self.enchantment:
            edef = ENCHANTMENT_DEFS[self.enchantment]
            lines.append(f"[{edef.name}: {edef.description}]")
        return lines

    def drawback_lines(self) -> List[str]:
        """Human-readable lines for the item's curse."""
        if self.cursed and self.curse_penalty:
            return [f"[Curse: {self.curse_text}]"]
        return []

    def effect_lines(self) -> List[str]:
        return self.benefit_lines() + self.drawback_lines()

    @property
    def display_name(self) -> str:
        """Name with rarity, enchantment, and curse prefix."""
        parts: List[str] = []
        if self.cursed:
            parts.append("Cursed")
        elif self.curse_lifted:
            parts.append("Redeemed")
        if self.enchantment:
            parts.append(ENCHANTMENT_DEFS[self.enchantment].name)
        parts.append(self.template.name)
        return " ".join(parts)

    def stat(self, stat_name: str) -> float:
        """Current value of *stat_name*: rarity scales the base and (more) the per-level growth."""
        base = self.template.base_stats.get(stat_name, 0)
        growth = self.template.stat_growth.get(stat_name, 0)
        rdef = self.rarity_def
        value = (base * rdef.stat_multiplier
                 + growth * rdef.growth_multiplier * (self.level - 1))
        # Curse boost (kept when a curse lifts)
        if self.cursed or self.curse_lifted:
            value *= CURSE_STAT_MULTIPLIER
        return value

    def upgrade_cost(self, levels: int = 1) -> int:
        """XP cost to raise this item by *levels* levels."""
        t = self.template
        return sum(int(t.upgrade_base_cost * (lv ** t.upgrade_cost_exponent))
                   for lv in range(self.level, self.level + levels))

    def level_up(self, levels: int = 1) -> None:
        self.level += levels

    def cleanse(self) -> None:
        """Remove curse from this item (keeps boosted stats removed)."""
        self.cursed = False
        self.curse_penalty = None

    def register_kill(self) -> bool:
        """Count a kill toward lifting the curse.  Returns True if it lifted."""
        cp = self.curse_penalty
        if not self.cursed or cp is None or cp.lift_after_kills <= 0:
            return False
        self.curse_kills += 1
        if self.curse_kills < cp.lift_after_kills:
            return False
        self.cursed = False
        self.curse_penalty = None
        self.curse_lifted = True
        if self.enchantment is None:
            self.enchantment = cp.lift_enchantment
        elif self.rarity_rank < RARITY_ORDER.index(MAX_UPGRADED_RARITY):
            self.rarity = RARITY_ORDER[self.rarity_rank + 1]
        return True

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

    @staticmethod
    def slots_for(item: Item) -> List[str]:
        """Equipment slots that can hold *item* (e.g. both ring slots)."""
        return [s for s in EQUIPMENT_SLOTS if SLOT_ACCEPTS.get(s, s) == item.slot]

    def free_slot_for(self, item: Item) -> Optional[str]:
        """First empty slot that can hold *item*, or None if all are taken."""
        for slot in self.slots_for(item):
            if self.slots.get(slot) is None:
                return slot
        return None

    def equip(self, item: Item, slot: Optional[str] = None) -> Optional[Item]:
        """Equip *item* into *slot* (default: first free compatible slot,
        else the first compatible one).  Returns the replaced item (or None).
        """
        if slot is None:
            slot = self.free_slot_for(item) or self.slots_for(item)[0]
        if slot not in self.slots_for(item):
            raise ValueError(f"{item.template_id} cannot go in slot {slot}")
        old = self.slots.get(slot)
        self.slots[slot] = item
        return old

    def unequip(self, slot: str) -> Optional[Item]:
        old = self.slots.get(slot)
        self.slots[slot] = None
        return old

    def get(self, slot: str) -> Optional[Item]:
        return self.slots.get(slot)

    def total_stat(self, stat_name: str) -> float:
        """Sum an item stat across all equipped non-sword items.

        The sword's stats come from :class:`SwordUpgrades`; set bonuses and
        curses are effects (see :meth:`active_effects`).
        """
        return sum(item.stat(stat_name) for slot, item in self.equipped_items()
                   if slot != SLOT_SWORD)

    def active_effects(self) -> List[Effect]:
        """All effects from unique items, enchantments, curses, and set tiers."""
        effects: List[Effect] = []
        for _, item in self.equipped_items():
            effects.extend(item.template.effects)
            if item.enchantment:
                effects.extend(ENCHANTMENT_DEFS[item.enchantment].effects)
            if item.cursed and item.curse_penalty:
                effects.extend(item.curse_penalty.effects)
        for tiers in self.active_set_tiers().values():
            for tier in tiers:
                effects.extend(tier.effects)
        return effects

    def register_kill(self) -> List[Item]:
        """Count a kill for liftable curses.  Returns items whose curse lifted."""
        return [item for _, item in self.equipped_items() if item.register_kill()]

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

    def active_set_tiers(self) -> Dict[str, List[SetTier]]:
        """Return dict of set_id -> unlocked tiers (sets with none are omitted)."""
        result: Dict[str, List[SetTier]] = {}
        for sid, count in self.set_piece_counts().items():
            if sid in ITEM_SETS:
                tiers = ITEM_SETS[sid].active_tiers(count)
                if tiers:
                    result[sid] = tiers
        return result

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
    """A persistent, ranked sword skill bought with XP.

    Rank *r* applies ``Effect(effect_id, rank_params[r - 1])``; the description
    is formatted with that rank's params.  A skill with ``requires`` can only be
    bought once its parent skill has at least rank 1.
    """

    name: str
    description: str
    effect_id: str
    rank_params: List[Dict[str, float]]
    base_cost: int
    cost_mult: float = 3.0  # rank r costs base_cost * cost_mult ** (r - 1)
    requires: Optional[str] = None

    @property
    def max_rank(self) -> int:
        return len(self.rank_params)

    def describe(self, rank: int) -> str:
        return self.description.format(**self.rank_params[rank - 1])

    def cost(self, rank: int) -> int:
        """XP cost of buying *rank* (1-based)."""
        return int(self.base_cost * self.cost_mult ** (rank - 1))

    def effects_at(self, rank: int) -> List[Effect]:
        """The skill's effects at *rank* (cached: effect state is keyed by params)."""
        key = (self.name, rank)
        if key not in _skill_effects_cache:
            _skill_effects_cache[key] = [Effect(self.effect_id, self.rank_params[rank - 1])]
        return _skill_effects_cache[key]


_skill_effects_cache: Dict[Tuple[str, int], List[Effect]] = {}


# Add new sword skills here to extend the system.  Branches: sustain
# (Lifesteal -> Second Wind), offense (Critical Strike -> Executioner),
# reach (Cleave -> Whirlwind), plus Knockback.
SWORD_SKILL_DEFS: Dict[str, SwordSkillDef] = {
    "lifesteal": SwordSkillDef(
        "Lifesteal", "Heal {percent:.0%} of damage dealt", "lifesteal",
        [{"percent": 0.10}, {"percent": 0.13}, {"percent": 0.16}], base_cost=40,
    ),
    "second_wind": SwordSkillDef(
        "Second Wind", "Kills heal {pct:.0%} of max HP", "heal_on_kill",
        [{"pct": 0.01}, {"pct": 0.02}, {"pct": 0.03}], base_cost=300,
        requires="lifesteal",
    ),
    "critical_strike": SwordSkillDef(
        "Critical Strike", "{chance:.0%} chance to deal {mult:.0f}x damage", "crit",
        [{"chance": 0.10, "mult": 2.0}, {"chance": 0.15, "mult": 2.0},
         {"chance": 0.20, "mult": 2.0}], base_cost=200,
    ),
    "executioner": SwordSkillDef(
        "Executioner", "+{bonus_pct:.0%} damage vs enemies under {threshold:.0%} HP",
        "execute",
        [{"threshold": 0.3, "bonus_pct": 0.30}, {"threshold": 0.3, "bonus_pct": 0.45},
         {"threshold": 0.3, "bonus_pct": 0.60}], base_cost=400,
        requires="critical_strike",
    ),
    "cleave": SwordSkillDef(
        "Cleave", "Splash {pct:.0%} of hit damage within {radius:.0f} px",
        "cleave",
        [{"pct": 0.25, "radius": 90}, {"pct": 0.40, "radius": 90},
         {"pct": 0.55, "radius": 90}], base_cost=250,
    ),
    "whirlwind": SwordSkillDef(
        "Whirlwind", "Every {every:.0f}th swing sweeps a full circle", "whirlwind",
        [{"every": 6}, {"every": 5}, {"every": 4}], base_cost=500,
        requires="cleave",
    ),
    "knockback": SwordSkillDef(
        "Knockback", "Hits push enemies {distance:.0f} px away (not bosses)", "knockback",
        [{"distance": 40}, {"distance": 70}, {"distance": 100}], base_cost=150,
    ),
}


class SwordUpgrades:
    """Tracks independent stat levels and skill ranks for the sword."""

    def __init__(self) -> None:
        self.stat_levels: Dict[str, int] = {name: 1 for name in SWORD_STAT_DEFS}
        self.skill_ranks: Dict[str, int] = {}  # skill id -> rank (absent = 0)

    def stat_value(self, name: str) -> float:
        defn = SWORD_STAT_DEFS[name]
        level = self.stat_levels.get(name, 1)
        return defn.base_value + defn.growth * (level - 1)

    def stat_upgrade_cost(self, name: str, levels: int = 1) -> int:
        """XP cost to raise sword stat *name* by *levels* levels."""
        defn = SWORD_STAT_DEFS[name]
        level = self.stat_levels.get(name, 1)
        return sum(int(defn.base_cost * (lv ** defn.cost_exponent))
                   for lv in range(level, level + levels))

    def upgrade_stat(self, name: str, levels: int = 1) -> None:
        self.stat_levels[name] = self.stat_levels.get(name, 1) + levels

    # --- Skills ---

    def rank(self, skill_id: str) -> int:
        return self.skill_ranks.get(skill_id, 0)

    def is_maxed(self, skill_id: str) -> bool:
        return self.rank(skill_id) >= SWORD_SKILL_DEFS[skill_id].max_rank

    def is_locked(self, skill_id: str) -> bool:
        """True while the skill's parent has not been bought yet."""
        parent = SWORD_SKILL_DEFS[skill_id].requires
        return parent is not None and self.rank(parent) < 1

    def next_cost(self, skill_id: str) -> int:
        return SWORD_SKILL_DEFS[skill_id].cost(self.rank(skill_id) + 1)

    def can_buy(self, skill_id: str) -> bool:
        return not self.is_locked(skill_id) and not self.is_maxed(skill_id)

    def buy_rank(self, skill_id: str) -> None:
        self.skill_ranks[skill_id] = self.rank(skill_id) + 1

    def active_effects(self) -> List[Effect]:
        """Effects from every skill at its current rank."""
        return [eff for sid, rank in self.skill_ranks.items()
                if sid in SWORD_SKILL_DEFS and rank > 0
                for eff in SWORD_SKILL_DEFS[sid].effects_at(rank)]

    def to_dict(self) -> dict:
        return {
            "stat_levels": dict(self.stat_levels),
            "skill_ranks": dict(self.skill_ranks),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SwordUpgrades":
        obj = cls()
        for name in SWORD_STAT_DEFS:
            obj.stat_levels[name] = data.get("stat_levels", {}).get(name, 1)
        ranks = data.get("skill_ranks")
        if ranks is None:
            # Old saves stored a list of bought (single-rank) skills
            ranks = {sid: 1 for sid in data.get("skills", [])}
        obj.skill_ranks = {sid: min(r, SWORD_SKILL_DEFS[sid].max_rank)
                           for sid, r in ranks.items() if sid in SWORD_SKILL_DEFS}
        return obj
