"""Area effects: explosions, eruptions, lingering ground patches and short visual beams.

Enemies emit these from ``Enemy.update`` and player effects emit them through
``Player.emit``; ``GameView`` applies their damage and draws them.  The
``hurts_player`` / ``hurts_enemies`` flags decide who takes the damage.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Tuple

import arcade


@dataclass
class TrailDef:
    """Makes an enemy leave damaging ground patches behind it."""
    interval: float  # seconds between patches
    radius: float
    dps_pct: float  # damage per second as a fraction of the enemy's damage
    lifetime: float
    color: Tuple[int, int, int]


class Explosion:
    """One-shot area damage.  Damage is applied once by GameView when added."""

    DURATION = 0.35  # seconds the visual lasts

    def __init__(
        self, x: float, y: float, radius: float, damage: float,
        color: Tuple[int, int, int] = (255, 150, 50),
        hurts_player: bool = True, hurts_enemies: bool = True,
        status: Optional[Tuple[str, float, float]] = None,
    ) -> None:
        self.x = x
        self.y = y
        self.radius = radius
        self.damage = damage
        self.color = color
        # (status id, duration, potency) applied to every enemy it hits
        self.status = status
        self.hurts_player = hurts_player
        self.hurts_enemies = hurts_enemies
        self.elapsed = 0.0

    @property
    def alive(self) -> bool:
        return self.elapsed < self.DURATION

    def covers(self, x: float, y: float, radius: float = 0.0) -> bool:
        return math.hypot(x - self.x, y - self.y) < self.radius + radius

    def update(self, dt: float) -> None:
        self.elapsed += dt

    def draw(self) -> None:
        t = min(1.0, self.elapsed / self.DURATION)
        r = self.radius * (0.5 + 0.5 * t)
        alpha = int(180 * (1 - t))
        arcade.draw_circle_filled(self.x, self.y, r, (*self.color, alpha))
        arcade.draw_circle_outline(self.x, self.y, r, (255, 240, 200, alpha), 3)


class GroundPatch:
    """A lingering area that damages whoever stands in it."""

    def __init__(
        self, x: float, y: float, radius: float, dps: float, lifetime: float,
        color: Tuple[int, int, int],
        hurts_player: bool = True, hurts_enemies: bool = False,
    ) -> None:
        self.hurts_player = hurts_player
        self.hurts_enemies = hurts_enemies
        self.x = x
        self.y = y
        self.radius = radius
        self.dps = dps
        self.lifetime = lifetime
        self.remaining = lifetime
        self.color = color

    @property
    def alive(self) -> bool:
        return self.remaining > 0

    def covers(self, x: float, y: float, radius: float = 0.0) -> bool:
        return math.hypot(x - self.x, y - self.y) < self.radius + radius

    def update(self, dt: float) -> None:
        self.remaining -= dt

    def draw(self) -> None:
        # Fade out over the last half second
        fade = min(1.0, self.remaining / 0.5)
        arcade.draw_circle_filled(self.x, self.y, self.radius, (*self.color, int(110 * fade)))
        arcade.draw_circle_filled(self.x, self.y, self.radius * 0.55, (255, 200, 80, int(90 * fade)))


class Beam:
    """A short-lived line between two points (e.g. a chain spark)."""

    DURATION = 0.18

    def __init__(
        self, x1: float, y1: float, x2: float, y2: float,
        color: Tuple[int, int, int] = (170, 220, 255),
    ) -> None:
        self.x1, self.y1, self.x2, self.y2 = x1, y1, x2, y2
        self.color = color
        self.elapsed = 0.0

    @property
    def alive(self) -> bool:
        return self.elapsed < self.DURATION

    def update(self, dt: float) -> None:
        self.elapsed += dt

    def draw(self) -> None:
        alpha = int(255 * (1 - self.elapsed / self.DURATION))
        arcade.draw_line(self.x1, self.y1, self.x2, self.y2, (*self.color, alpha), 3)
        arcade.draw_line(self.x1, self.y1, self.x2, self.y2, (255, 255, 255, alpha), 1)


class Eruption:
    """A telegraphed blast: a warning circle for ``delay`` seconds, then an Explosion.

    GameView updates it and adds the explosion (hurting the player and
    enemies) once ``explosion()`` returns one.
    """

    def __init__(self, x: float, y: float, radius: float, damage: float,
                 delay: float = 1.2, color: Tuple[int, int, int] = (190, 60, 255)) -> None:
        self.x = x
        self.y = y
        self.radius = radius
        self.damage = damage
        self.delay = delay
        self.color = color
        self.elapsed = 0.0
        self.alive = True

    def update(self, dt: float) -> None:
        self.elapsed += dt

    def explosion(self) -> Optional[Explosion]:
        """The blast, once the delay is over (the eruption is then spent)."""
        if not self.alive or self.elapsed < self.delay:
            return None
        self.alive = False
        return Explosion(self.x, self.y, self.radius, self.damage, color=self.color)

    def draw(self) -> None:
        t = min(1.0, self.elapsed / self.delay)
        arcade.draw_circle_filled(self.x, self.y, self.radius, (*self.color, int(30 + 60 * t)))
        arcade.draw_circle_outline(self.x, self.y, self.radius, (*self.color, 220), 2)
        arcade.draw_circle_filled(self.x, self.y, self.radius * t, (*self.color, 70))
