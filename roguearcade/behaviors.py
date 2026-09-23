"""Enemy movement / attack behaviors.

Each enemy template names a behavior.  A behavior's ``update`` is called every
frame as ``update(enemy, dt, dx, dy, dist)`` where ``(dx, dy)`` points from the
enemy to the player.  Behaviors act through ``enemy.move``, ``enemy.try_shoot``
and ``enemy.explode`` so statuses (slow, freeze, stun) apply automatically.
Per-enemy state lives in ``enemy.ai_state``; tuning comes from the template's
``behavior_params``.

Add new behaviors by writing an update function and registering it in
``BEHAVIORS``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Dict

if TYPE_CHECKING:
    from roguearcade.enemies import Enemy


BehaviorFn = Callable[["Enemy", float, float, float, float], None]


@dataclass
class BehaviorDef:
    update: BehaviorFn
    melee: bool = True  # can hit the player on contact


def _chase(enemy: "Enemy", dt: float, dx: float, dy: float, dist: float) -> None:
    """Walk straight toward the player."""
    if dist > enemy.attack_range:
        enemy.move(dx, dy, dt)


def _kite(enemy: "Enemy", dt: float, dx: float, dy: float, dist: float) -> None:
    """Approach to shooting range, back off when too close, shoot."""
    if dist >= enemy.shoot_range:
        enemy.move(dx, dy, dt)
        return
    if dist < enemy.shoot_range * 0.5:
        enemy.move(-dx, -dy, dt)
    enemy.try_shoot(math.atan2(dy, dx))


def _flee(enemy: "Enemy", dt: float, dx: float, dy: float, dist: float) -> None:
    """Run away from the player."""
    enemy.move(-dx, -dy, dt)


def _charge(enemy: "Enemy", dt: float, dx: float, dy: float, dist: float) -> None:
    """Approach, stop and telegraph, then dash in a straight line.

    Params: ``trigger_range`` (300), ``windup`` (0.6 s), ``dash_time`` (0.5 s),
    ``dash_speed_mult`` (3.5), ``recover`` (0.8 s).
    """
    p = enemy.behavior_params
    st = enemy.ai_state
    phase = st.get("phase", "approach")
    st["timer"] = st.get("timer", 0.0) - dt
    enemy.telegraphing = phase == "windup"

    if phase == "approach":
        if dist < p.get("trigger_range", 300) and not enemy.immobilized:
            st.update(phase="windup", timer=p.get("windup", 0.6))
        else:
            enemy.move(dx, dy, dt)
    elif phase == "windup":
        if st["timer"] <= 0:
            st.update(phase="dash", timer=p.get("dash_time", 0.5), dir=(dx, dy))
    elif phase == "dash":
        ddx, ddy = st["dir"]
        enemy.move(ddx, ddy, dt, speed_mult=p.get("dash_speed_mult", 3.5))
        if st["timer"] <= 0:
            st.update(phase="recover", timer=p.get("recover", 0.8))
    elif phase == "recover":
        if st["timer"] <= 0:
            st["phase"] = "approach"


def _orbit(enemy: "Enemy", dt: float, dx: float, dy: float, dist: float) -> None:
    """Circle the player at a fixed radius and shoot.

    Params: ``orbit_radius`` (250), ``direction`` (1 = counter-clockwise, -1 = clockwise).
    """
    radius = enemy.behavior_params.get("orbit_radius", 250)
    direction = enemy.behavior_params.get("direction", 1)
    if dist == 0:
        return
    # Tangent to the circle, plus a radial correction toward the desired radius
    tx, ty = -dy / dist * direction, dx / dist * direction
    radial = max(-1.0, min(1.0, (dist - radius) / radius))
    enemy.move(tx + dx / dist * radial, ty + dy / dist * radial, dt)
    enemy.try_shoot(math.atan2(dy, dx))


def _bomber(enemy: "Enemy", dt: float, dx: float, dy: float, dist: float) -> None:
    """Rush the player, light a fuse when close, then explode.

    The fuse pauses while the enemy is disarmed (stunned / frozen).
    Params: ``fuse_range`` (90), ``fuse_time`` (1.0 s), ``fuse_speed_mult`` (0.3),
    ``radius`` (110), ``damage_mult`` (2.0, times the enemy's damage).
    """
    p = enemy.behavior_params
    st = enemy.ai_state
    if st.get("phase") == "fuse":
        enemy.telegraphing = True
        if not enemy.disarmed:
            st["timer"] -= dt
        enemy.move(dx, dy, dt, speed_mult=p.get("fuse_speed_mult", 0.3))
        if st["timer"] <= 0:
            enemy.explode(p.get("radius", 110), enemy.damage * p.get("damage_mult", 2.0))
    elif dist < p.get("fuse_range", 90) and not enemy.disarmed:
        st.update(phase="fuse", timer=p.get("fuse_time", 1.0))
    else:
        enemy.move(dx, dy, dt)


def _phase(enemy: "Enemy", dt: float, dx: float, dy: float, dist: float) -> None:
    """Chase the player, periodically fading out (untargetable and faster).

    Params: ``visible_time`` (2.5 s), ``faded_time`` (1.5 s), ``faded_speed_mult`` (1.6).
    """
    p = enemy.behavior_params
    st = enemy.ai_state
    st["phase_timer"] = st.get("phase_timer", p.get("visible_time", 2.5)) - dt
    if st["phase_timer"] <= 0:
        enemy.untargetable = not enemy.untargetable
        st["phase_timer"] = (p.get("faded_time", 1.5) if enemy.untargetable
                             else p.get("visible_time", 2.5))
    if dist > enemy.attack_range:
        mult = p.get("faded_speed_mult", 1.6) if enemy.untargetable else 1.0
        enemy.move(dx, dy, dt, speed_mult=mult)


# Add new behaviors here to extend the system
BEHAVIORS: Dict[str, BehaviorDef] = {
    "chase": BehaviorDef(_chase),
    "kite": BehaviorDef(_kite, melee=False),
    "flee": BehaviorDef(_flee, melee=False),
    "charge": BehaviorDef(_charge),
    "orbit": BehaviorDef(_orbit, melee=False),
    "bomber": BehaviorDef(_bomber, melee=False),
    "phase": BehaviorDef(_phase),
}
