"""Biome system – ring-based biomes and environmental hazards.

The world is divided into concentric rings around the origin.  Each ring is a
different biome with its own visual style, enemy weighting and hazard type.
Landmarks live in ``landmarks.py``.
"""

from __future__ import annotations

import functools
import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from roguearcade.weather import StormDef


# ---------------------------------------------------------------------------
# Biome definitions
# ---------------------------------------------------------------------------


@dataclass
class HazardDef:
    """Definition for a biome's environmental hazard."""
    name: str
    color: Tuple[int, int, int, int]  # RGBA for the ground patch
    damage_per_second: float  # DPS while standing in it
    speed_multiplier: float  # 1.0 = normal, 0.5 = half speed
    chance: float = 0.18  # share of the biome's grid cells with a hazard
    radius: float = 60  # patch radius (at most HAZARD_MAX_RADIUS)
    slippery: bool = False  # ice: the player slides (see Player.traction)
    pull: float = 0.0  # drags the player toward the center, px/s


@dataclass
class BiomeDef:
    """Definition for one biome ring."""
    name: str
    # Visual
    bg_color: Tuple[int, int, int]
    grid_color: Tuple[int, int, int]
    ground_tint: Tuple[int, int, int, int]  # RGBA overlay drawn on ground tiles
    # Enemy weight multipliers (applied on top of difficulty weights).
    # Biome-exclusive enemies only spawn where they are listed here.
    enemy_weights: Dict[str, float] = field(default_factory=dict)
    # Hazard
    hazard: Optional[HazardDef] = None
    # Boss: enemy template spawned once per run when the player is in this
    # biome and at least boss_distance from the origin
    boss: Optional[str] = None
    boss_distance: float = 0.0
    # Rules that make an area harder by design (defaults change nothing)
    elite_bonus: float = 0.0  # added to the elite chance
    extra_affixes: int = 0  # more affixes per elite
    enemy_speed_mult: float = 1.0
    vision_radius: Optional[float] = None  # darkness: sight radius (None = daylight)
    storm: Optional[StormDef] = None  # periodic weather (see weather.py)


BIOME_DEFS: Dict[str, BiomeDef] = {
    "plains": BiomeDef(
        name="Plains",
        bg_color=(30, 30, 40),
        grid_color=(50, 50, 60),
        ground_tint=(0, 0, 0, 0),
        enemy_weights={"slime": 1.5, "bat": 1.2, "skeleton": 0.8, "archer": 0.6,
                       "big_slime": 1.0},
        boss="slime_king",
        boss_distance=700,
    ),
    "forest": BiomeDef(
        name="Forest",
        bg_color=(20, 35, 20),
        grid_color=(40, 60, 40),
        ground_tint=(20, 50, 20, 40),
        enemy_weights={"slime": 1.3, "bat": 1.0, "skeleton": 1.0, "archer": 0.8,
                       "boar": 1.0, "big_slime": 0.5},
        hazard=HazardDef(
            name="Spike Trap",
            color=(120, 100, 60, 100),
            damage_per_second=15,
            speed_multiplier=0.7,
        ),
        boss="alpha_boar",
        boss_distance=1400,
    ),
    "cave": BiomeDef(
        name="Cave",
        bg_color=(25, 25, 35),
        grid_color=(45, 45, 65),
        ground_tint=(30, 30, 60, 45),
        enemy_weights={"slime": 0.6, "bat": 1.8, "skeleton": 1.2, "archer": 1.0,
                       "bomb_beetle": 1.2, "boar": 0.4, "skeleton_guard": 0.5},
        hazard=HazardDef(
            name="Falling Rocks",
            color=(90, 80, 70, 100),
            damage_per_second=12,
            speed_multiplier=0.6,
        ),
        boss="brood_mother",
        boss_distance=3000,
    ),
    "graveyard": BiomeDef(
        name="Graveyard",
        bg_color=(30, 20, 35),
        grid_color=(55, 40, 65),
        ground_tint=(40, 20, 50, 50),
        enemy_weights={"slime": 0.4, "bat": 0.8, "skeleton": 1.8, "archer": 1.5,
                       "wraith": 1.2, "skeleton_guard": 1.0},
        hazard=HazardDef(
            name="Poison Swamp",
            color=(60, 100, 40, 100),
            damage_per_second=10,
            speed_multiplier=0.5,
        ),
        boss="bone_lord",
        boss_distance=5000,
    ),
    "lava": BiomeDef(
        name="Lava Wastes",
        bg_color=(40, 20, 15),
        grid_color=(70, 40, 35),
        ground_tint=(60, 20, 10, 55),
        enemy_weights={"slime": 0.3, "bat": 0.6, "skeleton": 1.5, "archer": 2.0,
                       "magma_elemental": 1.5, "bomb_beetle": 0.8},
        hazard=HazardDef(
            name="Lava Pool",
            color=(180, 60, 20, 120),
            damage_per_second=20,
            speed_multiplier=0.4,
        ),
        boss="magma_titan",
        boss_distance=7000,
    ),
    # --- Past the lava: harder by design (rules, terrain, darkness, storms) ---
    "frozen": BiomeDef(
        name="Frozen Wastes",
        bg_color=(22, 30, 42),
        grid_color=(60, 80, 100),
        ground_tint=(180, 220, 255, 30),
        enemy_weights={"skeleton": 1.0, "archer": 1.0, "bat": 0.6, "wraith": 0.6,
                       "frost_wolf": 1.2, "ice_golem": 1.2},
        hazard=HazardDef(
            name="Ice Sheet",
            color=(170, 220, 255, 70),
            damage_per_second=10,
            speed_multiplier=1.0,
            chance=0.25, radius=80, slippery=True,
        ),
        boss="frost_wyrm",
        boss_distance=8600,
        elite_bonus=0.05,
        enemy_speed_mult=1.1,
        storm=StormDef("Blizzard", "blizzard", interval=45, duration=12,
                       color=(200, 230, 255),
                       params={"vision": 380, "player_speed_mult": 0.8}, sound="wind"),
    ),
    "shadow": BiomeDef(
        name="Shadow Realm",
        bg_color=(14, 10, 22),
        grid_color=(40, 30, 60),
        ground_tint=(60, 20, 90, 45),
        enemy_weights={"skeleton": 0.8, "archer": 0.8, "wraith": 1.5, "skeleton_guard": 0.6,
                       "shade": 2.0, "void_caster": 1.5},
        hazard=HazardDef(
            name="Void Rift",
            color=(90, 30, 140, 130),
            damage_per_second=25,
            speed_multiplier=0.8,
            chance=0.16, radius=80, pull=120,
        ),
        boss="umbral_king",
        boss_distance=10600,
        elite_bonus=0.10,
        extra_affixes=1,
        enemy_speed_mult=1.15,
        vision_radius=450,
    ),
    "abyss": BiomeDef(
        name="The Abyss",
        bg_color=(10, 4, 8),
        grid_color=(50, 16, 30),
        ground_tint=(90, 10, 30, 50),
        enemy_weights={"shade": 1.0, "void_caster": 0.8, "wraith": 0.6, "magma_elemental": 0.6,
                       "abyssal_horror": 1.5, "soul_reaper": 1.8},
        hazard=HazardDef(
            name="Soulfire",
            color=(40, 200, 160, 130),
            damage_per_second=40,
            speed_multiplier=0.7,
            chance=0.22, radius=80,
        ),
        boss="the_devourer",
        boss_distance=12600,
        elite_bonus=0.15,
        extra_affixes=1,
        enemy_speed_mult=1.2,
        vision_radius=320,
        storm=StormDef("Abyssal Eruptions", "eruptions", interval=30, duration=15,
                       color=(200, 80, 255),
                       params={"every": 0.65, "range": 400, "radius": 90}, sound="eruption"),
    ),
}

# Distance thresholds for biome rings (from origin); the world ends at WORLD_RADIUS
# plains: 0-1000, forest: 1000-2500, cave: 2500-4500, graveyard: 4500-6500,
# lava: 6500-8000, frozen: 8000-10000, shadow: 10000-12000, abyss: 12000-14000
BIOME_RINGS: List[Tuple[float, str]] = [
    (0, "plains"),
    (1000, "forest"),
    (2500, "cave"),
    (4500, "graveyard"),
    (6500, "lava"),
    (8000, "frozen"),
    (10000, "shadow"),
    (12000, "abyss"),
]


def biome_at(x: float, y: float) -> BiomeDef:
    """Return the biome definition for a world position."""
    dist = math.hypot(x, y)
    biome_id = "plains"
    for threshold, bid in BIOME_RINGS:
        if dist >= threshold:
            biome_id = bid
    return BIOME_DEFS[biome_id]


def biome_id_at(x: float, y: float) -> str:
    """Return the biome id string for a world position."""
    dist = math.hypot(x, y)
    biome_id = "plains"
    for threshold, bid in BIOME_RINGS:
        if dist >= threshold:
            biome_id = bid
    return biome_id


# ---------------------------------------------------------------------------
# Environmental hazards
# ---------------------------------------------------------------------------

# Hazard zones are placed on a grid; each cell may or may not contain a hazard.
# The biome's HazardDef sets how often (chance) and how big (radius) they are.
HAZARD_CELL_SIZE = 200  # world units per cell
HAZARD_MAX_RADIUS = 100  # upper bound of HazardDef.radius (visibility margin)


def _cell_seed(cx: int, cy: int) -> int:
    """Deterministic seed for a grid cell."""
    return hash((cx * 73856093) ^ (cy * 19349663)) & 0xFFFFFFFF


@functools.lru_cache(maxsize=16384)
def hazard_in_cell(cx: int, cy: int) -> Optional[Tuple[float, float, HazardDef]]:
    """(x, y, hazard) of the hazard in grid cell (cx, cy), or None.

    Only cells whose biome has a hazard can hold one, with the hazard's
    ``chance``.  The position is jittered within the cell so hazards don't
    look grid-aligned.
    """
    center_x = cx * HAZARD_CELL_SIZE + HAZARD_CELL_SIZE // 2
    center_y = cy * HAZARD_CELL_SIZE + HAZARD_CELL_SIZE // 2
    hazard = biome_at(center_x, center_y).hazard
    if hazard is None:
        return None
    rng = random.Random(_cell_seed(cx, cy))
    if rng.random() >= hazard.chance:
        return None
    x = cx * HAZARD_CELL_SIZE + rng.uniform(0.2, 0.8) * HAZARD_CELL_SIZE
    y = cy * HAZARD_CELL_SIZE + rng.uniform(0.2, 0.8) * HAZARD_CELL_SIZE
    return x, y, hazard


def get_visible_hazards(
    view_left: float, view_bottom: float, view_right: float, view_top: float
) -> List[Tuple[float, float, HazardDef]]:
    """Return list of (x, y, hazard_def) for hazards visible in the viewport."""
    margin = HAZARD_MAX_RADIUS
    cl = int(math.floor((view_left - margin) / HAZARD_CELL_SIZE))
    cr = int(math.ceil((view_right + margin) / HAZARD_CELL_SIZE))
    cb = int(math.floor((view_bottom - margin) / HAZARD_CELL_SIZE))
    ct = int(math.ceil((view_top + margin) / HAZARD_CELL_SIZE))
    results = []
    for cx in range(cl, cr + 1):
        for cy in range(cb, ct + 1):
            found = hazard_in_cell(cx, cy)
            if found is not None:
                results.append(found)
    return results


def player_hazard(px: float, py: float) -> Optional[Tuple[float, float, HazardDef]]:
    """If the player stands on a hazard, return its (x, y, hazard_def)."""
    cx = int(math.floor(px / HAZARD_CELL_SIZE))
    cy = int(math.floor(py / HAZARD_CELL_SIZE))
    # The player's cell plus its neighbours (a hazard can reach across the edge)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            found = hazard_in_cell(cx + dx, cy + dy)
            if found is not None and math.hypot(px - found[0], py - found[1]) < found[2].radius:
                return found
    return None
