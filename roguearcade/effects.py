"""Effect system – data-driven hooks for enchantments, sets, skills and curses.

An :class:`Effect` is an effect id plus parameters.  Anything that grants the
player a bonus or drawback (enchantments, set bonuses, sword skills, curses,
future perks …) carries a list of effects instead of hardcoded fields.

Each :class:`EffectDef` can:

* modify player stats passively (``stat_mode`` = ``"add"`` or ``"mult"``;
  the effect's params are then ``{stat_name: value}``), and/or
* react to game events through hooks: ``before_hit`` (may change
  ``event.damage``), ``on_hit``, ``on_damaged``, ``on_kill``, ``on_tick`` and
  ``on_use`` (consumables).  Every hook is called as ``hook(event, params)``.

Hooks that create world objects (explosions, patches, allies, beams) hand
them to ``event.player.emit``; ``GameView`` adds them to the world.

Known stat names: ``max_health``, ``armor``, ``speed``, ``damage``, ``range``,
``arc``, ``damage_taken``, ``pickup_radius``.

Add new effects by writing a hook function and registering it in
``EFFECT_DEFS``.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Dict, Iterable, List, Optional

from roguearcade.areas import Beam, Explosion, GroundPatch

if TYPE_CHECKING:
    from roguearcade.enemies import Enemy
    from roguearcade.player import Player


# ---------------------------------------------------------------------------
# Events passed to hooks
# ---------------------------------------------------------------------------


@dataclass
class HitEvent:
    """The player's sword hit an enemy.  *enemies* is every hostile enemy."""
    player: "Player"
    enemy: "Enemy"
    damage: float
    enemies: List["Enemy"] = field(default_factory=list)


@dataclass
class DamagedEvent:
    """The player took damage.  *attacker* is None for projectiles."""
    player: "Player"
    attacker: Optional["Enemy"]
    damage: float


@dataclass
class KillEvent:
    """An enemy died while the player was fighting it."""
    player: "Player"
    enemy: "Enemy"
    enemies: List["Enemy"] = field(default_factory=list)


@dataclass
class TickEvent:
    """Called once per frame."""
    player: "Player"
    dt: float


@dataclass
class UseEvent:
    """The player used a consumable."""
    player: "Player"


Hook = Callable[[Any, Dict[str, Any]], None]


# ---------------------------------------------------------------------------
# Effect definitions
# ---------------------------------------------------------------------------


@dataclass
class EffectDef:
    """Definition for one kind of effect."""
    name: str
    stat_mode: Optional[str] = None  # "add" / "mult": params are stat modifiers
    before_hit: Optional[Hook] = None
    on_hit: Optional[Hook] = None
    on_damaged: Optional[Hook] = None
    on_kill: Optional[Hook] = None
    on_tick: Optional[Hook] = None
    on_use: Optional[Hook] = None


@dataclass
class Effect:
    """An effect instance: an id into ``EFFECT_DEFS`` plus its parameters."""
    effect_id: str
    params: Dict[str, Any] = field(default_factory=dict)

    @property
    def defn(self) -> EffectDef:
        return EFFECT_DEFS[self.effect_id]


# --- Hook implementations ---------------------------------------------------


def _lifesteal(event: HitEvent, params: Dict[str, Any]) -> None:
    event.player.heal(event.damage * params["percent"])


def _thorns(event: DamagedEvent, params: Dict[str, Any]) -> None:
    if event.attacker is not None:
        event.attacker.take_damage(event.damage * params["reflect_pct"])


def _regen(event: TickEvent, params: Dict[str, Any]) -> None:
    event.player.heal(params["hp_per_sec"] * event.dt)


def _apply_status(event: HitEvent, params: Dict[str, Any]) -> None:
    """Apply a status to the hit enemy.

    Params: ``status`` (id into STATUS_DEFS), ``duration``, optional
    ``chance`` (0-1), and ``potency`` (absolute) and/or ``potency_pct``
    (fraction of the hit's damage).
    """
    if random.random() > params.get("chance", 1.0):
        return
    potency = params.get("potency", 0.0) + params.get("potency_pct", 0.0) * event.damage
    event.enemy.apply_status(params["status"], params["duration"], potency)


def _retaliate_status(event: DamagedEvent, params: Dict[str, Any]) -> None:
    """Apply a status to the enemy that hit the player (same params as apply_status)."""
    if event.attacker is None or random.random() > params.get("chance", 1.0):
        return
    potency = params.get("potency", 0.0) + params.get("potency_pct", 0.0) * event.damage
    event.attacker.apply_status(params["status"], params["duration"], potency)


def _execute(event: HitEvent, params: Dict[str, Any]) -> None:
    """Bonus damage against enemies below a health threshold."""
    if event.enemy.health <= event.enemy.max_health * params["threshold"]:
        event.damage *= 1.0 + params["bonus_pct"]


def _static_spark(event: HitEvent, params: Dict[str, Any]) -> None:
    """Chance for a spark to chain from the hit enemy to nearby enemies.

    Params: ``chance``, ``chains`` (number of jumps), ``radius``,
    ``damage_pct`` (fraction of the hit's damage per jump).
    """
    if random.random() > params["chance"]:
        return
    source = event.enemy
    hit = {id(source)}
    for _ in range(int(params.get("chains", 1))):
        candidates = [
            e for e in event.enemies
            if e.alive and not e.untargetable and id(e) not in hit
            and math.hypot(e.x - source.x, e.y - source.y) < params["radius"]
        ]
        if not candidates:
            break
        target = min(candidates, key=lambda e: math.hypot(e.x - source.x, e.y - source.y))
        target.take_damage(event.damage * params["damage_pct"])
        event.player.emit(Beam(source.x, source.y, target.x, target.y))
        hit.add(id(target))
        source = target


def _buff(event: Any, params: Dict[str, Any]) -> None:
    """Give the player a timed buff (see buffs.BUFF_DEFS)."""
    event.player.add_buff(params["buff"], params["duration"])


def _heal_pct(event: UseEvent, params: Dict[str, Any]) -> None:
    event.player.heal(event.player.max_health * params["pct"])


def _bomb(event: UseEvent, params: Dict[str, Any]) -> None:
    """Explosion around the player that only hurts enemies."""
    p = event.player
    p.emit(Explosion(
        p.x, p.y, params["radius"], p.attack_damage * params["damage_mult"],
        hurts_player=False,
    ))


def _raise_dead(event: KillEvent, params: Dict[str, Any]) -> None:
    """Chance for a killed enemy to rise as a temporary ally."""
    enemy = event.enemy
    if enemy.ally or enemy.template.base_damage <= 0:
        return
    if random.random() < params["chance"]:
        event.player.emit(enemy.clone_as_ally(params["lifetime"]))


def _ember_trail(event: TickEvent, params: Dict[str, Any]) -> None:
    """Leave burning patches that hurt enemies while the player moves.

    Params: ``interval``, ``radius``, ``dps_pct`` (of sword damage), ``lifetime``.
    """
    p = event.player
    state = p.effect_state.setdefault(id(params), {"timer": 0.0})
    state["timer"] -= event.dt
    if state["timer"] > 0 or not p.is_moving:
        return
    state["timer"] = params["interval"]
    p.emit(GroundPatch(
        p.x, p.y, params["radius"], p.attack_damage * params["dps_pct"],
        params["lifetime"], (255, 120, 30), hurts_player=False, hurts_enemies=True,
    ))


# Add new effects here to extend the system
EFFECT_DEFS: Dict[str, EffectDef] = {
    "stat_add": EffectDef("Stat Bonus", stat_mode="add"),
    "stat_mult": EffectDef("Stat Multiplier", stat_mode="mult"),
    "lifesteal": EffectDef("Lifesteal", on_hit=_lifesteal),
    "thorns": EffectDef("Thorns", on_damaged=_thorns),
    "regen": EffectDef("Regeneration", on_tick=_regen),
    "apply_status": EffectDef("Apply Status", on_hit=_apply_status),
    "retaliate_status": EffectDef("Retaliate", on_damaged=_retaliate_status),
    "execute": EffectDef("Executioner", before_hit=_execute),
    "static_spark": EffectDef("Static", on_hit=_static_spark),
    "buff_on_kill": EffectDef("Buff on Kill", on_kill=_buff),
    "raise_dead": EffectDef("Raise Dead", on_kill=_raise_dead),
    "ember_trail": EffectDef("Ember Trail", on_tick=_ember_trail),
    # Consumable effects (fire on use)
    "buff": EffectDef("Buff", on_use=_buff),
    "heal": EffectDef("Heal", on_use=_heal_pct),
    "bomb": EffectDef("Bomb", on_use=_bomb),
}


# ---------------------------------------------------------------------------
# Aggregation and dispatch
# ---------------------------------------------------------------------------


def stat_add(effects: Iterable[Effect], stat_name: str) -> float:
    """Sum additive modifiers for *stat_name*."""
    return sum(
        e.params.get(stat_name, 0.0) for e in effects if e.defn.stat_mode == "add"
    )


def stat_mult(effects: Iterable[Effect], stat_name: str) -> float:
    """Multiply multiplicative modifiers for *stat_name*."""
    mult = 1.0
    for e in effects:
        if e.defn.stat_mode == "mult":
            mult *= e.params.get(stat_name, 1.0)
    return mult


def trigger(effects: Iterable[Effect], hook: str, event: Any) -> None:
    """Call *hook* (e.g. ``"on_hit"``) on every effect that defines it."""
    for e in effects:
        fn = getattr(e.defn, hook)
        if fn is not None:
            fn(event, e.params)
