"""Forge overlay: improve one equipped item (raise its rarity or reroll its enchantment).

Pure drawing; ``GameView`` handles input.  Actions registered on the ClickMap:
``("forge_select", i)``, ``("forge", "raise" | "reroll", i)`` and ``("forge_close",)``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Tuple

import arcade

from roguearcade.buttons import ClickMap, draw_button, draw_hover_frame
from roguearcade.constants import SCREEN_HEIGHT, SCREEN_WIDTH, SLOT_SWORD
from roguearcade.items import ENCHANTMENT_DEFS, RARITY_DEFS, RARITY_ORDER, Item
from roguearcade.landmarks import (
    Landmark,
    can_raise_rarity,
    forge_rarity_cost,
    forge_reroll_cost,
)
from roguearcade.sprites import item_sprite
from roguearcade.ui_text import draw_text

if TYPE_CHECKING:
    from roguearcade.player import Player

_TEXT = (225, 225, 235)
_DIM = (140, 140, 160)
_ACCENT = (255, 140, 50)
ROW_H = 64


def forge_items(player: "Player") -> List[Tuple[str, Item]]:
    """(slot, item) for every equipped item the forge can work on."""
    return [(slot, item) for slot, item in player.equipment.equipped_items() if slot != SLOT_SWORD]


def draw_forge(player: "Player", forge: Landmark, selected: int, clicks: ClickMap) -> None:
    arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, (0, 0, 0, 170))
    clicks.add_modal()
    items = forge_items(player)
    width = 1000
    left = SCREEN_WIDTH / 2 - width / 2
    top = SCREEN_HEIGHT / 2 + max(1, len(items)) * ROW_H / 2 + 90
    bottom = SCREEN_HEIGHT / 2 - max(1, len(items)) * ROW_H / 2 - 90
    arcade.draw_lrbt_rectangle_filled(left, left + width, bottom, top, (22, 18, 16, 245))
    arcade.draw_lrbt_rectangle_outline(left, left + width, bottom, top, _ACCENT, 2)
    draw_text("FORGE", left + 30, top - 45, _ACCENT, 26, bold=True)
    draw_text(f"XP {player.xp}", left + width - 30, top - 45, (255, 215, 90), 18,
              anchor_x="right")
    draw_text("Improve one equipped item. The forge goes cold after one use.",
              left + 30, top - 72, _DIM, 13)
    if not items:
        draw_text("You have no equipment to improve.", left + 30, top - 120, _DIM, 15)

    difficulty = forge.difficulty
    for i, (slot, item) in enumerate(items):
        y = top - 110 - i * ROW_H
        row_bottom, row_top = y - ROW_H / 2 + 4, y + ROW_H / 2 - 4
        if i == selected:
            arcade.draw_lrbt_rectangle_filled(left + 16, left + width - 16, row_bottom, row_top,
                                              (60, 40, 30, 200))
        draw_hover_frame(clicks, left + 16, left + 470, row_bottom, row_top, ("forge_select", i))
        tex = item_sprite(item.slot)
        if tex is not None:
            arcade.draw_texture_rect(tex, arcade.XYWH(left + 50, y, 44, 44), pixelated=True)
        draw_text(item.display_name, left + 84, y + 4, item.rarity_color, 16)
        ench = ENCHANTMENT_DEFS[item.enchantment].name if item.enchantment else "no enchantment"
        draw_text(f"{item.rarity_label}  ·  Lv {item.level}  ·  {ench}", left + 84, y - 16,
                  _DIM, 12)

        bx = left + 480
        if can_raise_rarity(item):
            nxt = RARITY_DEFS[RARITY_ORDER[item.rarity_rank + 1]].name
            cost = forge_rarity_cost(item, difficulty)
            draw_button(clicks, bx, bx + 250, y - 18, y + 18, f"-> {nxt}: {cost} XP",
                        ("forge", "raise", i), enabled=player.xp >= cost, accent=_ACCENT,
                        size=13)
        else:
            draw_button(clicks, bx, bx + 250, y - 18, y + 18, "Max rarity",
                        ("forge", "raise", i), enabled=False, size=13)
        cost = forge_reroll_cost(item, difficulty)
        draw_button(clicks, bx + 262, bx + 490, y - 18, y + 18, f"Reroll ench.: {cost} XP",
                    ("forge", "reroll", i), enabled=player.xp >= cost, accent=_ACCENT, size=13)

    draw_text("[W/S] select  ·  [1] raise rarity  ·  [2] reroll enchantment  ·  [ESC] leave",
              left + 30, bottom + 30, _DIM, 13)
    draw_button(clicks, left + width - 200, left + width - 30, bottom + 18, bottom + 54,
                "Leave  [ESC]", ("forge_close",))
