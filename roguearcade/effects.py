"""Effect system – data-driven hooks for enchantments, sets, skills and curses.

An :class:`Effect` is an effect id plus parameters.  Anything that grants the
player a bonus or drawback (enchantments, set bonuses, sword skills, curses,
future perks …) carries a list of effects instead of hardcoded fields.

Each :class:`EffectDef` can:

* modify player stats passively (``stat_mode`` = ``"add"`` or ``"mult"``;
  the effect's params are then ``{stat_name: value}``), and/or
* react to game events through hooks: ``before_hit`` (may change
  ``event.damage``), ``on_hit``, ``on_damaged``, ``on_kill``, ``on_tick`` and
  ``on_use`` (consumables), ``on_cast`` (abilities, see ``abilities.py``) and
  ``on_swing`` (may change a sword swing's ``arc`` / ``damage``).
  Every hook is called as ``hook(event, params)``.

Hooks that create world objects (explosions, patches, allies, beams) hand
them to ``event.player.emit``; ``GameView`` adds them to the world.

Known stat names: ``max_health``, ``armor``, ``speed``, ``damage``, ``range``,
``arc``, ``damage_taken``, ``pickup_radius``, ``cooldown`` (ability cooldowns,
multiplicative), ``vision`` (extra sight radius in dark areas).

Add new effects by writing a hook function and registering it in
``EFFECT_DEFS``.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Dict, Iterable, List, Optional

from roguearcade.areas import Beam, Explosion, GroundPatch
from roguearcade.enemies import Enemy, Projectile, difficulty_at

if TYPE_CHECKING:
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
    crit: bool = False  # set by a before_hit crit effect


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
class SwingEvent:
    """The player starts a sword swing; hooks may change *arc* (degrees) or *damage*."""
    player: "Player"
    arc: float
    damage: float


@dataclass
class TickEvent:
    """Called once per frame."""
    player: "Player"
    dt: float


@dataclass
class UseEvent:
    """The player used a consumable."""
    player: "Player"


@dataclass
class CastEvent:
    """The player cast an ability aimed at (x, y).

    A hook sets *cancelled* when there was nothing to cast at, so the ability
    keeps its cooldown.
    """
    player: "Player"
    x: float
    y: float
    enemies: List["Enemy"] = field(default_factory=list)
    cancelled: bool = False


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
    on_cast: Optional[Hook] = None
    on_swing: Optional[Hook] = None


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
    _chain(event.player, event.enemy, event.enemies, int(params.get("chains", 1)),
           params["radius"], event.damage * params["damage_pct"])


def _targets(enemies: Iterable["Enemy"]) -> List["Enemy"]:
    """Enemies an effect may hit."""
    return [e for e in enemies if e.alive and not e.untargetable and not e.ally]


def _chain(player: "Player", source: "Enemy", enemies: Iterable["Enemy"], chains: int,
           radius: float, damage: float) -> None:
    """Jump from *source* to the nearest unhit enemy within *radius*, *chains* times."""
    hit = {id(source)}
    for _ in range(chains):
        candidates = [
            e for e in _targets(enemies)
            if id(e) not in hit and math.hypot(e.x - source.x, e.y - source.y) < radius
        ]
        if not candidates:
            break
        target = min(candidates, key=lambda e: math.hypot(e.x - source.x, e.y - source.y))
        target.take_damage(damage)
        player.emit(Beam(source.x, source.y, target.x, target.y))
        hit.add(id(target))
        source = target


def _crit(event: HitEvent, params: Dict[str, Any]) -> None:
    """Chance for a hit to deal ``mult`` times damage (marks ``event.crit``)."""
    if random.random() < params["chance"]:
        event.damage *= params["mult"]
        event.crit = True


def _heal_on_kill(event: KillEvent, params: Dict[str, Any]) -> None:
    """Heal a fraction (``pct``) of max HP per kill."""
    event.player.heal(event.player.max_health * params["pct"])


def _cleave(event: HitEvent, params: Dict[str, Any]) -> None:
    """Splash ``pct`` of the hit's damage to other enemies within ``radius`` of the target."""
    target = event.enemy
    for e in _targets(event.enemies):
        if e is not target and math.hypot(e.x - target.x, e.y - target.y) < params["radius"]:
            e.take_damage(event.damage * params["pct"])


def _knockback(event: HitEvent, params: Dict[str, Any]) -> None:
    """Push the hit enemy ``distance`` px away from the player (bosses don't budge)."""
    enemy, p = event.enemy, event.player
    if enemy.template.boss:
        return
    d = math.hypot(enemy.x - p.x, enemy.y - p.y) or 1.0
    enemy.x += (enemy.x - p.x) / d * params["distance"]
    enemy.y += (enemy.y - p.y) / d * params["distance"]


def _whirlwind(event: SwingEvent, params: Dict[str, Any]) -> None:
    """Every ``every``-th swing becomes a full circle."""
    state = event.player.effect_state.setdefault(id(params), {"swings": 0})
    state["swings"] += 1
    if state["swings"] >= params["every"]:
        state["swings"] = 0
        event.arc = 360.0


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


# --- Ability casts (on_cast) ------------------------------------------------
# Damage is a multiple of sword damage (``damage_mult``).  Ability damage does
# not fire on_hit effects; those stay sword-only.


def _aim_angle(event: CastEvent) -> float:
    p = event.player
    return math.atan2(event.y - p.y, event.x - p.x)


def _dash(event: CastEvent, params: Dict[str, Any]) -> None:
    """Dash toward the cursor, invulnerable; from ``trail`` > 0 leave burning ground.

    Params: ``distance``, ``duration``, ``trail``, ``trail_dps_pct``.
    """
    p = event.player
    angle = _aim_angle(event)
    if params.get("trail", 0) > 0:
        step = 45.0
        for i in range(int(params["distance"] / step) + 1):
            d = i * step
            p.emit(GroundPatch(
                p.x + math.cos(angle) * d, p.y + math.sin(angle) * d, 38,
                p.attack_damage * params["trail_dps_pct"], 2.0, (255, 120, 30),
                hurts_player=False, hurts_enemies=True,
            ))
    p.dash(angle, params["distance"], params["duration"])


def _fireball(event: CastEvent, params: Dict[str, Any]) -> None:
    """Throw ``count`` fireballs (spread) that explode and burn.

    Params: ``count``, ``damage_mult``, ``radius``, ``burn_pct`` (of the hit's
    damage per second, for 3s), ``speed``.
    """
    p = event.player
    angle = _aim_angle(event)
    count = int(params["count"])
    damage = p.attack_damage * params["damage_mult"]
    for i in range(count):
        offset = (i - (count - 1) / 2) * 0.22
        p.emit(Projectile(
            p.x, p.y, angle + offset, params["speed"], damage, hostile=False,
            color=(255, 130, 40), radius=12,
            status=("burn", 3.0, damage * params["burn_pct"]),
            explosion=(params["radius"], damage),
        ))


def _nova(event: CastEvent, params: Dict[str, Any]) -> None:
    """Blast around the player that damages and applies a status.

    Params: ``radius``, ``damage_mult``, ``status``, ``status_duration``,
    ``color`` (RGB list).
    """
    p = event.player
    p.emit(Explosion(
        p.x, p.y, params["radius"], p.attack_damage * params["damage_mult"],
        color=tuple(params["color"]), hurts_player=False,
        status=(params["status"], params["status_duration"], 0.0),
    ))


def _chain_cast(event: CastEvent, params: Dict[str, Any]) -> None:
    """Strike the enemy nearest the cursor, then chain to nearby enemies.

    Params: ``range`` (max distance from the player), ``damage_mult``,
    ``chains``, ``radius`` (jump distance).
    """
    p = event.player
    in_range = [e for e in _targets(event.enemies)
                if math.hypot(e.x - p.x, e.y - p.y) < params["range"]]
    if not in_range:
        event.cancelled = True
        return
    target = min(in_range, key=lambda e: math.hypot(e.x - event.x, e.y - event.y))
    damage = p.attack_damage * params["damage_mult"]
    target.take_damage(damage)
    p.emit(Beam(p.x, p.y, target.x, target.y))
    _chain(p, target, event.enemies, int(params["chains"]), params["radius"], damage)


def _summon_allies(event: CastEvent, params: Dict[str, Any]) -> None:
    """Summon ``count`` allies of enemy type ``template`` for ``lifetime`` seconds."""
    p = event.player
    difficulty = difficulty_at(p.x, p.y)
    count = int(params["count"])
    for i in range(count):
        a = 2 * math.pi * i / count
        ally = Enemy(params["template"], p.x + math.cos(a) * 60, p.y + math.sin(a) * 60,
                     difficulty)
        ally.make_ally(params["lifetime"])
        p.emit(ally)


def _thunderstrike(event: CastEvent, params: Dict[str, Any]) -> None:
    """Lightning strikes ``count`` random enemies within ``range`` of the player.

    Params: ``count``, ``range``, ``damage_mult``, ``stun``.
    """
    p = event.player
    in_range = [e for e in _targets(event.enemies)
                if math.hypot(e.x - p.x, e.y - p.y) < params["range"]]
    if not in_range:
        event.cancelled = True
        return
    damage = p.attack_damage * params["damage_mult"]
    for target in random.sample(in_range, min(int(params["count"]), len(in_range))):
        p.emit(Beam(target.x, target.y + 420, target.x, target.y, (255, 240, 130)))
        p.emit(Explosion(target.x, target.y, 45, damage, color=(255, 240, 130),
                         hurts_player=False, status=("stun", params["stun"], 0.0)))


def _war_cry(event: CastEvent, params: Dict[str, Any]) -> None:
    """Buff the player and make nearby enemies vulnerable.

    Params: ``buff``, ``duration``, ``radius``, ``vulnerable`` (extra damage
    taken), ``vulnerable_duration``.
    """
    p = event.player
    p.add_buff(params["buff"], params["duration"])
    for e in _targets(event.enemies):
        if math.hypot(e.x - p.x, e.y - p.y) < params["radius"]:
            e.apply_status("vulnerable", params["vulnerable_duration"], params["vulnerable"])
    p.emit(Explosion(p.x, p.y, params["radius"], 0, color=(255, 90, 60),
                     hurts_player=False, hurts_enemies=False))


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
    "crit": EffectDef("Critical Strike", before_hit=_crit),
    "heal_on_kill": EffectDef("Second Wind", on_kill=_heal_on_kill),
    "cleave": EffectDef("Cleave", on_hit=_cleave),
    "knockback": EffectDef("Knockback", on_hit=_knockback),
    "whirlwind": EffectDef("Whirlwind", on_swing=_whirlwind),
    # Consumable effects (fire on use)
    "buff": EffectDef("Buff", on_use=_buff),
    "heal": EffectDef("Heal", on_use=_heal_pct),
    "bomb": EffectDef("Bomb", on_use=_bomb),
    # Ability casts (fire on cast, see abilities.py)
    "dash": EffectDef("Dash", on_cast=_dash),
    "fireball": EffectDef("Fireball", on_cast=_fireball),
    "nova": EffectDef("Nova", on_cast=_nova),
    "chain_cast": EffectDef("Chain Lightning", on_cast=_chain_cast),
    "summon_allies": EffectDef("Summon", on_cast=_summon_allies),
    "thunderstrike": EffectDef("Thunderstrike", on_cast=_thunderstrike),
    "war_cry": EffectDef("War Cry", on_cast=_war_cry),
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
