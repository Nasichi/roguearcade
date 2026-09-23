"""Biome system – ring-based biomes, landmarks, and environmental hazards.

The world is divided into concentric rings around the origin.  Each ring is a
different biome with its own visual style, enemy weighting, hazard type, and
landmark pool.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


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


BIOME_DEFS: Dict[str, BiomeDef] = {
    "plains": BiomeDef(
        name="Plains",
        bg_color=(30, 30, 40),
        grid_color=(50, 50, 60),
        ground_tint=(0, 0, 0, 0),
        enemy_weights={"slime": 1.5, "bat": 1.2, "skeleton": 0.8, "archer": 0.6,
                       "big_slime": 1.0},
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
    ),
}

# Distance thresholds for biome rings (from origin)
# plains: 0-1000, forest: 1000-2500, cave: 2500-4500, graveyard: 4500-6500, lava: 6500+
BIOME_RINGS: List[Tuple[float, str]] = [
    (0, "plains"),
    (1000, "forest"),
    (2500, "cave"),
    (4500, "graveyard"),
    (6500, "lava"),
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
HAZARD_CELL_SIZE = 200  # world units per cell
HAZARD_RADIUS = 60  # radius of a hazard patch (visual + collision)


def _cell_seed(cx: int, cy: int) -> int:
    """Deterministic seed for a grid cell."""
    return hash((cx * 73856093) ^ (cy * 19349663)) & 0xFFFFFFFF


def hazard_at_cell(cx: int, cy: int) -> bool:
    """Return whether a hazard zone exists in grid cell (cx, cy).

    Only cells whose biome has a hazard can spawn one.  ~18% of eligible cells
    have a hazard.
    """
    world_x = cx * HAZARD_CELL_SIZE + HAZARD_CELL_SIZE // 2
    world_y = cy * HAZARD_CELL_SIZE + HAZARD_CELL_SIZE // 2
    biome = biome_at(world_x, world_y)
    if biome.hazard is None:
        return False
    rng = random.Random(_cell_seed(cx, cy))
    return rng.random() < 0.18


def hazard_world_pos(cx: int, cy: int) -> Tuple[float, float]:
    """Return the world-space center of a hazard in cell (cx, cy).

    The position is jittered within the cell so hazards don't look grid-aligned.
    """
    rng = random.Random(_cell_seed(cx, cy))
    rng.random()  # consume the spawn check value
    jx = rng.uniform(0.2, 0.8)
    jy = rng.uniform(0.2, 0.8)
    return (cx * HAZARD_CELL_SIZE + jx * HAZARD_CELL_SIZE,
            cy * HAZARD_CELL_SIZE + jy * HAZARD_CELL_SIZE)


def get_visible_hazards(
    view_left: float, view_bottom: float, view_right: float, view_top: float
) -> List[Tuple[float, float, HazardDef]]:
    """Return list of (x, y, hazard_def) for hazards visible in the viewport."""
    results: List[Tuple[float, float, HazardDef]] = []
    margin = HAZARD_RADIUS
    cl = int(math.floor((view_left - margin) / HAZARD_CELL_SIZE))
    cr = int(math.ceil((view_right + margin) / HAZARD_CELL_SIZE))
    cb = int(math.floor((view_bottom - margin) / HAZARD_CELL_SIZE))
    ct = int(math.ceil((view_top + margin) / HAZARD_CELL_SIZE))

    for cx in range(cl, cr + 1):
        for cy in range(cb, ct + 1):
            if hazard_at_cell(cx, cy):
                wx, wy = hazard_world_pos(cx, cy)
                biome = biome_at(wx, wy)
                if biome.hazard is not None:
                    results.append((wx, wy, biome.hazard))
    return results


def player_hazard(px: float, py: float) -> Optional[HazardDef]:
    """If the player is standing on a hazard, return its definition."""
    cx = int(math.floor(px / HAZARD_CELL_SIZE))
    cy = int(math.floor(py / HAZARD_CELL_SIZE))
    # Check the cell the player is in plus adjacent cells
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            ccx, ccy = cx + dx, cy + dy
            if hazard_at_cell(ccx, ccy):
                wx, wy = hazard_world_pos(ccx, ccy)
                dist = math.hypot(px - wx, py - wy)
                if dist < HAZARD_RADIUS:
                    biome = biome_at(wx, wy)
                    return biome.hazard
    return None


# ---------------------------------------------------------------------------
# Landmarks
# ---------------------------------------------------------------------------


@dataclass
class LandmarkDef:
    """Definition for a type of landmark."""
    name: str
    color: Tuple[int, int, int]
    radius: float  # interaction / draw radius
    description: str
    landmark_type: str  # "shrine", "vault", "den"


LANDMARK_DEFS: Dict[str, LandmarkDef] = {
    "shrine": LandmarkDef(
        name="Ruined Shrine",
        color=(60, 200, 200),
        radius=40,
        description="Restores health",
        landmark_type="shrine",
    ),
    "vault": LandmarkDef(
        name="Treasure Vault",
        color=(220, 200, 60),
        radius=40,
        description="Contains treasure",
        landmark_type="vault",
    ),
    "den": LandmarkDef(
        name="Monster Den",
        color=(200, 60, 60),
        radius=40,
        description="Defeat enemies for a reward",
        landmark_type="den",
    ),
}

# Landmarks are placed at fixed distance rings from origin
LANDMARK_RING_START = 1500  # first ring distance
LANDMARK_RING_SPACING = 1500  # distance between rings
LANDMARK_COUNT_PER_RING = 3  # number of landmarks per ring
LANDMARK_RING_COUNT = 5  # number of rings


@dataclass
class Landmark:
    """A placed landmark in the world."""
    x: float
    y: float
    landmark_id: str  # key into LANDMARK_DEFS
    used: bool = False  # whether the player has already interacted

    @property
    def defn(self) -> LandmarkDef:
        return LANDMARK_DEFS[self.landmark_id]


def generate_landmarks(seed: int = 42) -> List[Landmark]:
    """Generate all landmarks for the world. Deterministic given the seed."""
    rng = random.Random(seed)
    landmarks: List[Landmark] = []

    landmark_types = list(LANDMARK_DEFS.keys())

    for ring_idx in range(LANDMARK_RING_COUNT):
        ring_dist = LANDMARK_RING_START + ring_idx * LANDMARK_RING_SPACING
        # Distribute landmarks evenly around the ring with some jitter
        base_angle = rng.uniform(0, 2 * math.pi)
        for i in range(LANDMARK_COUNT_PER_RING):
            angle = base_angle + (2 * math.pi / LANDMARK_COUNT_PER_RING) * i
            angle += rng.uniform(-0.3, 0.3)  # jitter
            dist = ring_dist + rng.uniform(-200, 200)

            x = math.cos(angle) * dist
            y = math.sin(angle) * dist

            # Cycle through landmark types, with some randomness
            lid = landmark_types[(ring_idx * LANDMARK_COUNT_PER_RING + i) % len(landmark_types)]
            # Occasionally randomize
            if rng.random() < 0.3:
                lid = rng.choice(landmark_types)

            landmarks.append(Landmark(x=x, y=y, landmark_id=lid))

    return landmarks
