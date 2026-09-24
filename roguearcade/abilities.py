"""Abilities – up to ``ABILITY_SLOTS`` per run, learned and leveled on level-up.

An ability is *active* (cast with its slot's key toward the mouse, then on
cooldown) or *passive*.  A passive either auto-casts whenever its cooldown is
ready (it has an ``effect`` and a ``cooldown``) or works continuously through
an *attachment* that follows the player (see ``attachments.py``).

Behaviour lives in effect hooks (``on_cast`` in ``effects.py``); an ability
holds the effect id and its params.  Params grow per level (``per_level``) and
at milestone levels (``milestones``, e.g. an extra projectile at level 3).
Damage params are multiples of sword damage.  Abilities are lost on death.

Add new abilities by adding entries to ``ABILITY_DEFS``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from roguearcade.attachments import Aura, Orbiter
from roguearcade.constants import ABILITY_SLOTS
from roguearcade.effects import Effect

ACTIVE = "active"
PASSIVE = "passive"


@dataclass
class AbilityDef:
    name: str
    kind: str  # ACTIVE or PASSIVE
    color: Tuple[int, int, int]
    description: str  # formatted with the level's params, e.g. "{damage_mult:.0%}"
    params: Dict[str, Any]  # level 1 params (for the effect / attachment)
    effect: Optional[str] = None  # effect id whose on_cast hook runs on cast
    per_level: Dict[str, float] = field(default_factory=dict)  # added per level above 1
    # Added once the ability reaches the level (cumulative), e.g. {3: {"count": 1}}
    milestones: Dict[int, Dict[str, float]] = field(default_factory=dict)
    milestone_text: Dict[int, str] = field(default_factory=dict)  # extra description lines
    cooldown: float = 0.0  # seconds; a passive with a cooldown auto-casts
    cooldown_per_level: float = 0.0
    # Continuous passives: builds the attachment from the level's params
    attachment: Optional[Callable[[Dict[str, Any]], Any]] = None
    max_level: int = 5
    weight: float = 1.0  # relative chance to be offered
    sound: str = "cast"  # played on cast (see audio.py)

    def params_at(self, level: int) -> Dict[str, Any]:
        params = dict(self.params)
        for key, step in self.per_level.items():
            params[key] += step * (level - 1)
        for at, bumps in self.milestones.items():
            if level >= at:
                for key, bump in bumps.items():
                    params[key] += bump
        return params

    def effects_at(self, level: int) -> List[Effect]:
        """The ability's effects at *level* (cached: effect state is keyed by params)."""
        key = (self.name, level)
        if key not in _effects_cache:
            _effects_cache[key] = (
                [Effect(self.effect, self.params_at(level))] if self.effect else []
            )
        return _effects_cache[key]

    def cooldown_at(self, level: int) -> float:
        return max(0.5, self.cooldown + self.cooldown_per_level * (level - 1))

    def describe(self, level: int) -> str:
        text = self.description.format(**self.params_at(level))
        extra = [line for at, line in sorted(self.milestone_text.items()) if level >= at]
        return " ".join([text] + extra)

    @property
    def auto_casts(self) -> bool:
        return self.kind == PASSIVE and self.effect is not None and self.cooldown > 0

    @property
    def kind_label(self) -> str:
        if self.kind == ACTIVE:
            return "Active"
        return "Passive (auto)" if self.auto_casts else "Passive"


_effects_cache: Dict[Tuple[str, int], List[Effect]] = {}


@dataclass
class OwnedAbility:
    """An ability the player has this run."""
    ability_id: str
    level: int = 1
    cooldown: float = 0.0  # seconds until it can be cast again
    cooldown_total: float = 0.0  # length of the current cooldown (for the HUD)

    @property
    def defn(self) -> AbilityDef:
        return ABILITY_DEFS[self.ability_id]


# Add new abilities here to extend the system
ABILITY_DEFS: Dict[str, AbilityDef] = {
    # --- Active ---
    "dash": AbilityDef(
        "Dash", ACTIVE, (120, 220, 255),
        "Dash {distance:.0f} px toward the cursor, invulnerable while dashing.",
        {"distance": 220, "duration": 0.18, "trail": 0, "trail_dps_pct": 0.6},
        effect="dash", per_level={"distance": 30}, sound="dash",
        milestones={3: {"trail": 1}}, milestone_text={3: "Leaves a burning trail."},
        cooldown=4.0, cooldown_per_level=-0.3,
    ),
    "fireball": AbilityDef(
        "Fireball", ACTIVE, (255, 130, 40),
        "Hurl {count:.0f} fireball(s) that explode for {damage_mult:.0%} sword damage "
        "(radius {radius:.0f}) and burn.",
        {"count": 1, "damage_mult": 1.5, "radius": 70, "burn_pct": 0.1, "speed": 520},
        effect="fireball", per_level={"damage_mult": 0.3, "radius": 10}, sound="fireball",
        milestones={3: {"count": 1}, 5: {"count": 1}},
        cooldown=3.0,
    ),
    "ground_slam": AbilityDef(
        "Ground Slam", ACTIVE, (210, 170, 100),
        "Slam the ground for {damage_mult:.0%} sword damage around you (radius "
        "{radius:.0f}), stunning for {status_duration:.1f}s.",
        {"radius": 130, "damage_mult": 1.2, "status": "stun", "status_duration": 0.8,
         "color": (210, 170, 100)},
        effect="nova", per_level={"damage_mult": 0.25, "radius": 15, "status_duration": 0.2},
        sound="explosion",
        cooldown=7.0, cooldown_per_level=-0.5,
    ),
    "frost_nova": AbilityDef(
        "Frost Nova", ACTIVE, (150, 220, 255),
        "Freeze enemies around you (radius {radius:.0f}) for {status_duration:.1f}s "
        "and deal {damage_mult:.0%} sword damage.",
        {"radius": 180, "damage_mult": 0.4, "status": "freeze", "status_duration": 1.5,
         "color": (150, 220, 255)},
        effect="nova", per_level={"radius": 20, "status_duration": 0.3}, sound="nova",
        cooldown=10.0, cooldown_per_level=-0.8,
    ),
    "chain_lightning": AbilityDef(
        "Chain Lightning", ACTIVE, (170, 220, 255),
        "Strike the enemy nearest the cursor for {damage_mult:.0%} sword damage, "
        "jumping to {chains:.0f} more.",
        {"range": 450, "damage_mult": 1.0, "chains": 3, "radius": 220},
        effect="chain_cast", per_level={"damage_mult": 0.2, "chains": 1}, sound="lightning",
        cooldown=4.0,
    ),
    "bone_army": AbilityDef(
        "Bone Army", ACTIVE, (220, 220, 200),
        "Raise {count:.0f} skeletons that fight for you for {lifetime:.0f}s.",
        {"template": "skeleton", "count": 2, "lifetime": 8},
        effect="summon_allies", per_level={"lifetime": 2}, sound="summon",
        milestones={3: {"count": 1}, 5: {"count": 1}},
        cooldown=18.0, cooldown_per_level=-1.5, weight=0.8,
    ),
    "war_cry": AbilityDef(
        "War Cry", ACTIVE, (255, 90, 60),
        "+30% damage and +20% speed for {duration:.0f}s. Enemies within {radius:.0f} "
        "take {vulnerable:.0%} more damage for {vulnerable_duration:.0f}s.",
        {"buff": "war_cry", "duration": 5, "radius": 200, "vulnerable": 0.25,
         "vulnerable_duration": 4},
        effect="war_cry", per_level={"duration": 1, "vulnerable": 0.05},
        cooldown=15.0,
    ),
    # --- Passive ---
    "orbiting_blades": AbilityDef(
        "Orbiting Blades", PASSIVE, (214, 224, 240),
        "{count:.0f} blades circle you, each hit dealing {damage_mult:.0%} sword damage.",
        {"count": 2, "orbit_radius": 90, "damage_mult": 0.5, "hit_interval": 0.5,
         "spin": 3.2},
        per_level={"damage_mult": 0.15}, milestones={2: {"count": 1}, 4: {"count": 1}},
        attachment=Orbiter,
    ),
    "immolation": AbilityDef(
        "Immolation", PASSIVE, (255, 110, 40),
        "Burn enemies within {radius:.0f} for {dps_mult:.0%} sword damage per second.",
        {"radius": 110, "dps_mult": 0.3, "color": (255, 110, 40)},
        per_level={"dps_mult": 0.1, "radius": 15},
        attachment=Aura,
    ),
    "thunderstrike": AbilityDef(
        "Thunderstrike", PASSIVE, (255, 240, 130),
        "Lightning strikes {count:.0f} enemy(s) within {range:.0f} for {damage_mult:.0%} "
        "sword damage, stunning briefly.",
        {"count": 1, "range": 400, "damage_mult": 1.8, "stun": 0.3},
        effect="thunderstrike", per_level={"damage_mult": 0.3}, sound="lightning",
        milestones={3: {"count": 1}, 5: {"count": 1}},
        cooldown=3.0, cooldown_per_level=-0.25,
    ),
}


def ability_options(owned: List[OwnedAbility]) -> List[str]:
    """Abilities a level-up may offer: new ones while a slot is free, or level-ups."""
    have = {a.ability_id: a for a in owned}
    options = [aid for aid, a in have.items() if a.level < a.defn.max_level]
    if len(owned) < ABILITY_SLOTS:
        options += [aid for aid in ABILITY_DEFS if aid not in have]
    return options


def pick_ability(options: List[str]) -> str:
    return random.choices(options, weights=[ABILITY_DEFS[a].weight for a in options])[0]
