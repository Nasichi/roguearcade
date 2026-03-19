"""Player entity."""

from __future__ import annotations

import math
from typing import Optional, List

import os

import arcade

from roguearcade.constants import (
    EQUIPMENT_SLOTS,
    PLAYER_COLOR,
    PLAYER_MAX_HEALTH,
    PLAYER_RADIUS,
    PLAYER_SPEED,
    SLOT_ARMOR,
    SLOT_BELT,
    SLOT_CLOAK,
    SLOT_FEET,
    SLOT_HELMET,
    SLOT_LEGS,
    SLOT_NECKLACE,
    SLOT_RING,
    SLOT_SHOULDERPADS,
    SLOT_SWORD,
    SPRITE_DIR,
)
from roguearcade.items import Equipment, Item, SwordUpgrades
from roguearcade.combat import SwordAttack


# Item texture cache for equipment overlay
_equip_texture_cache: dict = {}


def _get_equip_texture(slot: str) -> Optional[arcade.Texture]:
    """Load item sprite for a slot (cached)."""
    if slot not in _equip_texture_cache:
        path = os.path.join(SPRITE_DIR, f"item_{slot}.png")
        if os.path.exists(path):
            _equip_texture_cache[slot] = arcade.load_texture(path)
        else:
            _equip_texture_cache[slot] = None
    return _equip_texture_cache[slot]


# Position offsets for equipment slots relative to player center (x_off, y_off, size)
_EQUIP_OFFSETS = {
    SLOT_HELMET: (0, 20, 28),
    SLOT_ARMOR: (0, 0, 32),
    SLOT_SHOULDERPADS: (0, 10, 28),
    SLOT_CLOAK: (0, -4, 28),
    SLOT_BELT: (0, -10, 20),
    SLOT_LEGS: (0, -20, 24),
    SLOT_FEET: (0, -30, 20),
    SLOT_RING: (16, -6, 16),
    SLOT_NECKLACE: (0, 12, 16),
}


class Player:
    """The player character."""

    def __init__(self, equipment: Equipment, sword_upgrades: SwordUpgrades) -> None:
        # Position (world coords, start at origin)
        self.x: float = 0.0
        self.y: float = 0.0
        self.radius: float = PLAYER_RADIUS

        # Equipment (shared reference — sword persists across runs)
        self.equipment: Equipment = equipment
        self.sword_upgrades: SwordUpgrades = sword_upgrades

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

        # Speed multiplier (e.g., reduced by hazards)
        self.speed_multiplier: float = 1.0

        # Sprite
        self.texture: arcade.Texture | None = None
        path = os.path.join(SPRITE_DIR, "player.png")
        if os.path.exists(path):
            self.texture = arcade.load_texture(path)

    # ------------------------------------------------------------------
    # Derived stats
    # ------------------------------------------------------------------

    @property
    def max_health(self) -> float:
        return self.base_max_health + self.equipment.total_stat("max_health")

    @property
    def speed(self) -> float:
        base = self.base_speed + self.equipment.total_stat("speed")
        base += self.equipment.total_speed_bonus()
        base *= self.equipment.curse_speed_mult()
        return base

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

        su = self.sword_upgrades
        angle = math.atan2(target_y - self.y, target_x - self.x)
        damage = su.stat_value("damage") + self.equipment.total_damage_bonus()
        # Fire enchantment bonus
        fire_pct = self.equipment.total_fire_bonus_pct()
        if fire_pct > 0:
            damage *= 1.0 + fire_pct
        self.attack = SwordAttack(
            cx=self.x,
            cy=self.y,
            angle=angle,
            damage=damage,
            reach=su.stat_value("range"),
            arc_degrees=su.stat_value("arc"),
        )

    def take_damage(self, raw_damage: float) -> float:
        """Apply damage reduced by armor, modified by curse penalties. Returns actual damage taken."""
        if self.invincible_timer > 0:
            return 0
        reduced = max(1, raw_damage - self.armor)
        reduced *= self.equipment.curse_damage_taken_mult()
        self.health -= reduced
        self.invincible_timer = self.invincible_duration
        return reduced

    def take_hazard_damage(self, raw_damage: float) -> float:
        """Apply environmental hazard damage (ignores invincibility frames, reduced by armor)."""
        reduced = max(1, raw_damage - self.armor * 0.5)
        self.health -= reduced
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
        self.x += dx * self.speed * self.speed_multiplier * dt
        self.y += dy * self.speed * self.speed_multiplier * dt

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
        is_flash = self.invincible_timer > 0 and int(self.invincible_timer * 10) % 2 == 0

        if self.texture is not None:
            size = self.radius * 2.5
            if is_flash:
                # Draw white flash by drawing a white circle behind
                arcade.draw_circle_filled(self.x, self.y, self.radius, (255, 255, 255, 120))
            arcade.draw_texture_rect(
                self.texture, arcade.XYWH(self.x, self.y, size, size)
            )
        else:
            color = (255, 255, 255) if is_flash else PLAYER_COLOR
            arcade.draw_circle_filled(self.x, self.y, self.radius, color)

        # Draw equipped items on player model
        self._draw_equipment()

        # Sword swing
        if self.attack is not None:
            self.attack.draw()

    def _draw_equipment(self) -> None:
        """Draw equipped item sprites overlaid on the player."""
        for slot, offsets in _EQUIP_OFFSETS.items():
            item = self.equipment.get(slot)
            if item is None:
                continue
            x_off, y_off, sz = offsets
            tex = _get_equip_texture(slot)
            if tex is not None:
                # Draw with rarity-tinted glow behind
                rcolor = item.rarity_color
                arcade.draw_circle_filled(
                    self.x + x_off, self.y + y_off, sz * 0.4,
                    (*rcolor, 60)
                )
                arcade.draw_texture_rect(
                    tex, arcade.XYWH(self.x + x_off, self.y + y_off, sz, sz)
                )

    def draw_health_bar(self) -> None:
        """Draw health bar above player."""
        bar_w = 80
        bar_h = 8
        bx = self.x - bar_w / 2
        by = self.y + self.radius + 8
        # Background
        arcade.draw_lrbt_rectangle_filled(bx, bx + bar_w, by, by + bar_h, (60, 60, 60))
        # Fill
        ratio = max(0, self.health / self.max_health)
        arcade.draw_lrbt_rectangle_filled(
            bx, bx + bar_w * ratio, by, by + bar_h, (220, 40, 40)
        )
