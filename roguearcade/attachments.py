"""Attachments: persistent objects that follow the player for continuous passives.

A passive ability with an ``attachment`` (see ``abilities.py``) owns one of
these while the player has it; ``Player.learn_ability`` rebuilds it from the
ability's params on every level.  ``GameView`` updates attachments each frame
with the hostile enemies and draws them under the player.

Damage is a multiple of the player's current sword damage, so attachments
grow with the sword.  Attachment damage does not fire on_hit effects.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Dict, List

import arcade

if TYPE_CHECKING:
    from roguearcade.enemies import Enemy
    from roguearcade.player import Player


def _hostile(enemies: List["Enemy"]) -> List["Enemy"]:
    return [e for e in enemies if e.alive and not e.untargetable and not e.ally]


class Orbiter:
    """Blades circling the player; each hits an enemy at most once per interval.

    Params: ``count``, ``orbit_radius``, ``damage_mult``, ``hit_interval``,
    ``spin`` (radians per second).
    """

    BLADE_RADIUS = 14

    def __init__(self, params: Dict[str, Any]) -> None:
        self.count = int(params["count"])
        self.orbit_radius = params["orbit_radius"]
        self.damage_mult = params["damage_mult"]
        self.hit_interval = params["hit_interval"]
        self.spin = params["spin"]
        self.angle = 0.0
        self._cooldowns: Dict[int, float] = {}  # id(enemy) -> seconds until it can be hit again

    def _blade_positions(self, x: float, y: float) -> List[tuple]:
        return [
            (x + math.cos(a) * self.orbit_radius, y + math.sin(a) * self.orbit_radius, a)
            for a in (self.angle + 2 * math.pi * i / self.count for i in range(self.count))
        ]

    def update(self, dt: float, player: "Player", enemies: List["Enemy"]) -> None:
        self.angle = (self.angle + self.spin * dt) % (2 * math.pi)
        self._cooldowns = {k: t - dt for k, t in self._cooldowns.items() if t - dt > 0}
        damage = player.attack_damage * self.damage_mult
        blades = self._blade_positions(player.x, player.y)
        for enemy in _hostile(enemies):
            if id(enemy) in self._cooldowns:
                continue
            reach = self.BLADE_RADIUS + enemy.radius
            if any(math.hypot(enemy.x - bx, enemy.y - by) < reach for bx, by, _ in blades):
                enemy.take_damage(damage)
                self._cooldowns[id(enemy)] = self.hit_interval

    def draw(self, player: "Player") -> None:
        for bx, by, a in self._blade_positions(player.x, player.y):
            # A small blade pointing along the direction of travel
            t = a + math.pi / 2
            fx, fy = math.cos(t), math.sin(t)  # forward
            sx, sy = -fy, fx  # side
            tip = (bx + fx * 16, by + fy * 16)
            back = (bx - fx * 10, by - fy * 10)
            left = (bx + sx * 6, by + sy * 6)
            right = (bx - sx * 6, by - sy * 6)
            arcade.draw_circle_filled(bx, by, 15, (170, 200, 255, 45))
            arcade.draw_polygon_filled([tip, left, back, right], (214, 224, 240))
            arcade.draw_polygon_outline([tip, left, back, right], (40, 36, 60), 2)


class Aura:
    """Damages every enemy within *radius* of the player each second.

    Params: ``radius``, ``dps_mult`` (sword damage per second), ``color``.
    """

    def __init__(self, params: Dict[str, Any]) -> None:
        self.radius = params["radius"]
        self.dps_mult = params["dps_mult"]
        self.color = tuple(params["color"])
        self.time = 0.0

    def update(self, dt: float, player: "Player", enemies: List["Enemy"]) -> None:
        self.time += dt
        damage = player.attack_damage * self.dps_mult * dt
        for enemy in _hostile(enemies):
            if math.hypot(enemy.x - player.x, enemy.y - player.y) < self.radius + enemy.radius:
                enemy.take_damage(damage)

    def draw(self, player: "Player") -> None:
        pulse = 0.5 + 0.5 * math.sin(self.time * 4)
        arcade.draw_circle_filled(player.x, player.y, self.radius, (*self.color, 28))
        arcade.draw_circle_outline(player.x, player.y, self.radius - 2,
                                   (*self.color, int(90 + 80 * pulse)), 3)
