"""Sword upgrade menu: stat levels (+1 / +10) and the ranked skill tree.

Pure drawing; ``GameView`` owns the selection and handles input.  Rows and
buttons are registered on the ClickMap as ``("sword_buy", index[, levels])``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Tuple

import arcade

from roguearcade.buttons import ClickMap, draw_button, draw_hover_frame
from roguearcade.constants import BULK_UPGRADE_LEVELS, SCREEN_WIDTH
from roguearcade.items import SWORD_SKILL_DEFS, SWORD_STAT_DEFS
from roguearcade.ui_text import draw_text

if TYPE_CHECKING:
    from roguearcade.player import Player

_GOOD = (80, 220, 80)
_DIM = (160, 160, 160)
_FAINT = (110, 110, 125)
ROW_H = 55


def menu_entries() -> List[Tuple[str, str]]:
    """('stat', name) rows, then ('skill', id) rows with each child after its parent."""
    entries = [("stat", name) for name in SWORD_STAT_DEFS]
    roots = [sid for sid, d in SWORD_SKILL_DEFS.items() if d.requires is None]
    for root in roots:
        entries.append(("skill", root))
        entries += [("skill", sid) for sid, d in SWORD_SKILL_DEFS.items()
                    if d.requires == root]
    return entries


def draw_sword_menu(player: "Player", selected: int, clicks: ClickMap,
                    cx: float, top: float) -> None:
    draw_text("SWORD UPGRADES", cx, top, arcade.color.YELLOW, 28, anchor_x="center")
    draw_text(f"Available XP: {player.xp}", cx, top - 35, arcade.color.WHITE, 18,
              anchor_x="center")

    btn_left, btn_right = SCREEN_WIDTH - 420, SCREEN_WIDTH - 160
    for i, (kind, entry_id) in enumerate(menu_entries()):
        y = top - 90 - i * ROW_H
        color = arcade.color.YELLOW if i == selected else arcade.color.WHITE
        # Clicking the row buys it, same as its (first) button
        draw_hover_frame(clicks, 180, btn_left - 160, y - 26, y + 26, ("sword_buy", i))
        if kind == "stat":
            _stat_row(player, entry_id, i, y, color, btn_left, btn_right, clicks)
        else:
            _skill_row(player, entry_id, i, y, color, btn_left, btn_right, clicks)

    draw_button(clicks, cx - 250, cx - 10, 100, 140, "Back  [ESC]", ("sword_back",))
    draw_button(clicks, cx + 10, cx + 250, 100, 140, "Close  [TAB]", ("inv_close",))


def _stat_row(player, stat, i, y, color, btn_left, btn_right, clicks) -> None:
    su = player.sword_upgrades
    defn = SWORD_STAT_DEFS[stat]
    level = su.stat_levels.get(stat, 1)
    draw_text(f"{defn.display_name} (Lv {level})", 200, y, color, 20)
    draw_text(f"Current: {su.stat_value(stat):.0f}  (+{defn.growth:.0f}/lv)",
              200, y - 20, _DIM, 13)
    cost = su.stat_upgrade_cost(stat)
    bulk_cost = su.stat_upgrade_cost(stat, BULK_UPGRADE_LEVELS)
    mid = (btn_left + btn_right) / 2
    draw_button(clicks, btn_left - 140, mid - 75, y - 18, y + 18, f"+1: {cost} XP",
                ("sword_buy", i), enabled=player.xp >= cost, accent=_GOOD)
    draw_button(clicks, mid - 65, btn_right, y - 18, y + 18,
                f"+{BULK_UPGRADE_LEVELS}: {bulk_cost} XP",
                ("sword_buy", i, BULK_UPGRADE_LEVELS),
                enabled=player.xp >= bulk_cost, accent=_GOOD)


def _skill_row(player, sid, i, y, color, btn_left, btn_right, clicks) -> None:
    su = player.sword_upgrades
    sdef = SWORD_SKILL_DEFS[sid]
    rank = su.rank(sid)
    x = 230 if sdef.requires else 200  # children are indented under their parent
    if sdef.requires:
        # Tree connector from the parent row above
        arcade.draw_line(x - 20, y + 30, x - 20, y + 8, _FAINT, 2)
        arcade.draw_line(x - 20, y + 8, x - 8, y + 8, _FAINT, 2)
    draw_text(sdef.name, x, y, color if rank or not su.is_locked(sid) else _FAINT, 20)
    draw_text(f"Rank {rank}/{sdef.max_rank}", x + 260, y + 2, _DIM, 13)
    if su.is_maxed(sid):
        info, label, enabled = sdef.describe(rank), "Maxed", False
    elif su.is_locked(sid):
        parent = SWORD_SKILL_DEFS[sdef.requires].name
        info, label, enabled = sdef.describe(1), f"Requires {parent}", False
    else:
        cost = su.next_cost(sid)
        info = sdef.describe(rank + 1)
        if rank:
            info = f"{sdef.describe(rank)}  ->  next: {info}"
        label, enabled = f"Rank {rank + 1}: {cost} XP", player.xp >= cost
    draw_text(info, x, y - 20, _DIM if not su.is_locked(sid) else _FAINT, 13)
    draw_button(clicks, btn_left - 140, btn_right, y - 18, y + 18, label,
                ("sword_buy", i), enabled=enabled, accent=_GOOD)
