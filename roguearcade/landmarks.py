"""Landmarks – points of interest placed procedurally across the world.

The world is split into ``LANDMARK_CELL_SIZE`` cells; each cell may hold one
landmark (``LANDMARK_CHANCE``), placed and typed from a per-run seed, so every
run has a different map.  ``LandmarkMap`` creates landmarks lazily and caches
them, so a landmark remembers that it was used.

Each ``LandmarkDef`` names its handlers: ``activate(game, landmark)`` runs when
the player walks onto it, and wave landmarks (dens, cursed chests) also have
``on_cleared(game, landmark)`` for when their wave is defeated.  Handlers act
through GameView's small public API: ``notify``, ``gain_xp``, ``drop_loot``,
``drop_unique``, ``start_wave`` and ``open_forge``.

Add new landmarks by writing handlers and adding an entry to ``LANDMARK_DEFS``
(plus a ``landmark_<id>`` sprite in ``generate_sprites.py``).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Dict, List, Optional, Tuple

import arcade

from roguearcade.constants import (
    DIFFICULTY_XP_SCALE,
    FORGE_RARITY_COST,
    FORGE_REROLL_COST,
    LANDMARK_CELL_SIZE,
    LANDMARK_CHANCE,
    LANDMARK_MIN_DISTANCE,
    UNIQUE_DROP_CHANCE_DEN,
)
from roguearcade.enemies import difficulty_at
from roguearcade.items import ENCHANTMENT_DEFS, MAX_UPGRADED_RARITY, RARITY_ORDER, Item
from roguearcade.sprites import get_sprite
from roguearcade.ui_text import draw_text

if TYPE_CHECKING:
    from roguearcade.views import GameView

Handler = Callable[["GameView", "Landmark"], None]

_USED_TINT = arcade.types.Color(110, 110, 110)  # used landmarks are drawn greyed out


@dataclass
class LandmarkDef:
    name: str
    color: Tuple[int, int, int]
    description: str
    activate: Handler
    on_cleared: Optional[Handler] = None  # wave landmarks: called when the wave is beaten
    weight: float = 1.0  # relative chance to be placed
    min_difficulty: float = 0.0  # only placed at least this far out
    sound: str = "landmark"
    radius: float = 40


@dataclass
class Landmark:
    x: float
    y: float
    landmark_id: str
    used: bool = False

    @property
    def defn(self) -> LandmarkDef:
        return LANDMARK_DEFS[self.landmark_id]

    @property
    def difficulty(self) -> float:
        return difficulty_at(self.x, self.y)

    def draw(self) -> None:
        defn = self.defn
        r = defn.radius
        color = (90, 90, 90) if self.used else defn.color
        arcade.draw_circle_filled(self.x, self.y, r, (*color, 50))
        arcade.draw_circle_outline(self.x, self.y, r, (*color, 160), 2)
        tex = get_sprite(f"landmark_{self.landmark_id}")
        if tex is not None:
            arcade.draw_texture_rect(
                tex, arcade.XYWH(self.x, self.y + 6, r * 2.2, r * 2.2), pixelated=True,
                color=_USED_TINT if self.used else arcade.color.WHITE,
                alpha=170 if self.used else 255,
            )
        else:
            arcade.draw_circle_filled(self.x, self.y, 14, color)
        if not self.used:
            draw_text(defn.name, self.x, self.y + r + 22, defn.color, 11,
                      anchor_x="center", anchor_y="center", bold=True)


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------


def _shrine(game: "GameView", lm: Landmark) -> None:
    game.player.health = game.player.max_health
    cleansed = game.equipment.cleanse_one()
    lm.used = True
    game.notify(f"Shrine: healed and cleansed {cleansed.name}!" if cleansed
                else "Shrine: health restored!")


def _vault(game: "GameView", lm: Landmark) -> None:
    lm.used = True
    game.drop_loot(lm.x, lm.y, random.randint(2, 3), rarity_bonus=2, curse_chance=0.0)
    game.notify("Vault: treasure found!")


def _den(game: "GameView", lm: Landmark) -> None:
    lm.used = True
    game.start_wave(lm, random.randint(6, 10))
    game.notify("Monster Den: defeat all enemies!")


def _den_cleared(game: "GameView", lm: Landmark) -> None:
    level = max(1, int(math.hypot(lm.x, lm.y) / 1000))
    game.drop_loot(lm.x, lm.y, 1, rarity_bonus=1, level=level)
    got_unique = game.drop_unique(lm.x, lm.y, UNIQUE_DROP_CHANCE_DEN)
    bonus = int(50 * max(1.0, math.hypot(lm.x, lm.y) / 1000))
    game.gain_xp(bonus)
    game.notify(f"Den cleared! +{bonus} XP." + (" A unique item dropped!" if got_unique else ""))


def _fountain(game: "GameView", lm: Landmark) -> None:
    lm.used = True
    game.player.health = game.player.max_health
    game.player.add_buff("blessed", 60.0)
    game.notify("Fountain: healed and Blessed for 60s (+20% damage, regeneration)")


def _altar(game: "GameView", lm: Landmark) -> None:
    """Pay 25% of max HP (never lethal) for a strong but often cursed item."""
    lm.used = True
    p = game.player
    p.health = max(1.0, p.health - p.max_health * 0.25)
    game.drop_loot(lm.x, lm.y, 1, rarity_bonus=2.5, curse_chance=0.35)
    game.notify("Blood Altar: your blood buys a gift...")


def _forge(game: "GameView", lm: Landmark) -> None:
    game.open_forge(lm)  # the forge marks itself used after one purchase


def _cursed_chest(game: "GameView", lm: Landmark) -> None:
    lm.used = True
    game.start_wave(lm, random.randint(4, 6), elite=True)
    game.notify("Cursed Chest: an elite ambush!")


def _cursed_chest_cleared(game: "GameView", lm: Landmark) -> None:
    game.drop_loot(lm.x, lm.y, 2, rarity_bonus=2)
    got_unique = game.drop_unique(lm.x, lm.y, 0.5)
    game.notify("The curse breaks!" + (" A unique item dropped!" if got_unique else ""))


# Add new landmarks here to extend the system
LANDMARK_DEFS: Dict[str, LandmarkDef] = {
    "shrine": LandmarkDef("Ruined Shrine", (60, 200, 200), "Heals and cleanses a curse",
                          _shrine, weight=3.0),
    "vault": LandmarkDef("Treasure Vault", (220, 200, 60), "Contains treasure",
                         _vault, weight=2.0),
    "den": LandmarkDef("Monster Den", (200, 60, 60), "Defeat a wave for a reward",
                       _den, _den_cleared, weight=2.0),
    "fountain": LandmarkDef("Fountain", (90, 170, 255), "Heals and blesses you",
                            _fountain, weight=2.0),
    "altar": LandmarkDef("Blood Altar", (190, 30, 60), "Trade blood for an item",
                         _altar, weight=1.5),
    "forge": LandmarkDef("Forge", (255, 140, 50), "Improve one equipped item",
                         _forge, weight=1.5, min_difficulty=1.0, sound="forge"),
    "cursed_chest": LandmarkDef("Cursed Chest", (170, 80, 220), "Elite ambush, great loot",
                                _cursed_chest, _cursed_chest_cleared, weight=1.0,
                                min_difficulty=1.5),
}


# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------


class LandmarkMap:
    """Procedural landmarks for one run: at most one per cell, created on demand."""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self._cells: Dict[Tuple[int, int], Optional[Landmark]] = {}

    def cell(self, cx: int, cy: int) -> Optional[Landmark]:
        key = (cx, cy)
        if key not in self._cells:
            self._cells[key] = self._generate(cx, cy)
        return self._cells[key]

    def _generate(self, cx: int, cy: int) -> Optional[Landmark]:
        rng = random.Random(hash((self.seed, cx, cy)))
        if rng.random() >= LANDMARK_CHANCE:
            return None
        x = (cx + rng.uniform(0.2, 0.8)) * LANDMARK_CELL_SIZE
        y = (cy + rng.uniform(0.2, 0.8)) * LANDMARK_CELL_SIZE
        if math.hypot(x, y) < LANDMARK_MIN_DISTANCE:
            return None
        difficulty = difficulty_at(x, y)
        options = [lid for lid, d in LANDMARK_DEFS.items() if d.min_difficulty <= difficulty]
        lid = rng.choices(options, weights=[LANDMARK_DEFS[o].weight for o in options])[0]
        return Landmark(x, y, lid)

    def in_rect(self, left: float, bottom: float, right: float, top: float) -> List[Landmark]:
        size = LANDMARK_CELL_SIZE
        found = []
        for cx in range(math.floor(left / size), math.floor(right / size) + 1):
            for cy in range(math.floor(bottom / size), math.floor(top / size) + 1):
                lm = self.cell(cx, cy)
                if lm is not None and left <= lm.x <= right and bottom <= lm.y <= top:
                    found.append(lm)
        return found

    def near(self, x: float, y: float, radius: float) -> List[Landmark]:
        return [lm for lm in self.in_rect(x - radius, y - radius, x + radius, y + radius)
                if math.hypot(lm.x - x, lm.y - y) <= radius]


# ---------------------------------------------------------------------------
# Forge
# ---------------------------------------------------------------------------


def forge_rarity_cost(item: Item, difficulty: float) -> int:
    return int(FORGE_RARITY_COST * (item.rarity_rank + 1) * DIFFICULTY_XP_SCALE ** difficulty)


def forge_reroll_cost(item: Item, difficulty: float) -> int:
    return int(FORGE_REROLL_COST * DIFFICULTY_XP_SCALE ** difficulty)


def can_raise_rarity(item: Item) -> bool:
    """Forges raise rarity up to MAX_UPGRADED_RARITY (Mythic only drops)."""
    return not item.is_unique and item.rarity_rank < RARITY_ORDER.index(MAX_UPGRADED_RARITY)


def raise_rarity(item: Item) -> None:
    item.rarity = RARITY_ORDER[item.rarity_rank + 1]


def reroll_enchantment(item: Item) -> None:
    """Give the item a different random enchantment."""
    item.enchantment = random.choice([e for e in ENCHANTMENT_DEFS if e != item.enchantment])
