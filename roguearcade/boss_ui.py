"""Boss health bar at the top of the screen (below notifications)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import arcade

from roguearcade.constants import SCREEN_HEIGHT, SCREEN_WIDTH
from roguearcade.ui_text import draw_text

if TYPE_CHECKING:
    from roguearcade.enemies import Enemy

BAR_W, BAR_H = 640, 16


def draw_boss_bar(boss: "Enemy") -> None:
    left = SCREEN_WIDTH / 2 - BAR_W / 2
    bottom = SCREEN_HEIGHT - 110
    ratio = max(0.0, boss.health / boss.max_health)
    enraged = ratio < boss.behavior_params.get("enrage_at", 0.5)
    draw_text(boss.name.upper() + ("  (ENRAGED)" if enraged else ""), SCREEN_WIDTH / 2,
              bottom + BAR_H + 8, (255, 120, 90) if enraged else (240, 220, 200), 15,
              anchor_x="center", bold=True)
    arcade.draw_lrbt_rectangle_filled(left - 3, left + BAR_W + 3, bottom - 3, bottom + BAR_H + 3,
                                      (20, 10, 10, 220))
    arcade.draw_lrbt_rectangle_filled(left, left + BAR_W * ratio, bottom, bottom + BAR_H,
                                      (200, 40, 40))
    arcade.draw_lrbt_rectangle_outline(left - 3, left + BAR_W + 3, bottom - 3,
                                       bottom + BAR_H + 3, (230, 190, 120), 2)
