"""Level-up overlay: pick one of the offered perk / ability cards.

Pure drawing; ``GameView`` owns the choices and handles input.  Cards are
registered on the ClickMap as ``("level_choice", index)``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Tuple

import arcade

from roguearcade.abilities import ABILITY_DEFS, ACTIVE
from roguearcade.buttons import ClickMap
from roguearcade.constants import ABILITY_KEY_LABELS, SCREEN_HEIGHT, SCREEN_WIDTH
from roguearcade.perks import ABILITY, PERK_DEFS
from roguearcade.ui_text import draw_text

if TYPE_CHECKING:
    from roguearcade.player import Player

CARD_W, CARD_H, CARD_GAP = 340, 250, 30
_TEXT = (220, 220, 220)
_DIM = (150, 150, 170)
_NEW = (120, 255, 160)


def card_rects(n: int) -> List[Tuple[float, float, float, float]]:
    """(left, right, bottom, top) of each card in screen space."""
    left0 = SCREEN_WIDTH / 2 - (n * CARD_W + (n - 1) * CARD_GAP) / 2
    bottom = SCREEN_HEIGHT / 2 - CARD_H / 2 - 20
    return [(left0 + i * (CARD_W + CARD_GAP), left0 + i * (CARD_W + CARD_GAP) + CARD_W,
             bottom, bottom + CARD_H) for i in range(n)]


def draw_level_up(player: "Player", choices: List[Tuple[str, str]], selected: int,
                  pending_level_ups: int, clicks: ClickMap) -> None:
    arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, (10, 10, 20, 170))
    clicks.add_modal()
    cx = SCREEN_WIDTH / 2
    rects = card_rects(len(choices))
    top = rects[0][3]
    draw_text(f"LEVEL UP!  Level {player.level - pending_level_ups + 1}",
              cx, top + 70, arcade.color.YELLOW, 30, anchor_x="center", bold=True)
    sub = "Choose a perk or ability"
    if pending_level_ups > 1:
        sub += f"  ({pending_level_ups - 1} more after this)"
    draw_text(sub, cx, top + 35, (200, 200, 200), 16, anchor_x="center")

    for i, ((kind, choice_id), rect) in enumerate(zip(choices, rects)):
        if kind == ABILITY:
            color = ABILITY_DEFS[choice_id].color
        else:
            color = PERK_DEFS[choice_id].color
        left, right, bottom, top_ = rect
        hover = clicks.hovered(left, right, bottom, top_)
        highlight = i == selected or hover
        arcade.draw_lrbt_rectangle_filled(
            left, right, bottom, top_, (40, 40, 62, 245) if hover else (25, 25, 40, 240))
        arcade.draw_lrbt_rectangle_outline(
            left, right, bottom, top_, arcade.color.YELLOW if highlight else color,
            4 if highlight else 2)
        clicks.add(left, right, bottom, top_, ("level_choice", i))
        draw_text(f"[{i + 1}]", left + 12, top_ - 28, (150, 150, 150), 13)
        if kind == ABILITY:
            _ability_card(player, choice_id, rect)
        else:
            _perk_card(player, choice_id, rect)

    draw_text("Click a card, press [1-3], or use [A/D] + [ENTER]",
              cx, rects[0][2] - 40, (130, 130, 130), 14, anchor_x="center")


def _perk_card(player: "Player", perk_id: str, rect) -> None:
    left, right, bottom, top = rect
    pdef = PERK_DEFS[perk_id]
    mid = (left + right) / 2
    owned = player.perks.get(perk_id, 0)
    draw_text("PERK", right - 12, top - 28, _DIM, 11, anchor_x="right", bold=True)
    draw_text(pdef.name, mid, top - 72, pdef.color, 20, anchor_x="center", bold=True)
    draw_text(pdef.description, mid, top - 112, _TEXT, 13, anchor_x="center",
              multiline=True, width=int(right - left - 40), align="center")
    if pdef.max_stacks > 1:
        draw_text(f"Stacks: {owned} -> {owned + 1} / {pdef.max_stacks}",
                  mid, bottom + 20, _DIM, 12, anchor_x="center")


def _ability_card(player: "Player", ability_id: str, rect) -> None:
    left, right, bottom, top = rect
    adef = ABILITY_DEFS[ability_id]
    mid = (left + right) / 2
    owned = player.ability(ability_id)
    if owned is None:
        level, slot = 1, len(player.abilities)
        draw_text("NEW ABILITY", right - 12, top - 28, _NEW, 11, anchor_x="right", bold=True)
    else:
        level, slot = owned.level + 1, player.abilities.index(owned)
        draw_text(f"ABILITY  Lv {owned.level} -> {level}", right - 12, top - 28, _DIM, 11,
                  anchor_x="right", bold=True)
    draw_text(adef.name, mid, top - 72, adef.color, 20, anchor_x="center", bold=True)
    kind = adef.kind_label
    if adef.kind == ACTIVE:
        kind += f"  ·  key [{ABILITY_KEY_LABELS[slot]}]"
    draw_text(kind, mid, top - 96, _DIM, 12, anchor_x="center")
    draw_text(adef.describe(level), mid, top - 124, _TEXT, 13, anchor_x="center",
              multiline=True, width=int(right - left - 40), align="center")
    if adef.cooldown > 0:
        cd = f"Cooldown {adef.cooldown_at(level):.1f}s"
        if owned is not None and adef.cooldown_at(level) != adef.cooldown_at(owned.level):
            cd = f"Cooldown {adef.cooldown_at(owned.level):.1f}s -> {adef.cooldown_at(level):.1f}s"
        draw_text(cd, mid, bottom + 20, _DIM, 12, anchor_x="center")
