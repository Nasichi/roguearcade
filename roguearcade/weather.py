"""Storms: periodic weather in a biome (``BiomeDef.storm``).

``Weather`` tracks the storm of the biome the player is in.  Between storms it
counts down ``interval``; a storm then lasts ``duration`` seconds.  Kinds:

* ``blizzard``: shrinks vision to ``params["vision"]`` and slows the player
  (``params["player_speed_mult"]``); snow is drawn over the screen.
* ``eruptions``: every ``params["every"]`` seconds (±30%) an ``Eruption``
  appears within ``params["range"]`` of the player: a warning circle, then a
  blast of ``params["radius"]`` that hurts the player and enemies for
  ``ERUPTION_BASE_DAMAGE`` scaled like enemy damage.

Leaving the biome ends its storm.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Dict, Optional, Tuple

import arcade

from roguearcade import audio
from roguearcade.areas import Eruption
from roguearcade.constants import DIFFICULTY_DMG_SCALE, ERUPTION_BASE_DAMAGE

if TYPE_CHECKING:
    from roguearcade.biomes import BiomeDef


@dataclass
class StormDef:
    name: str
    kind: str  # "blizzard" or "eruptions"
    interval: float  # seconds between storms
    duration: float
    color: Tuple[int, int, int]  # HUD banner color
    params: Dict[str, float] = field(default_factory=dict)
    sound: str = ""


class Weather:
    """The storm state of the player's current biome."""

    def __init__(self) -> None:
        self.biome_id: Optional[str] = None
        self.storm: Optional[StormDef] = None
        self.timer = 0.0  # until the next storm
        self.remaining = 0.0  # of the current storm
        self.spawn_timer = 0.0
        self.time = 0.0  # for drawing

    @property
    def active(self) -> Optional[StormDef]:
        return self.storm if self.remaining > 0 else None

    def vision_radius(self) -> Optional[float]:
        storm = self.active
        return storm.params.get("vision") if storm is not None else None

    def player_speed_mult(self) -> float:
        storm = self.active
        return storm.params.get("player_speed_mult", 1.0) if storm is not None else 1.0

    def update(self, dt: float, biome_id: str, biome: "BiomeDef", x: float, y: float,
               difficulty: float, emit: Callable[[Any], None]) -> None:
        self.time += dt
        if biome_id != self.biome_id:
            # New biome: its first storm comes after half an interval
            self.biome_id, self.storm = biome_id, biome.storm
            self.remaining = 0.0
            self.timer = self.storm.interval / 2 if self.storm else 0.0
        storm = self.storm
        if storm is None:
            return
        if self.remaining <= 0:
            self.timer -= dt
            if self.timer <= 0:
                self.remaining = storm.duration
                self.spawn_timer = 0.0
                audio.play(storm.sound)
            return
        self.remaining -= dt
        if self.remaining <= 0:
            self.timer = storm.interval
        if storm.kind == "eruptions":
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                p = storm.params
                self.spawn_timer = p["every"] * random.uniform(0.7, 1.3)
                a = random.uniform(0, 2 * math.pi)
                d = random.uniform(0, p["range"])
                damage = ERUPTION_BASE_DAMAGE * DIFFICULTY_DMG_SCALE ** difficulty
                emit(Eruption(x + math.cos(a) * d, y + math.sin(a) * d, p["radius"], damage))

    def draw_overlay(self, width: float, height: float) -> None:
        """Screen-space weather effects (snow during a blizzard)."""
        storm = self.active
        if storm is None or storm.kind != "blizzard":
            return
        t = self.time
        points = []
        for i in range(160):
            x = (i * 97.3 + t * (180 + i % 7 * 20)) % width
            y = height - (i * 173.1 + t * (420 + i % 5 * 40)) % height
            points += [(x, y), (x - 10, y + 22)]
        arcade.draw_lines(points, (235, 245, 255, 170), 2)
