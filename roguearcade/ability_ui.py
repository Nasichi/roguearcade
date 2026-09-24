"""HUD ability bar: one box per ability slot, with key, cooldown and level.

Pure drawing.  Hovering a slot shows the ability's description; the bar is not
clickable, since a click cannot aim an ability.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import arcade

from roguearcade.abilities import ACTIVE
from roguearcade.buttons import ClickMap
from roguearcade.constants import ABILITY_KEY_LABELS, ABILITY_SLOTS
from roguearcade.sprites import get_sprite
from roguearcade.ui_text import draw_text

if TYPE_CHECKING:
    from roguearcade.player import Player

SLOT_SIZE, SLOT_GAP = 56, 10
_EMPTY_EDGE = (70, 70, 90)
_DIM = (150, 150, 150)


def bar_width() -> float:
    return ABILITY_SLOTS * SLOT_SIZE + (ABILITY_SLOTS - 1) * SLOT_GAP


def draw_ability_bar(player: "Player", clicks: ClickMap, left: float, bottom: float) -> None:
    hovered = None
    for i in range(ABILITY_SLOTS):
        x = left + i * (SLOT_SIZE + SLOT_GAP)
        right, top = x + SLOT_SIZE, bottom + SLOT_SIZE
        arcade.draw_lrbt_rectangle_filled(x, right, bottom, top, (20, 20, 30, 200))
        owned = player.abilities[i] if i < len(player.abilities) else None
        if owned is None:
            arcade.draw_lrbt_rectangle_outline(x, right, bottom, top, _EMPTY_EDGE, 2)
            draw_text(ABILITY_KEY_LABELS[i], x + 4, top - 14, (90, 90, 100), 10)
            continue
        adef = owned.defn
        # Icon between the key / tag row at the top and the level pips at the bottom
        cx, cy = x + SLOT_SIZE / 2, bottom + 29
        tex = get_sprite(f"ability_{owned.ability_id}")
        if tex is not None:
            arcade.draw_texture_rect(tex, arcade.XYWH(cx, cy, 32, 32), pixelated=True)
        else:
            arcade.draw_circle_filled(cx, cy, 16, adef.color)
            draw_text(adef.name[0], cx, cy, (20, 20, 30), 14, anchor_x="center",
                      anchor_y="center", bold=True)
        # Cooldown: dark fill that drains from the top, seconds in the middle
        if owned.cooldown > 0 and owned.cooldown_total > 0:
            frac = owned.cooldown / owned.cooldown_total
            arcade.draw_lrbt_rectangle_filled(
                x, right, bottom, bottom + SLOT_SIZE * frac, (0, 0, 0, 150))
            if adef.kind == ACTIVE:
                draw_text(f"{owned.cooldown:.0f}" if owned.cooldown >= 1 else
                          f"{owned.cooldown:.1f}", cx, cy, arcade.color.WHITE, 15,
                          anchor_x="center", anchor_y="center", bold=True)
        ready = adef.kind != ACTIVE or owned.cooldown <= 0
        arcade.draw_lrbt_rectangle_outline(x, right, bottom, top,
                                           adef.color if ready else _EMPTY_EDGE, 2)
        # Key (actives) or passive tag
        if adef.kind == ACTIVE:
            draw_text(ABILITY_KEY_LABELS[i], x + 4, top - 14, arcade.color.WHITE, 10, bold=True)
        else:
            draw_text("AUTO" if adef.auto_casts else "PASSIVE", right - 3, top - 10,
                      _DIM, 7, anchor_x="right")
        # Level pips
        for lv in range(adef.max_level):
            color = adef.color if lv < owned.level else (60, 60, 70)
            arcade.draw_circle_filled(x + 8 + lv * 10, bottom + 6, 3, color)
        if clicks.hovered(x, right, bottom, top):
            hovered = (owned, x)
    if hovered is not None:
        _tooltip(*hovered, bottom + SLOT_SIZE + 10)


def _tooltip(owned, x: float, bottom: float) -> None:
    adef = owned.defn
    width, height = 300, 110
    left = max(10, x + SLOT_SIZE / 2 - width / 2)
    arcade.draw_lrbt_rectangle_filled(left, left + width, bottom, bottom + height,
                                      (18, 18, 28, 235))
    arcade.draw_lrbt_rectangle_outline(left, left + width, bottom, bottom + height,
                                       adef.color, 2)
    top = bottom + height
    draw_text(f"{adef.name}  Lv {owned.level}", left + 10, top - 22, adef.color, 14, bold=True)
    draw_text(adef.kind_label, left + width - 10, top - 22, _DIM, 11, anchor_x="right")
    draw_text(adef.describe(owned.level), left + 10, top - 34, (220, 220, 220), 11,
              multiline=True, width=width - 20, anchor_y="top")
