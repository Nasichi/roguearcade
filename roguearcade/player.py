"""Player entity."""

from __future__ import annotations

import math
from typing import Optional, List

import arcade

from roguearcade.constants import (
    PLAYER_COLOR,
    PLAYER_MAX_HEALTH,
    PLAYER_RADIUS,
    PLAYER_SPEED,
    SLOT_SWORD,
)
from roguearcade.items import Equipment, Item
from roguearcade.combat import SwordAttack


class Player:
    """The player character."""

    def __init__(self, equipment: Equipment) -> None:
        # Position (world coords, start at origin)
        self.x: float = 0.0
        self.y: float = 0.0
        self.radius: float = PLAYER_RADIUS

        # Equipment (shared reference — sword persists across runs)
        self.equipment: Equipment = equipment

        # Stats
        self.base_max_health: float = PLAYER_MAX_HEALTH
        self.health: float = self.max_health
        self.base_speed: float = PLAYER_SPEED

        # XP
        self.xp: int = 0

        # Movement input state
        self.move_up = False
        self.move_down = False
        self.move_left = False
        self.move_right = False

        # Current sword swing (None when not attacking)
        self.attack: Optional[SwordAttack] = None

        # Invincibility timer after being hit (seconds)
        self.invincible_timer: float = 0.0
        self.invincible_duration: float = 0.5

    # ------------------------------------------------------------------
    # Derived stats
    # ------------------------------------------------------------------

    @property
    def max_health(self) -> float:
        return self.base_max_health + self.equipment.total_stat("max_health")

    @property
    def speed(self) -> float:
        return self.base_speed + self.equipment.total_stat("speed")

    @property
    def armor(self) -> float:
        return self.equipment.total_stat("armor")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def start_attack(self, target_x: float, target_y: float) -> None:
        """Begin a sword swing aimed at (target_x, target_y) in world coords."""
        if self.attack is not None and self.attack.alive:
            return  # already swinging

        sword = self.equipment.get(SLOT_SWORD)
        if sword is None:
            return

        angle = math.atan2(target_y - self.y, target_x - self.x)
        self.attack = SwordAttack(
            cx=self.x,
            cy=self.y,
            angle=angle,
            damage=sword.stat("damage"),
            reach=sword.stat("range"),
            arc_degrees=sword.stat("arc"),
        )

    def take_damage(self, raw_damage: float) -> float:
        """Apply damage reduced by armor. Returns actual damage taken."""
        if self.invincible_timer > 0:
            return 0
        reduced = max(1, raw_damage - self.armor)
        self.health -= reduced
        self.invincible_timer = self.invincible_duration
        return reduced

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def update(self, dt: float) -> None:
        # Movement
        dx = int(self.move_right) - int(self.move_left)
        dy = int(self.move_up) - int(self.move_down)
        length = math.hypot(dx, dy)
        if length > 0:
            dx /= length
            dy /= length
        self.x += dx * self.speed * dt
        self.y += dy * self.speed * dt

        # Attack
        if self.attack is not None:
            self.attack.update(dt, self.x, self.y)
            if not self.attack.alive:
                self.attack = None

        # Invincibility cooldown
        if self.invincible_timer > 0:
            self.invincible_timer -= dt

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw(self) -> None:
        # Flash when invincible
        if self.invincible_timer > 0 and int(self.invincible_timer * 10) % 2 == 0:
            color = (255, 255, 255)
        else:
            color = PLAYER_COLOR

        arcade.draw_circle_filled(self.x, self.y, self.radius, color)

        # Direction indicator (small dot toward mouse — set externally)
        # Drawn by the game view since it needs camera info

        # Sword swing
        if self.attack is not None:
            self.attack.draw()

    def draw_health_bar(self) -> None:
        """Draw health bar above player."""
        bar_w = 40
        bar_h = 5
        bx = self.x - bar_w / 2
        by = self.y + self.radius + 8
        # Background
        arcade.draw_lrbt_rectangle_filled(bx, bx + bar_w, by, by + bar_h, (60, 60, 60))
        # Fill
        ratio = max(0, self.health / self.max_health)
        arcade.draw_lrbt_rectangle_filled(
            bx, bx + bar_w * ratio, by, by + bar_h, (220, 40, 40)
        )
