"""Enemy system.

Enemies are data-driven via :class:`EnemyTemplate`.  New enemy types can be
added to ``ENEMY_TEMPLATES``.  Movement comes from a behavior in
``behaviors.BEHAVIORS``; statuses (burn, slow …) from ``status.STATUS_DEFS``;
elite affixes from ``affixes.AFFIX_DEFS``.  Difficulty scaling is applied at
spawn time based on distance from world origin.

``Enemy.update`` returns the objects the enemy produced this frame
(projectiles, explosions, ground patches); ``GameView`` adds them to the world.

An enemy can also be turned into a temporary **ally** (``make_ally``): it
always chases, targets hostile enemies instead of the player, and expires
after its lifetime.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

import arcade

from roguearcade.affixes import AFFIX_DEFS, AffixDef, roll_affixes
from roguearcade.areas import Explosion, GroundPatch, TrailDef
from roguearcade.behaviors import BEHAVIORS
from roguearcade.sprites import get_sprite
from roguearcade.status import ActiveStatus
from roguearcade.constants import (
    DIFFICULTY_DMG_SCALE,
    DIFFICULTY_HP_SCALE,
    DIFFICULTY_SCALE_DISTANCE,
    DIFFICULTY_SOFTEN_FACTOR,
    DIFFICULTY_SOFTEN_START,
    DIFFICULTY_XP_SCALE,
    ELITE_DAMAGE_MULT,
    ELITE_HEALTH_MULT,
    ELITE_SIZE_MULT,
    ELITE_SPLIT_SCALE,
    ELITE_XP_MULT,
    ENEMY_DESPAWN_DISTANCE,
    ENEMY_SPAWN_RADIUS_MAX,
    ENEMY_SPAWN_RADIUS_MIN,
    MAX_ENEMIES,
)

if TYPE_CHECKING:
    from roguearcade.biomes import BiomeDef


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
    # Key into behaviors.BEHAVIORS, plus optional tuning for that behavior
    behavior: str = "chase"
    behavior_params: Dict[str, float] = field(default_factory=dict)
    # For shooting behaviors (kite, orbit)
    projectile_speed: float = 250
    shoot_range: float = 300
    # Natural spawn weight = max(0, base + per_difficulty * difficulty); (0, 0) = never
    spawn_weight: Tuple[float, float] = (0.0, 0.0)
    # Biome-exclusive enemies only spawn in biomes that list them in enemy_weights
    biome_exclusive: bool = False
    # Split into other enemies on death: template id and (min, max) count
    splits_into: Optional[str] = None
    split_count: Tuple[int, int] = (2, 3)
    # Frontal shield: blocks sword hits within this arc (degrees, 0 = none)
    shield_arc: float = 0.0
    turn_rate: float = 0.0  # degrees/sec the enemy can turn (0 = instant)
    # Leaves damaging ground patches while moving
    trail: Optional[TrailDef] = None
    # Biome boss: never spawns naturally, never despawns, immune to knockback
    boss: bool = False
    # Unique item a boss drops (see items.ItemTemplate.boss_only)
    boss_unique: Optional[str] = None
    # Player debuff (buff id, seconds) applied when this enemy or its shot hits
    on_hit_buff: Optional[Tuple[str, float]] = None
    # Natural spawns come in packs of this many (min, max)
    pack_size: Tuple[int, int] = (1, 1)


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
        spawn_weight=(10, -1),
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
        spawn_weight=(-1, 2),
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
        spawn_weight=(8, -0.3),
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
        behavior="kite",
        projectile_speed=280,
        shoot_range=350,
        attack_cooldown=1.8,
        spawn_weight=(-2, 1.5),
    ),
    "treasure_goblin": EnemyTemplate(
        name="Treasure Goblin",
        color=(255, 215, 0),
        sprite_name="treasure_goblin",
        radius=22,
        base_health=60,
        base_damage=0,
        speed=240,
        base_xp=50,
        behavior="flee",
    ),
    # --- Biome signature enemies ---
    "big_slime": EnemyTemplate(
        name="Big Slime",
        color=(60, 170, 60),
        sprite_name="big_slime",
        radius=36,
        base_health=60,
        base_damage=9,
        speed=70,
        base_xp=20,
        spawn_weight=(3, -0.3),
        biome_exclusive=True,
        splits_into="slime",
        split_count=(2, 3),
    ),
    "boar": EnemyTemplate(
        name="Boar",
        color=(140, 90, 60),
        sprite_name="boar",
        radius=26,
        base_health=45,
        base_damage=12,
        speed=110,
        base_xp=18,
        behavior="charge",
        behavior_params={"trigger_range": 280, "windup": 0.6, "dash_time": 0.55,
                         "dash_speed_mult": 3.5, "recover": 0.9},
        spawn_weight=(2, 1),
        biome_exclusive=True,
    ),
    "bomb_beetle": EnemyTemplate(
        name="Bomb Beetle",
        color=(220, 90, 40),
        sprite_name="bomb_beetle",
        radius=20,
        base_health=20,
        base_damage=15,
        speed=150,
        base_xp=15,
        behavior="bomber",
        behavior_params={"fuse_range": 90, "fuse_time": 1.0, "radius": 110,
                         "damage_mult": 2.0},
        spawn_weight=(2, 0.5),
        biome_exclusive=True,
    ),
    "skeleton_guard": EnemyTemplate(
        name="Skeleton Guard",
        color=(170, 170, 190),
        sprite_name="skeleton_guard",
        radius=30,
        base_health=70,
        base_damage=14,
        speed=75,
        base_xp=24,
        spawn_weight=(1, 1),
        biome_exclusive=True,
        shield_arc=120,
        turn_rate=110,
    ),
    "wraith": EnemyTemplate(
        name="Wraith",
        color=(150, 170, 220),
        sprite_name="wraith",
        radius=24,
        base_health=35,
        base_damage=12,
        speed=120,
        base_xp=22,
        behavior="phase",
        behavior_params={"visible_time": 2.5, "faded_time": 1.5, "faded_speed_mult": 1.6},
        spawn_weight=(2, 1),
        biome_exclusive=True,
    ),
    "magma_elemental": EnemyTemplate(
        name="Magma Elemental",
        color=(230, 90, 30),
        sprite_name="magma_elemental",
        radius=30,
        base_health=80,
        base_damage=16,
        speed=85,
        base_xp=30,
        spawn_weight=(4, 1),
        biome_exclusive=True,
        trail=TrailDef(interval=0.35, radius=34, dps_pct=0.6, lifetime=3.0,
                       color=(255, 90, 20)),
    ),
    # --- Past the lava: signature enemies of the outer areas ---
    "frost_wolf": EnemyTemplate(
        name="Frost Wolf", color=(180, 210, 240), sprite_name="frost_wolf",
        radius=22, base_health=45, base_damage=14, speed=210, base_xp=22,
        spawn_weight=(2, 1), biome_exclusive=True, pack_size=(2, 4),
        on_hit_buff=("chilled", 2.0),
    ),
    "ice_golem": EnemyTemplate(
        name="Ice Golem", color=(150, 200, 240), sprite_name="ice_golem",
        radius=30, base_health=110, base_damage=18, speed=70, base_xp=35,
        behavior="kite", projectile_speed=300, shoot_range=380, attack_cooldown=2.0,
        spawn_weight=(2, 1), biome_exclusive=True, on_hit_buff=("chilled", 2.5),
    ),
    "shade": EnemyTemplate(
        name="Shade", color=(90, 70, 130), sprite_name="shade",
        radius=22, base_health=50, base_damage=20, speed=170, base_xp=30,
        behavior="phase",
        behavior_params={"visible_time": 1.8, "faded_time": 1.2, "faded_speed_mult": 2.0},
        spawn_weight=(2, 1), biome_exclusive=True,
    ),
    "void_caster": EnemyTemplate(
        name="Void Caster", color=(170, 90, 230), sprite_name="void_caster",
        radius=24, base_health=60, base_damage=16, speed=110, base_xp=34,
        behavior="orbit", behavior_params={"orbit_radius": 280},
        projectile_speed=380, attack_cooldown=1.0,
        spawn_weight=(2, 1), biome_exclusive=True,
    ),
    "abyssal_horror": EnemyTemplate(
        name="Abyssal Horror", color=(140, 30, 70), sprite_name="abyssal_horror",
        radius=34, attack_range=42, base_health=180, base_damage=26, speed=95, base_xp=60,
        behavior="boss",
        behavior_params={"interval": 3.2, "attacks": [
            {"type": "slam", "radius": 130, "damage_mult": 1.3, "windup": 0.8},
            {"type": "charge", "windup": 0.6, "dash_time": 0.5, "dash_speed_mult": 3.5},
        ]},
        spawn_weight=(1.5, 1), biome_exclusive=True,
    ),
    "soul_reaper": EnemyTemplate(
        name="Soul Reaper", color=(80, 220, 180), sprite_name="soul_reaper",
        radius=26, base_health=90, base_damage=22, speed=90, base_xp=45,
        behavior="kite", projectile_speed=420, shoot_range=420, attack_cooldown=1.6,
        spawn_weight=(2, 1), biome_exclusive=True,
    ),
    # --- Biome bosses (spawned by GameView at BiomeDef.boss_distance) ---
    "slime_king": EnemyTemplate(
        name="Slime King",
        color=(90, 210, 90),
        sprite_name="slime_king",
        radius=62, attack_range=70,
        base_health=400, base_damage=12, speed=70, base_xp=150,
        behavior="boss",
        behavior_params={"interval": 3.0, "attacks": [
            {"type": "slam", "radius": 170, "damage_mult": 1.5, "windup": 0.9},
            {"type": "summon", "template": "slime", "count": 3, "windup": 0.5},
        ]},
        splits_into="big_slime", split_count=(3, 3),
        boss=True,
    ),
    "alpha_boar": EnemyTemplate(
        name="Alpha Boar",
        color=(160, 100, 60),
        sprite_name="alpha_boar",
        radius=56, attack_range=64,
        base_health=600, base_damage=16, speed=120, base_xp=250,
        behavior="boss",
        behavior_params={"interval": 2.5, "attacks": [
            {"type": "charge", "windup": 0.7, "dash_time": 0.7, "dash_speed_mult": 4.0},
            {"type": "slam", "radius": 150, "damage_mult": 1.2, "windup": 0.6},
            {"type": "summon", "template": "boar", "count": 2, "windup": 0.5},
        ]},
        boss=True,
    ),
    "brood_mother": EnemyTemplate(
        name="Brood Mother",
        color=(200, 70, 40),
        sprite_name="brood_mother",
        radius=62, attack_range=70,
        base_health=900, base_damage=18, speed=80, base_xp=400,
        behavior="boss",
        behavior_params={"interval": 3.0, "attacks": [
            {"type": "summon", "template": "bomb_beetle", "count": 4, "windup": 0.6},
            {"type": "radial", "count": 12, "speed": 260, "windup": 0.6},
            {"type": "slam", "radius": 160, "damage_mult": 1.3, "windup": 0.8},
        ]},
        boss=True,
    ),
    "bone_lord": EnemyTemplate(
        name="Bone Lord",
        color=(200, 190, 230),
        sprite_name="bone_lord",
        radius=56, attack_range=64,
        base_health=1300, base_damage=20, speed=85, base_xp=600,
        behavior="boss",
        behavior_params={"interval": 2.6, "attacks": [
            {"type": "volley", "count": 5, "spread": 0.6, "speed": 320, "windup": 0.5},
            {"type": "summon", "template": "skeleton", "count": 3, "windup": 0.6},
            {"type": "radial", "count": 16, "speed": 280, "windup": 0.7},
        ]},
        boss=True,
    ),
    "magma_titan": EnemyTemplate(
        name="Magma Titan",
        color=(240, 100, 30),
        sprite_name="magma_titan",
        radius=70, attack_range=78,
        base_health=2000, base_damage=24, speed=70, base_xp=900,
        behavior="boss",
        behavior_params={"interval": 2.8, "attacks": [
            {"type": "slam", "radius": 220, "damage_mult": 1.6, "windup": 1.0},
            {"type": "radial", "count": 20, "speed": 260, "windup": 0.8},
            {"type": "volley", "count": 5, "spread": 0.5, "speed": 340, "windup": 0.5},
        ]},
        trail=TrailDef(interval=0.3, radius=50, dps_pct=0.5, lifetime=3.5,
                       color=(255, 90, 20)),
        boss=True,
    ),
    "frost_wyrm": EnemyTemplate(
        name="Frost Wyrm",
        color=(150, 210, 255),
        sprite_name="frost_wyrm",
        radius=64, attack_range=72,
        base_health=2800, base_damage=26, speed=90, base_xp=1200,
        behavior="boss",
        behavior_params={"interval": 2.6, "attacks": [
            {"type": "volley", "count": 7, "spread": 0.7, "speed": 360, "windup": 0.5},
            {"type": "radial", "count": 18, "speed": 280, "windup": 0.7},
            {"type": "slam", "radius": 200, "damage_mult": 1.5, "windup": 0.9},
            {"type": "summon", "template": "frost_wolf", "count": 3, "windup": 0.5},
        ]},
        on_hit_buff=("chilled", 2.5), boss_unique="unique_frostbrand",
        boss=True,
    ),
    "umbral_king": EnemyTemplate(
        name="Umbral King",
        color=(130, 80, 200),
        sprite_name="umbral_king",
        radius=60, attack_range=68,
        base_health=3600, base_damage=30, speed=100, base_xp=1600,
        behavior="boss",
        behavior_params={"interval": 2.4, "attacks": [
            {"type": "radial", "count": 22, "speed": 300, "windup": 0.7},
            {"type": "summon", "template": "shade", "count": 3, "windup": 0.5},
            {"type": "charge", "windup": 0.6, "dash_time": 0.6, "dash_speed_mult": 4.2},
            {"type": "volley", "count": 5, "spread": 0.5, "speed": 380, "windup": 0.5},
        ]},
        boss_unique="unique_umbral_band",
        boss=True,
    ),
    "the_devourer": EnemyTemplate(
        name="The Devourer",
        color=(200, 40, 90),
        sprite_name="the_devourer",
        radius=74, attack_range=82,
        base_health=5000, base_damage=34, speed=80, base_xp=2200,
        behavior="boss",
        behavior_params={"interval": 2.4, "attacks": [
            {"type": "slam", "radius": 240, "damage_mult": 1.7, "windup": 1.0},
            {"type": "radial", "count": 24, "speed": 280, "windup": 0.7},
            {"type": "volley", "count": 7, "spread": 0.8, "speed": 360, "windup": 0.5},
            {"type": "summon", "template": "abyssal_horror", "count": 2, "windup": 0.6},
        ]},
        boss_unique="unique_abyssal_heart",
        boss=True,
    ),
}


# ---------------------------------------------------------------------------
# Projectile
# ---------------------------------------------------------------------------


class Projectile:
    """A shot.  Hostile shots hit the player; the player's own shots hit enemies.

    Player shots can pierce, apply a status and explode on impact.
    """

    def __init__(
        self, x: float, y: float, angle: float, speed: float, damage: float,
        owner: Optional["Enemy"] = None, hostile: bool = True,
        color: Tuple[int, int, int] = (255, 80, 135), radius: float = 10,
        pierce: int = 0, status: Optional[Tuple[str, float, float]] = None,
        explosion: Optional[Tuple[float, float]] = None,
    ) -> None:
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.damage = damage
        self.owner = owner  # enemy that fired it (for lifesteal affixes)
        self.hostile = hostile
        self.color = color
        self.radius = radius
        self.pierce = pierce  # extra enemies a player shot passes through
        self.status = status  # (status id, duration, potency) on hit
        self.explosion = explosion  # (radius, damage) on hit
        self.hit_ids: set = set()  # enemies a piercing shot already hit
        self.alive = True
        self.lifetime = 3.0  # seconds

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.alive = False

    def draw(self) -> None:
        if not self.hostile:
            self._draw_player_shot()
            return
        # Hot pink so shots stand out from fire/lava/poison effects and every biome
        speed = math.hypot(self.vx, self.vy) or 1.0
        dx, dy = self.vx / speed, self.vy / speed
        # Trail behind the shot (shows its direction)
        for i in range(1, 6):
            back = i * 11
            arcade.draw_circle_filled(
                self.x - dx * back, self.y - dy * back, self.radius * (1.05 - i * 0.14),
                (255, 90, 150, 200 - i * 32),
            )
        pulse = math.sin(self.lifetime * 20) * 3
        arcade.draw_circle_filled(self.x, self.y, self.radius * 2 + pulse, (255, 60, 120, 70))
        arcade.draw_circle_filled(self.x, self.y, self.radius + 2, (45, 0, 20))
        arcade.draw_circle_filled(self.x, self.y, self.radius, (255, 80, 135))
        arcade.draw_circle_filled(self.x, self.y, self.radius * 0.5, (255, 235, 245))

    def _draw_player_shot(self) -> None:
        speed = math.hypot(self.vx, self.vy) or 1.0
        dx, dy = self.vx / speed, self.vy / speed
        for i in range(1, 5):
            back = i * self.radius * 0.8
            arcade.draw_circle_filled(
                self.x - dx * back, self.y - dy * back, self.radius * (1 - i * 0.18),
                (*self.color, 170 - i * 35),
            )
        arcade.draw_circle_filled(self.x, self.y, self.radius, self.color)
        arcade.draw_circle_filled(self.x, self.y, self.radius * 0.5, (255, 245, 210))


# ---------------------------------------------------------------------------
# Enemy instance
# ---------------------------------------------------------------------------


_ALLY_TINT = arcade.types.Color(150, 255, 180)


def _angle_diff(a: float, b: float) -> float:
    """Signed smallest difference a - b in radians, in [-pi, pi]."""
    return (a - b + math.pi) % (2 * math.pi) - math.pi


class Enemy:
    def __init__(
        self, template_id: str, x: float, y: float, difficulty: float = 1.0
    ) -> None:
        self.template_id = template_id
        tmpl = ENEMY_TEMPLATES[template_id]
        self.template = tmpl
        self.difficulty = difficulty

        self.x = x
        self.y = y
        self.radius = tmpl.radius
        self.speed = tmpl.speed
        self.color = tmpl.color
        self.name = tmpl.name
        self.texture = get_sprite(tmpl.sprite_name) if tmpl.sprite_name else None
        self.behavior = BEHAVIORS[tmpl.behavior]
        self.behavior_params = tmpl.behavior_params
        self.ai_state: Dict[str, Any] = {}  # per-enemy scratch state for the behavior
        self.telegraphing: bool = False  # set by behaviors before a big attack
        self.untargetable: bool = False  # set by behaviors (e.g. faded wraith)
        self.projectile_speed = tmpl.projectile_speed
        self.shoot_range = tmpl.shoot_range
        self.facing: float = 0.0  # radians
        self.block_flash: float = 0.0
        self.trail_timer: float = 0.0

        # Scale stats with difficulty
        self.max_health = tmpl.base_health * (DIFFICULTY_HP_SCALE**difficulty)
        self.health = self.max_health
        self.damage = tmpl.base_damage * (DIFFICULTY_DMG_SCALE**difficulty)
        self.xp_reward = int(tmpl.base_xp * (DIFFICULTY_XP_SCALE**difficulty))
        self.attack_range = tmpl.attack_range
        self.attack_cooldown = tmpl.attack_cooldown
        self.attack_timer: float = 0.0

        # Active statuses by status id
        self.statuses: Dict[str, ActiveStatus] = {}
        # Elite affixes (empty = normal enemy)
        self.affixes: List[AffixDef] = []
        self._label: Optional[arcade.Text] = None
        # Objects produced this frame (projectiles, explosions, patches)
        self._outbox: List[Any] = []

        self.alive = True
        self.ally: bool = False  # fights for the player (see make_ally)
        self.ally_lifetime: float = 0.0
        self.is_wave_spawn: bool = False  # set True for landmark wave enemies (dens, cursed chests)
        self.lifetime: Optional[float] = None  # optional despawn timer
        self.is_portal_spawn: bool = False  # set True for portal wave enemies

    @property
    def killed(self) -> bool:
        """True if the enemy died from damage (not escaped / self-destructed)."""
        return not self.alive and self.health <= 0

    # ------------------------------------------------------------------
    # Elites
    # ------------------------------------------------------------------

    @property
    def is_elite(self) -> bool:
        return bool(self.affixes)

    def make_elite(self, affix_ids: List[str]) -> None:
        """Turn this enemy into an elite with the given affixes."""
        if not affix_ids:
            return
        self.affixes = [AFFIX_DEFS[a] for a in affix_ids]
        health_mult = ELITE_HEALTH_MULT * math.prod(a.health_mult for a in self.affixes)
        self.max_health *= health_mult
        self.health = self.max_health
        self.damage *= ELITE_DAMAGE_MULT * math.prod(a.damage_mult for a in self.affixes)
        self.speed *= math.prod(a.speed_mult for a in self.affixes)
        self.attack_cooldown *= math.prod(a.cooldown_mult for a in self.affixes)
        self.xp_reward *= ELITE_XP_MULT
        self.radius *= ELITE_SIZE_MULT

    def on_damaged_player(self, damage: float) -> None:
        """Called after this enemy (or its projectile) hurt the player."""
        heal = damage * sum(a.lifesteal_pct for a in self.affixes)
        if heal > 0 and self.alive:
            self.health = min(self.max_health, self.health + heal)

    def player_speed_mult_at(self, px: float, py: float) -> float:
        """Slow applied to a player at (px, py) by this enemy's auras."""
        mult = 1.0
        for a in self.affixes:
            if a.aura_radius > 0 and math.hypot(px - self.x, py - self.y) < a.aura_radius:
                mult = min(mult, a.aura_player_speed_mult)
        return mult

    def split_children(self) -> List["Enemy"]:
        """Enemies spawned when this one is killed."""
        children: List[Enemy] = []

        def near() -> Tuple[float, float]:
            a = random.uniform(0, 2 * math.pi)
            d = self.radius * 0.8
            return self.x + math.cos(a) * d, self.y + math.sin(a) * d

        tmpl = self.template
        if tmpl.splits_into:
            for _ in range(random.randint(*tmpl.split_count)):
                children.append(Enemy(tmpl.splits_into, *near(), self.difficulty))
        for _ in range(sum(a.split_count for a in self.affixes)):
            copy = Enemy(self.template_id, *near(), self.difficulty)
            copy.max_health *= ELITE_SPLIT_SCALE
            copy.health = copy.max_health
            copy.xp_reward = int(copy.xp_reward * ELITE_SPLIT_SCALE)
            copy.radius *= 0.75
            children.append(copy)
        return children

    # ------------------------------------------------------------------
    # Allies
    # ------------------------------------------------------------------

    def make_ally(self, lifetime: float) -> None:
        """Turn this enemy into a temporary melee ally of the player."""
        self.ally = True
        self.behavior = BEHAVIORS["chase"]
        self.affixes = []
        self.statuses = {}
        self.untargetable = False
        self.lifetime = lifetime
        self.ally_lifetime = lifetime

    def clone_as_ally(self, lifetime: float) -> "Enemy":
        """A fresh copy of this enemy (same type and difficulty) as an ally."""
        ally = Enemy(self.template_id, self.x, self.y, self.difficulty)
        ally.make_ally(lifetime)
        return ally

    # ------------------------------------------------------------------
    # Shield
    # ------------------------------------------------------------------

    def blocks_attack_from(self, x: float, y: float) -> bool:
        """True if a hit coming from (x, y) lands on this enemy's shield."""
        arc = self.template.shield_arc
        if arc <= 0 or self.disarmed:
            return False
        attack_angle = math.atan2(y - self.y, x - self.x)
        return abs(_angle_diff(attack_angle, self.facing)) <= math.radians(arc) / 2

    def _turn_toward(self, target: float, dt: float) -> None:
        rate = self.template.turn_rate
        if rate <= 0:
            self.facing = target
            return
        step = math.radians(rate) * dt
        self.facing += max(-step, min(step, _angle_diff(target, self.facing)))

    # ------------------------------------------------------------------
    # Status effects
    # ------------------------------------------------------------------

    def apply_status(self, status_id: str, duration: float, potency: float = 0.0) -> None:
        active = self.statuses.get(status_id)
        if active is None:
            self.statuses[status_id] = ActiveStatus(status_id, duration, potency)
        else:
            active.reapply(duration, potency)

    def _update_statuses(self, dt: float) -> None:
        for sid, active in list(self.statuses.items()):
            if active.defn.deals_damage:
                self.take_damage(active.potency * dt)
            active.remaining -= dt
            if active.remaining <= 0:
                del self.statuses[sid]

    @property
    def immobilized(self) -> bool:
        return any(a.defn.immobilize for a in self.statuses.values())

    @property
    def disarmed(self) -> bool:
        return any(a.defn.disarm for a in self.statuses.values())

    @property
    def speed_factor(self) -> float:
        """Speed multiplier from slowing statuses (0 when immobilized)."""
        if self.immobilized:
            return 0.0
        factor = 1.0
        for a in self.statuses.values():
            if a.defn.slow:
                factor *= max(0.0, 1.0 - a.potency)
        return factor

    @property
    def damage_taken_mult(self) -> float:
        vulnerable = 1.0 + sum(
            a.potency for a in self.statuses.values() if a.defn.vulnerability
        )
        return vulnerable * math.prod(a.damage_taken_mult for a in self.affixes)

    # ------------------------------------------------------------------
    # Actions used by behaviors
    # ------------------------------------------------------------------

    def move(self, dx: float, dy: float, dt: float, speed_mult: float = 1.0) -> None:
        """Move along direction (dx, dy) (normalised here), respecting statuses."""
        length = math.hypot(dx, dy)
        if length == 0:
            return
        step = self.speed * self.speed_factor * speed_mult * dt
        self.x += dx / length * step
        self.y += dy / length * step

    def try_shoot(self, angle: float) -> None:
        """Fire a projectile at *angle* if the attack is off cooldown."""
        if self.attack_timer > 0 or self.disarmed:
            return
        self._outbox.append(Projectile(
            self.x, self.y, angle, self.projectile_speed, self.damage, owner=self
        ))
        self.attack_timer = self.attack_cooldown

    def explode(self, radius: float, damage: float) -> None:
        """Self-destruct in an explosion (removed without counting as a kill)."""
        self._outbox.append(Explosion(self.x, self.y, radius, damage))
        self.alive = False

    # Boss attacks (see behaviors._boss)

    def slam(self, radius: float, damage: float) -> None:
        """Blast around the enemy that hurts only the player."""
        self._outbox.append(Explosion(self.x, self.y, radius, damage, color=self.color,
                                      hurts_enemies=False))

    def fire(self, angle: float, speed: float) -> None:
        """Fire a projectile at *angle*, ignoring the attack cooldown."""
        self._outbox.append(Projectile(self.x, self.y, angle, speed, self.damage, owner=self))

    def summon(self, template_id: str, count: int) -> None:
        """Spawn *count* hostile enemies of *template_id* around this one."""
        for i in range(count):
            a = 2 * math.pi * i / count + random.uniform(-0.3, 0.3)
            d = self.radius + 40
            self._outbox.append(Enemy(template_id, self.x + math.cos(a) * d,
                                      self.y + math.sin(a) * d, self.difficulty))

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def update(self, dt: float, player_x: float, player_y: float) -> List[Any]:
        """Run statuses, facing, behavior and trail.

        Returns the objects produced this frame (projectiles, explosions,
        ground patches).
        """
        self._outbox = []
        if not self.alive:
            return self._outbox

        # Lifetime check
        if self.lifetime is not None:
            self.lifetime -= dt
            if self.lifetime <= 0:
                self.alive = False
                return self._outbox

        self._update_statuses(dt)
        if not self.alive:
            return self._outbox

        self.attack_timer -= dt
        self.block_flash = max(0.0, self.block_flash - dt)
        dx = player_x - self.x
        dy = player_y - self.y
        if not self.immobilized:
            self._turn_toward(math.atan2(dy, dx), dt)
        self.behavior.update(self, dt, dx, dy, math.hypot(dx, dy))

        trail = self.template.trail
        if trail is not None and self.alive and not self.ally:
            self.trail_timer -= dt
            if self.trail_timer <= 0:
                self.trail_timer = trail.interval
                self._outbox.append(GroundPatch(
                    self.x, self.y, trail.radius, self.damage * trail.dps_pct,
                    trail.lifetime, trail.color,
                ))
        return self._outbox

    def can_melee(self, player_x: float, player_y: float, player_radius: float) -> bool:
        if (not self.alive or not self.behavior.melee or self.disarmed
                or self.untargetable):
            return False
        dist = math.hypot(player_x - self.x, player_y - self.y)
        if dist < self.attack_range + player_radius and self.attack_timer <= 0:
            self.attack_timer = self.attack_cooldown
            return True
        return False

    def take_damage(self, amount: float) -> None:
        self.health -= amount * self.damage_taken_mult
        if self.health <= 0:
            self.alive = False

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    @property
    def visual_radius(self) -> float:
        """How far from its center the enemy draws anything (bars, labels, auras)."""
        return max([self.radius * 2] + [a.aura_radius for a in self.affixes])

    def _sprite_rect(self) -> arcade.Rect:
        size = self.radius * 2.5
        return arcade.XYWH(self.x, self.y, size, size)

    def _facing_texture(self) -> Optional[arcade.Texture]:
        """Sprites are drawn facing right; mirror them while facing left."""
        if math.cos(self.facing) < 0:
            return get_sprite(self.template.sprite_name, flipped=True)
        return self.texture

    def draw(self) -> None:
        alpha = 70 if self.untargetable else 255
        if self.ally:
            self._draw_ally()
            return
        # Elite glow and auras (behind the body)
        for a in self.affixes:
            if a.aura_radius > 0:
                arcade.draw_circle_filled(self.x, self.y, a.aura_radius, (*a.color, 25))
        if self.is_elite:
            arcade.draw_circle_filled(
                self.x, self.y, self.radius + 10, (*self.affixes[0].color, 70)
            )

        if self.texture is not None:
            arcade.draw_texture_rect(
                self._facing_texture(), self._sprite_rect(), alpha=alpha, pixelated=True
            )
        else:
            arcade.draw_circle_filled(self.x, self.y, self.radius, (*self.color, alpha))
        # Status tint (first active status)
        if self.statuses:
            first = next(iter(self.statuses.values()))
            arcade.draw_circle_filled(self.x, self.y, self.radius, (*first.defn.color, 70))
        # Telegraph ring before a big attack; slams also show their blast area
        if self.telegraphing:
            if int(self.ai_state.get("timer", 0) * 12) % 2 == 0:
                arcade.draw_circle_outline(self.x, self.y, self.radius + 8, (255, 255, 255), 3)
            danger = self.ai_state.get("telegraph_radius", 0)
            if danger:
                arcade.draw_circle_filled(self.x, self.y, danger, (255, 60, 40, 40))
                arcade.draw_circle_outline(self.x, self.y, danger, (255, 80, 60, 200), 3)
        # Shield arc
        arc = self.template.shield_arc
        if arc > 0:
            color = (255, 255, 255) if self.block_flash > 0 else (150, 160, 200)
            if self.disarmed:
                color = (90, 90, 100)
            facing_deg = math.degrees(self.facing)
            d = (self.radius + 8) * 2
            arcade.draw_arc_outline(
                self.x, self.y, d, d, color,
                facing_deg - arc / 2, facing_deg + arc / 2, 6,
            )
        if self.untargetable:
            return  # faded: no health bar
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
        # Status pips above the health bar
        for i, active in enumerate(self.statuses.values()):
            arcade.draw_circle_filled(bx + 4 + i * 10, by + bar_h + 6, 4, active.defn.color)
        # Elite affix names
        if self.is_elite:
            if self._label is None:
                self._label = arcade.Text(
                    " ".join(a.name for a in self.affixes), 0, 0,
                    self.affixes[0].color, 10, anchor_x="center", bold=True,
                )
            self._label.x = self.x
            self._label.y = by + bar_h + 14
            self._label.draw()

    def _draw_ally(self) -> None:
        """Allies: ghostly green body with a lifetime bar."""
        arcade.draw_circle_filled(self.x, self.y, self.radius + 6, (80, 255, 140, 60))
        if self.texture is not None:
            arcade.draw_texture_rect(
                self._facing_texture(), self._sprite_rect(),
                color=_ALLY_TINT, alpha=200, pixelated=True,
            )
        else:
            arcade.draw_circle_filled(self.x, self.y, self.radius, (120, 255, 160, 200))
        if self.lifetime is not None and self.ally_lifetime > 0:
            bar_w = self.radius * 2.5
            bx = self.x - bar_w / 2
            by = self.y + self.radius + 6
            ratio = max(0.0, self.lifetime / self.ally_lifetime)
            arcade.draw_lrbt_rectangle_filled(bx, bx + bar_w, by, by + 4, (40, 60, 40))
            arcade.draw_lrbt_rectangle_filled(bx, bx + bar_w * ratio, by, by + 4, (80, 255, 140))


# ---------------------------------------------------------------------------
# Spawner
# ---------------------------------------------------------------------------


def difficulty_at(x: float, y: float) -> float:
    """Difficulty at a world position: +1 per 1000 px, softened past the lava.

    Beyond DIFFICULTY_SOFTEN_START it grows by DIFFICULTY_SOFTEN_FACTOR per
    1000 px, so the outer areas stay beatable and get hard through their rules.
    """
    dist = math.hypot(x, y)
    if dist <= DIFFICULTY_SOFTEN_START:
        return dist / DIFFICULTY_SCALE_DISTANCE
    return (DIFFICULTY_SOFTEN_START
            + (dist - DIFFICULTY_SOFTEN_START) * DIFFICULTY_SOFTEN_FACTOR) / DIFFICULTY_SCALE_DISTANCE


def choose_template(difficulty: float, biome_weights: Dict[str, float] | None = None) -> str:
    """Choose an enemy template weighted by difficulty and biome.

    Each template's ``spawn_weight`` gives its weight at *difficulty*.
    *biome_weights* maps template id to a multiplier from the current biome;
    templates not listed get 1.0, or 0.0 if they are ``biome_exclusive``.
    """
    biome_weights = biome_weights or {}
    weights: Dict[str, float] = {}
    for tid, tmpl in ENEMY_TEMPLATES.items():
        base, per_difficulty = tmpl.spawn_weight
        w = max(0.0, base + per_difficulty * difficulty)
        default_mult = 0.0 if tmpl.biome_exclusive else 1.0
        w *= biome_weights.get(tid, default_mult)
        if w > 0:
            weights[tid] = w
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
    enemies: List[Enemy], player_x: float, player_y: float, biome: "BiomeDef",
) -> None:
    """Maintain the enemy population around the player, following the biome's rules.

    The biome sets the enemy weights, extra elite chance and affixes, and a
    speed multiplier.
    """
    if len(enemies) >= MAX_ENEMIES:
        return

    to_spawn = MAX_ENEMIES - len(enemies)
    for _ in range(min(to_spawn, 3)):  # spawn a few per frame at most
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(ENEMY_SPAWN_RADIUS_MIN, ENEMY_SPAWN_RADIUS_MAX)
        ex = player_x + math.cos(angle) * dist
        ey = player_y + math.sin(angle) * dist

        diff = difficulty_at(ex, ey)
        tid = choose_template(diff, biome.enemy_weights)
        for i in range(random.randint(*ENEMY_TEMPLATES[tid].pack_size)):
            if len(enemies) >= MAX_ENEMIES:
                break
            a = random.uniform(0, 2 * math.pi)
            offset = 0 if i == 0 else random.uniform(40, 90)
            enemy = Enemy(tid, ex + math.cos(a) * offset, ey + math.sin(a) * offset, diff)
            enemy.speed *= biome.enemy_speed_mult
            enemy.make_elite(roll_affixes(diff, bonus_chance=biome.elite_bonus,
                                          extra=biome.extra_affixes))
            enemies.append(enemy)


def despawn_far_enemies(enemies: List[Enemy], player_x: float, player_y: float) -> None:
    """Remove enemies too far from the player (bosses stay)."""
    enemies[:] = [
        e
        for e in enemies
        if e.template.boss or math.hypot(e.x - player_x, e.y - player_y) < ENEMY_DESPAWN_DISTANCE
    ]
