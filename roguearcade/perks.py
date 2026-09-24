"""In-run perks – pick one of three on every level-up.

Levels come from XP *earned* this run (spending XP does not lose levels),
normalized by distance so deeper enemies don't level you faster.
Each perk is a list of effects (see ``effects.py``) and can be taken up to
``max_stacks`` times; every stack adds its effects again.  Perks are lost on
death like equipment.

Level-up cards mix perks with abilities (see ``abilities.py``):
``roll_level_choices`` builds the cards.

Add new perks by adding entries to ``PERK_DEFS``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Dict, List, Tuple

from roguearcade.abilities import ability_options, pick_ability
from roguearcade.constants import (
    ABILITY_CARD_CHANCE,
    ABILITY_SLOTS,
    LEVEL_BASE_XP,
    LEVEL_XP_GROWTH,
    PERK_CHOICES,
)
from roguearcade.effects import Effect

if TYPE_CHECKING:
    from roguearcade.player import Player

PERK = "perk"
ABILITY = "ability"


@dataclass
class PerkDef:
    name: str
    description: str  # per stack
    color: Tuple[int, int, int]
    effects: List[Effect] = field(default_factory=list)
    max_stacks: int = 1
    weight: float = 1.0  # relative chance to be offered


# Add new perks here to extend the system
PERK_DEFS: Dict[str, PerkDef] = {
    # --- Stats ---
    "vigor": PerkDef(
        "Vigor", "+20 max HP", (220, 70, 70),
        [Effect("stat_add", {"max_health": 20})], max_stacks=5,
    ),
    "toughness": PerkDef(
        "Toughness", "+4 armor", (170, 170, 190),
        [Effect("stat_add", {"armor": 4})], max_stacks=5,
    ),
    "swiftness": PerkDef(
        "Swiftness", "+8% move speed", (120, 220, 255),
        [Effect("stat_mult", {"speed": 1.08})], max_stacks=5,
    ),
    "sharpened_edge": PerkDef(
        "Sharpened Edge", "+10% sword damage", (230, 230, 240),
        [Effect("stat_mult", {"damage": 1.10})], max_stacks=5,
    ),
    "long_reach": PerkDef(
        "Long Reach", "+15 sword range", (200, 200, 120),
        [Effect("stat_add", {"range": 15})], max_stacks=4,
    ),
    "wide_swing": PerkDef(
        "Wide Swing", "+12 degrees sword arc", (200, 170, 120),
        [Effect("stat_add", {"arc": 12})], max_stacks=4,
    ),
    "regeneration": PerkDef(
        "Regeneration", "Regenerate 1 HP/sec", (80, 220, 180),
        [Effect("regen", {"hp_per_sec": 1.0})], max_stacks=5,
    ),
    "magnetism": PerkDef(
        "Magnetism", "+80 pickup radius", (200, 200, 220),
        [Effect("stat_add", {"pickup_radius": 80})], max_stacks=2,
    ),
    "scavenger": PerkDef(
        "Scavenger", "+50% potion drop chance", (220, 120, 200),
        [Effect("stat_add", {"consumable_find": 0.5})], max_stacks=2,
    ),
    # --- On-hit ---
    "bloodlust": PerkDef(
        "Bloodlust", "Heal 3% of damage dealt", (200, 40, 70),
        [Effect("lifesteal", {"percent": 0.03})], max_stacks=3,
    ),
    "kindling": PerkDef(
        "Kindling", "Sword hits burn for 20% of hit damage over 3s", (255, 120, 40),
        [Effect("apply_status", {"status": "burn", "duration": 3.0, "potency_pct": 0.067})],
    ),
    "frostbite": PerkDef(
        "Frostbite", "Sword hits slow enemies by 30% for 1.5s", (140, 210, 255),
        [Effect("apply_status", {"status": "slow", "duration": 1.5, "potency": 0.3})],
    ),
    "toxic_blade": PerkDef(
        "Toxic Blade", "Hits poison for 3% of hit damage/s for 4s (stacks)", (110, 210, 60),
        [Effect("apply_status", {"status": "poison", "duration": 4.0, "potency_pct": 0.03})],
        max_stacks=3,
    ),
    "executioners_eye": PerkDef(
        "Executioner's Eye", "+40% damage to enemies below 30% HP", (230, 60, 60),
        [Effect("execute", {"threshold": 0.3, "bonus_pct": 0.4})], max_stacks=2,
    ),
    "arc_lightning": PerkDef(
        "Arc Lightning", "20% chance: a spark jumps to 2 enemies for 40% damage", (170, 220, 255),
        [Effect("static_spark", {"chance": 0.2, "chains": 2, "radius": 220,
                                 "damage_pct": 0.4})], max_stacks=2, weight=0.7,
    ),
    # --- Other triggers ---
    "thorned_hide": PerkDef(
        "Thorned Hide", "Reflect 15% of melee damage taken", (180, 220, 80),
        [Effect("thorns", {"reflect_pct": 0.15})], max_stacks=3,
    ),
    "adrenaline": PerkDef(
        "Adrenaline", "Kills grant +25% speed for 3s", (255, 200, 90),
        [Effect("buff_on_kill", {"buff": "momentum", "duration": 3.0})],
    ),
    "necromancy": PerkDef(
        "Necromancy", "5% of kills rise as allies for 8s", (120, 255, 160),
        [Effect("raise_dead", {"chance": 0.05, "lifetime": 8.0})], max_stacks=2, weight=0.6,
    ),
    # --- Abilities ---
    "arcane_focus": PerkDef(
        "Arcane Focus", "-8% ability cooldowns", (170, 140, 255),
        [Effect("stat_mult", {"cooldown": 0.92})], max_stacks=3,
    ),
    # --- Trade-offs ---
    "glass_cannon": PerkDef(
        "Glass Cannon", "+30% sword damage, but +20% damage taken", (255, 90, 160),
        [Effect("stat_mult", {"damage": 1.30, "damage_taken": 1.20})], weight=0.6,
    ),
}


def xp_to_next_level(level: int) -> int:
    """XP that must be earned to go from *level* to *level* + 1."""
    return int(LEVEL_BASE_XP * LEVEL_XP_GROWTH ** (level - 1))


def roll_perk_choices(owned: Dict[str, int], count: int = PERK_CHOICES) -> List[str]:
    """Pick up to *count* distinct perks that are not at max stacks."""
    pool = [pid for pid, p in PERK_DEFS.items() if owned.get(pid, 0) < p.max_stacks]
    choices: List[str] = []
    while pool and len(choices) < count:
        pid = random.choices(pool, weights=[PERK_DEFS[p].weight for p in pool])[0]
        choices.append(pid)
        pool.remove(pid)
    return choices


def roll_level_choices(player: "Player", count: int = PERK_CHOICES) -> List[Tuple[str, str]]:
    """Level-up cards: (PERK, perk id) or (ABILITY, ability id), all distinct.

    Each card is an ability with ABILITY_CARD_CHANCE; while an ability slot is
    free at least one card is an ability.
    """
    abilities = ability_options(player.abilities)
    perks = roll_perk_choices(player.perks, count)
    choices: List[Tuple[str, str]] = []
    for _ in range(count):
        if abilities and (not perks or random.random() < ABILITY_CARD_CHANCE):
            aid = pick_ability(abilities)
            abilities.remove(aid)
            choices.append((ABILITY, aid))
        elif perks:
            choices.append((PERK, perks.pop()))
    has_ability = any(kind == ABILITY for kind, _ in choices)
    if len(player.abilities) < ABILITY_SLOTS and abilities and choices and not has_ability:
        choices[-1] = (ABILITY, pick_ability(abilities))
    random.shuffle(choices)
    return choices
