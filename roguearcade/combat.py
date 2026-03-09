"""Combat system – sword swinging arc attack.

The :class:`SwordAttack` handles the visual arc and hit-detection for a melee
swing.  It is intentionally separated from the player so that different attack
styles can be swapped in later.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, TYPE_CHECKING

import arcade

from roguearcade.constants import SWORD_SWING_DURATION

if TYPE_CHECKING:
    from roguearcade.enemies import Enemy


@dataclass
class SwordAttack:
    """An active sword swing."""

    # Origin (updated each frame to follow the player)
    cx: float = 0
    cy: float = 0

    # Direction the swing is aimed at (radians, toward mouse)
    angle: float = 0

    # Stats (copied from equipment at the moment of attack)
    damage: float = 10
    reach: float = 50
    arc_degrees: float = 90

    # Timing
    duration: float = SWORD_SWING_DURATION
    elapsed: float = 0

    # Track which enemies were already hit so we don't double-hit
    _hit_ids: set = field(default_factory=set)

    @property
    def alive(self) -> bool:
        return self.elapsed < self.duration

    @property
    def progress(self) -> float:
        """0 → 1 over the swing lifetime."""
        return min(self.elapsed / self.duration, 1.0)

    def update(self, dt: float, cx: float, cy: float) -> None:
        self.elapsed += dt
        self.cx = cx
        self.cy = cy

    # ------------------------------------------------------------------
    # Hit detection
    # ------------------------------------------------------------------

    def hits_enemy(self, enemy: "Enemy") -> bool:
        """Return True (once) if *enemy* is inside the current arc."""
        if id(enemy) in self._hit_ids:
            return False

        dx = enemy.x - self.cx
        dy = enemy.y - self.cy
        dist = math.hypot(dx, dy)
        if dist > self.reach + enemy.radius:
            return False

        # Check angle
        enemy_angle = math.atan2(dy, dx)
        half_arc = math.radians(self.arc_degrees) / 2

        # Current sweep position: swing from -half_arc to +half_arc
        sweep_start = self.angle - half_arc
        sweep_end = self.angle - half_arc + 2 * half_arc * self.progress

        if _angle_between(enemy_angle, sweep_start, sweep_end):
            self._hit_ids.add(id(enemy))
            return True
        return False

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw(self) -> None:
        if not self.alive:
            return

        half_arc = math.radians(self.arc_degrees) / 2
        start_angle = self.angle - half_arc
        sweep_end = start_angle + 2 * half_arc * self.progress

        # Draw filled arc segments
        num_segments = max(int(self.arc_degrees * self.progress / 5), 3)
        points = [(self.cx, self.cy)]
        for i in range(num_segments + 1):
            t = i / num_segments
            a = start_angle + (sweep_end - start_angle) * t
            px = self.cx + self.reach * math.cos(a)
            py = self.cy + self.reach * math.sin(a)
            points.append((px, py))

        if len(points) >= 3:
            # Fade out as the swing progresses
            alpha = int(180 * (1 - self.progress))
            color = (255, 255, 255, alpha)
            for i in range(1, len(points) - 1):
                arcade.draw_triangle_filled(
                    points[0][0],
                    points[0][1],
                    points[i][0],
                    points[i][1],
                    points[i + 1][0],
                    points[i + 1][1],
                    color,
                )

        # Leading edge line
        edge_angle = sweep_end
        ex = self.cx + self.reach * math.cos(edge_angle)
        ey = self.cy + self.reach * math.sin(edge_angle)
        arcade.draw_line(self.cx, self.cy, ex, ey, arcade.color.WHITE, 2)


def _angle_between(angle: float, start: float, end: float) -> bool:
    """Check if *angle* is between *start* and *end* (handling wrapping)."""

    # Normalise everything into [-pi, pi)
    def norm(a):
        return math.atan2(math.sin(a), math.cos(a))

    angle = norm(angle)
    start = norm(start)
    end = norm(end)

    if start <= end:
        return start <= angle <= end
    else:
        # Wraps around ±pi
        return angle >= start or angle <= end
