"""Enemy system.

Enemies are data-driven via :class:`EnemyTemplate`.  New enemy types can be
added to ``ENEMY_TEMPLATES``.  Difficulty scaling is applied at spawn time
based on distance from world origin.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import arcade

from roguearcade.constants import (
    SPRITE_DIR,
    DIFFICULTY_DMG_SCALE,
    DIFFICULTY_HP_SCALE,
    DIFFICULTY_SCALE_DISTANCE,
    DIFFICULTY_XP_SCALE,
    ENEMY_DESPAWN_DISTANCE,
    ENEMY_SPAWN_RADIUS_MAX,
    ENEMY_SPAWN_RADIUS_MIN,
    ITEM_DROP_CHANCE,
    MAX_ENEMIES,
)


# ---------------------------------------------------------------------------
# Enemy template registry
# ---------------------------------------------------------------------------


@dataclass
class EnemyTemplate:
    name: str
    color: Tuple[int, int, int]
    sprite_name: str = ""
    radius: float = 14
    base_health: float = 30
    base_damage: float = 8
    speed: float = 120
    base_xp: int = 10
    attack_range: float = 30  # how close before melee hit
    attack_cooldown: float = 1.0
    # For ranged enemies
    is_ranged: bool = False
    projectile_speed: float = 250
    shoot_range: float = 300
    # For fleeing enemies (treasure goblin)
    flees: bool = False


ENEMY_TEMPLATES: Dict[str, EnemyTemplate] = {
    "slime": EnemyTemplate(
        name="Slime",
        color=(80, 200, 80),
        sprite_name="slime",
        radius=24,
        base_health=25,
        base_damage=6,
        speed=90,
        base_xp=8,
    ),
    "skeleton": EnemyTemplate(
        name="Skeleton",
        color=(200, 200, 190),
        sprite_name="skeleton",
        radius=28,
        base_health=40,
        base_damage=10,
        speed=110,
        base_xp=14,
    ),
    "bat": EnemyTemplate(
        name="Bat",
        color=(160, 80, 180),
        sprite_name="bat",
        radius=20,
        base_health=15,
        base_damage=5,
        speed=180,
        base_xp=6,
    ),
    "archer": EnemyTemplate(
        name="Skeleton Archer",
        color=(200, 160, 140),
        sprite_name="archer",
        radius=26,
        base_health=30,
        base_damage=8,
        speed=80,
        base_xp=16,
        is_ranged=True,
        projectile_speed=280,
        shoot_range=350,
        attack_cooldown=1.8,
    ),
    "treasure_goblin": EnemyTemplate(
        name="Treasure Goblin",
        color=(255, 215, 0),
        sprite_name="",
        radius=22,
        base_health=60,
        base_damage=0,
        speed=240,
        base_xp=50,
        flees=True,
    ),
}


# ---------------------------------------------------------------------------
# Projectile
# ---------------------------------------------------------------------------


class Projectile:
    def __init__(
        self, x: float, y: float, angle: float, speed: float, damage: float
    ) -> None:
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.damage = damage
        self.radius = 10
        self.alive = True
        self.lifetime = 3.0  # seconds

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.alive = False

    def draw(self) -> None:
        arcade.draw_circle_filled(self.x, self.y, self.radius, (255, 100, 50))


# ---------------------------------------------------------------------------
# Enemy instance
# ---------------------------------------------------------------------------


_texture_cache: Dict[str, arcade.Texture] = {}


def _get_texture(sprite_name: str) -> Optional[arcade.Texture]:
    if not sprite_name:
        return None
    if sprite_name not in _texture_cache:
        import os

        path = os.path.join(SPRITE_DIR, f"{sprite_name}.png")
        if os.path.exists(path):
            _texture_cache[sprite_name] = arcade.load_texture(path)
        else:
            _texture_cache[sprite_name] = None
    return _texture_cache[sprite_name]


class Enemy:
    def __init__(
        self, template_id: str, x: float, y: float, difficulty: float = 1.0
    ) -> None:
        self.template_id = template_id
        tmpl = ENEMY_TEMPLATES[template_id]

        self.x = x
        self.y = y
        self.radius = tmpl.radius
        self.speed = tmpl.speed
        self.color = tmpl.color
        self.name = tmpl.name
        self.texture = _get_texture(tmpl.sprite_name)
        self.is_ranged = tmpl.is_ranged
        self.projectile_speed = tmpl.projectile_speed
        self.shoot_range = tmpl.shoot_range

        # Scale stats with difficulty
        self.max_health = tmpl.base_health * (DIFFICULTY_HP_SCALE**difficulty)
        self.health = self.max_health
        self.damage = tmpl.base_damage * (DIFFICULTY_DMG_SCALE**difficulty)
        self.xp_reward = int(tmpl.base_xp * (DIFFICULTY_XP_SCALE**difficulty))
        self.attack_range = tmpl.attack_range
        self.attack_cooldown = tmpl.attack_cooldown
        self.attack_timer: float = 0.0

        self.alive = True
        self.is_den_spawn: bool = False  # set True for monster den wave enemies
        self.flees: bool = tmpl.flees
        self.lifetime: Optional[float] = None  # optional despawn timer
        self.is_portal_spawn: bool = False  # set True for portal wave enemies

    def update(
        self, dt: float, player_x: float, player_y: float
    ) -> Optional[Projectile]:
        """Move toward or attack the player. Returns a Projectile if ranged attack fires."""
        # Lifetime check
        if self.lifetime is not None:
            self.lifetime -= dt
            if self.lifetime <= 0:
                self.alive = False
                return None

        dx = player_x - self.x
        dy = player_y - self.y
        dist = math.hypot(dx, dy)

        self.attack_timer -= dt
        projectile = None

        if self.flees:
            # Flee behavior: run away from player
            if dist > 0:
                self.x -= (dx / dist) * self.speed * dt
                self.y -= (dy / dist) * self.speed * dt
        elif self.is_ranged and dist < self.shoot_range:
            # Stay at range, shoot
            if dist < self.shoot_range * 0.5:
                # Too close — back away
                if dist > 0:
                    self.x -= (dx / dist) * self.speed * dt
                    self.y -= (dy / dist) * self.speed * dt
            if self.attack_timer <= 0:
                angle = math.atan2(dy, dx)
                projectile = Projectile(
                    self.x, self.y, angle, self.projectile_speed, self.damage
                )
                self.attack_timer = self.attack_cooldown
        else:
            # Melee: walk toward player
            if dist > self.attack_range and dist > 0:
                self.x += (dx / dist) * self.speed * dt
                self.y += (dy / dist) * self.speed * dt

        return projectile

    def can_melee(self, player_x: float, player_y: float, player_radius: float) -> bool:
        if self.is_ranged:
            return False
        dist = math.hypot(player_x - self.x, player_y - self.y)
        if dist < self.attack_range + player_radius and self.attack_timer <= 0:
            self.attack_timer = self.attack_cooldown
            return True
        return False

    def take_damage(self, amount: float) -> None:
        self.health -= amount
        if self.health <= 0:
            self.alive = False

    def draw(self) -> None:
        if self.texture is not None:
            size = self.radius * 2.5
            arcade.draw_texture_rect(
                self.texture, arcade.XYWH(self.x, self.y, size, size)
            )
        else:
            arcade.draw_circle_filled(self.x, self.y, self.radius, self.color)
        # Health bar
        bar_w = self.radius * 2.5
        bar_h = 6
        bx = self.x - bar_w / 2
        by = self.y + self.radius + 6
        arcade.draw_lrbt_rectangle_filled(bx, bx + bar_w, by, by + bar_h, (60, 60, 60))
        ratio = max(0, self.health / self.max_health)
        arcade.draw_lrbt_rectangle_filled(
            bx, bx + bar_w * ratio, by, by + bar_h, (220, 40, 40)
        )


# ---------------------------------------------------------------------------
# Spawner
# ---------------------------------------------------------------------------


def difficulty_at(x: float, y: float) -> float:
    """Return a difficulty multiplier based on distance from world origin."""
    dist = math.hypot(x, y)
    return dist / DIFFICULTY_SCALE_DISTANCE


def choose_template(difficulty: float, biome_weights: Dict[str, float] | None = None) -> str:
    """Choose an enemy template weighted by difficulty and biome.

    *biome_weights* is an optional dict mapping template id to a multiplier
    that comes from the current biome definition.
    """
    # At low difficulty, mostly slimes & bats; archers & skeletons appear later
    weights: Dict[str, float] = {
        "slime": max(0, 10 - difficulty),
        "bat": max(0, 8 - difficulty * 0.3),
        "skeleton": max(0, difficulty * 2 - 1),
        "archer": max(0, difficulty * 1.5 - 2),
    }
    # Apply biome multipliers
    if biome_weights:
        for tid, mult in biome_weights.items():
            if tid in weights:
                weights[tid] *= mult
    total = sum(weights.values())
    if total == 0:
        return "skeleton"
    r = random.random() * total
    cumulative = 0.0
    for tid, w in weights.items():
        cumulative += w
        if r <= cumulative:
            return tid
    return "skeleton"


def spawn_enemies(
    enemies: List[Enemy],
    player_x: float,
    player_y: float,
    biome_weights: Dict[str, float] | None = None,
) -> None:
    """Maintain the enemy population around the player."""
    if len(enemies) >= MAX_ENEMIES:
        return

    to_spawn = MAX_ENEMIES - len(enemies)
    for _ in range(min(to_spawn, 3)):  # spawn a few per frame at most
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(ENEMY_SPAWN_RADIUS_MIN, ENEMY_SPAWN_RADIUS_MAX)
        ex = player_x + math.cos(angle) * dist
        ey = player_y + math.sin(angle) * dist

        diff = difficulty_at(ex, ey)
        tid = choose_template(diff, biome_weights)
        enemies.append(Enemy(tid, ex, ey, diff))


def despawn_far_enemies(enemies: List[Enemy], player_x: float, player_y: float) -> None:
    """Remove enemies too far from the player."""
    enemies[:] = [
        e
        for e in enemies
        if math.hypot(e.x - player_x, e.y - player_y) < ENEMY_DESPAWN_DISTANCE
    ]
