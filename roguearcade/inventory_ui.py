"""Inventory screen, item-swap prompt and loot indicators (screen-space UI).

These functions read game state and draw it.  Buttons are registered on the
given :class:`~roguearcade.buttons.ClickMap` with action tuples; ``GameView``
decides what each action does (keyboard shortcuts map to the same actions).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, List, Optional, Tuple

import arcade

from roguearcade.buttons import ClickMap, draw_button, draw_hover_frame
from roguearcade.comparison import (
    DISPLAY_STATS,
    DOWNGRADE,
    MIXED,
    UPGRADE,
    VERDICT_COLORS,
    VERDICT_LABELS,
    ItemComparison,
    compare_item,
)
from roguearcade.constants import (
    ABILITY_KEY_LABELS,
    BULK_UPGRADE_LEVELS,
    EQUIPMENT_SLOTS,
    PLAYER_MAX_SPEED,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SLOT_LABELS,
    SLOT_SWORD,
    UNIQUE_COLOR,
)
from roguearcade.items import ENCHANTMENT_DEFS, ITEM_SETS, SWORD_SKILL_DEFS, SWORD_STAT_DEFS, Item
from roguearcade.perks import PERK_DEFS
from roguearcade.abilities import ACTIVE
from roguearcade.sprites import item_sprite
from roguearcade.ui_text import draw_text

if TYPE_CHECKING:
    from roguearcade.player import Player


# --- Palette -----------------------------------------------------------------
BG = (14, 14, 22, 240)
PANEL = (26, 26, 40, 235)
PANEL_EDGE = (60, 60, 90)
ROW_SELECTED = (48, 48, 80)
TEXT = (225, 225, 235)
TEXT_DIM = (140, 140, 160)
TEXT_FAINT = (90, 90, 105)
ACCENT = (255, 215, 90)
GOOD = VERDICT_COLORS[UPGRADE]
BAD = VERDICT_COLORS[DOWNGRADE]
CURSE_COLOR = (230, 70, 70)

_STAT_LABELS = dict(DISPLAY_STATS)


def slot_label(slot: str) -> str:
    return SLOT_LABELS.get(slot, slot.capitalize())


def stat_label(stat: str) -> str:
    return _STAT_LABELS.get(stat, stat.replace("_", " ").title())


# --- Drawing helpers -----------------------------------------------------------


def _panel(left: float, right: float, bottom: float, top: float,
           color=PANEL, edge=PANEL_EDGE) -> None:
    arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, color)
    arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, edge, 1)


def _text(text: str, x: float, y: float, color=TEXT, size: float = 13, **kw) -> None:
    draw_text(text, x, y, color, size, **kw)


def _wrapped(text: str, x: float, top: float, width: float, color=TEXT,
             size: float = 13) -> float:
    """Draw word-wrapped text with its top at *top*; returns the height used."""
    label = arcade.Text(text, x, top, color, size, width=int(width), multiline=True,
                        anchor_y="top")
    label.draw()
    return label.content_height


def _heading(text: str, x: float, y: float) -> None:
    _text(text.upper(), x, y, TEXT_DIM, 11, bold=True)


def _arrow(x: float, y: float, up: bool, color, size: float = 6) -> None:
    if up:
        arcade.draw_triangle_filled(x - size, y - size / 2, x + size, y - size / 2,
                                    x, y + size, color)
    else:
        arcade.draw_triangle_filled(x - size, y + size / 2, x + size, y + size / 2,
                                    x, y - size, color)


def _icon(item_slot: str, x: float, y: float, size: float, glow=None) -> None:
    if glow is not None:
        arcade.draw_circle_filled(x, y, size * 0.55, (*glow[:3], 55))
    tex = item_sprite(item_slot)
    if tex is not None:
        arcade.draw_texture_rect(tex, arcade.XYWH(x, y, size, size), pixelated=True)


def item_effect_entries(item: Item) -> List[Tuple[str, Tuple[int, int, int]]]:
    """(text, color) for the item's unique power, enchantment and curse."""
    entries = []
    if item.template.description:
        entries.append((f"Unique: {item.template.description}", UNIQUE_COLOR))
    if item.enchantment:
        edef = ENCHANTMENT_DEFS[item.enchantment]
        entries.append((f"{edef.name}: {edef.description}", edef.color))
    if item.cursed and item.curse_penalty:
        entries.append((f"Curse ({item.curse_penalty.name}): {item.curse_text}", CURSE_COLOR))
    return entries


def _fmt(value: float) -> str:
    return f"{value:.1f}" if abs(value - round(value)) > 0.05 else f"{value:.0f}"


def _signed(value: float) -> str:
    return ("+" if value > 0 else "") + _fmt(value)


# --- Inventory screen ------------------------------------------------------------


def draw_inventory(player: "Player", selected: int, clicks: ClickMap) -> None:
    """Full-screen inventory: slot list, item details, character sheet."""
    W, H = SCREEN_WIDTH, SCREEN_HEIGHT
    arcade.draw_lrbt_rectangle_filled(0, W, 0, H, (0, 0, 0, 200))
    _panel(40, W - 40, 40, H - 40, BG)
    clicks.add_modal()

    _text("INVENTORY", 80, H - 95, ACCENT, 26, bold=True)
    _text(f"XP {player.xp}", W - 80, H - 95, ACCENT, 18, anchor_x="right")
    _text(f"Level {player.level}", W - 80, H - 118, (140, 220, 255), 13, anchor_x="right")

    top, bottom = H - 135, 110
    slot = EQUIPMENT_SLOTS[selected]
    _draw_slot_list(player, selected, 70, 640, bottom, top, clicks)
    _draw_details(player, slot, 670, 1190, bottom, top, clicks)
    _draw_character(player, 1220, W - 70, bottom, top)

    _text("Click an item to upgrade it  ·  [W/S] + [ENTER] also work  ·  "
          f"[SHIFT+ENTER] upgrades {BULK_UPGRADE_LEVELS} levels",
          70, 68, TEXT_DIM, 13)
    draw_button(clicks, W - 230, W - 70, 54, 94, "Close  [TAB]", ("inv_close",))


def _draw_slot_list(player: "Player", selected: int, left: float, right: float,
                    bottom: float, top: float, clicks: ClickMap) -> None:
    _panel(left, right, bottom, top)
    _heading("Equipment", left + 16, top - 24)
    row_h = (top - bottom - 40) / len(EQUIPMENT_SLOTS)
    set_counts = player.equipment.set_piece_counts()
    su = player.sword_upgrades
    for i, slot in enumerate(EQUIPMENT_SLOTS):
        row_top = top - 36 - i * row_h
        row_bottom = row_top - row_h + 4
        mid = (row_top + row_bottom) / 2
        if i == selected:
            arcade.draw_lrbt_rectangle_filled(left + 6, right - 6, row_bottom, row_top, ROW_SELECTED)
            arcade.draw_lrbt_rectangle_filled(left + 6, left + 10, row_bottom, row_top, ACCENT)
        hover = draw_hover_frame(clicks, left + 6, right - 6, row_bottom, row_top,
                                 ("inv_row", i))
        item = player.equipment.get(slot)
        name_x = left + 76
        _text(slot_label(slot), name_x, mid + 6, TEXT_FAINT, 11)
        if slot == SLOT_SWORD:
            _icon("sword", left + 42, mid, 42)
            _text("Sword", name_x, mid - 14, TEXT, 16)
            lv = " ".join(f"{SWORD_STAT_DEFS[s].display_name[0]}{su.stat_levels.get(s, 1)}"
                          for s in SWORD_STAT_DEFS)
            _text("Click to open upgrades" if hover else lv, right - 18, mid - 5,
                  ACCENT if hover else TEXT_DIM, 13, anchor_x="right")
            continue
        if item is None:
            _text("— empty —", name_x, mid - 14, TEXT_FAINT, 15)
            continue
        _icon(item.slot, left + 42, mid, 42, glow=item.rarity_color)
        _text(item.display_name, name_x, mid - 14, item.rarity_color, 15)
        _text(f"Lv {item.level}", right - 18, mid + 4, TEXT, 14, anchor_x="right")
        if hover:
            cost = item.upgrade_cost()
            affordable = player.xp >= cost
            _text(f"Click: upgrade for {cost} XP" if affordable else f"Need {cost} XP",
                  right - 18, mid - 16, GOOD if affordable else BAD, 11, anchor_x="right")
            continue
        tags = []
        if item.set_id in ITEM_SETS:
            sdef = ITEM_SETS[item.set_id]
            tags.append((f"{sdef.name.split()[0]} {set_counts.get(item.set_id, 0)}/{sdef.max_pieces}",
                         sdef.color))
        if item.cursed:
            tags.append(("CURSED", CURSE_COLOR))
        tx = right - 18
        for label, color in reversed(tags):
            _text(label, tx, mid - 16, color, 11, anchor_x="right")
            tx -= len(label) * 7 + 12


def _draw_details(player: "Player", slot: str, left: float, right: float,
                  bottom: float, top: float, clicks: ClickMap) -> None:
    _panel(left, right, bottom, top)
    x, width = left + 20, right - left - 40
    item = player.equipment.get(slot)

    if slot == SLOT_SWORD:
        _draw_sword_details(player, x, width, bottom, top)
        draw_button(clicks, x, right - 20, bottom + 16, bottom + 56,
                    "Open sword upgrades  [ENTER]", ("open_sword",), accent=ACCENT)
        return
    if item is None:
        _heading(slot_label(slot), x, top - 24)
        _wrapped("Nothing equipped. Walk over a matching item to equip it.",
                 x, top - 50, width, TEXT_DIM, 14)
        return

    _icon(item.slot, x + 32, top - 52, 64, glow=item.rarity_color)
    y = top - 26
    y -= _wrapped(item.display_name, x + 80, y, width - 80, item.rarity_color, 20)
    _text(f"{item.rarity_label}  ·  Level {item.level}  ·  {slot_label(slot)}",
          x + 80, y - 20, TEXT_DIM, 12)
    y = min(y - 56, top - 122)

    # Item stats with per-level growth
    _heading("Item stats", x, y)
    y -= 24
    next_level = replace(item, level=item.level + 1)
    for stat in item.template.base_stats:
        value = item.stat(stat)
        growth = next_level.stat(stat) - value
        _text(stat_label(stat), x, y, TEXT, 14)
        _text(f"+{_fmt(value)}", x + 250, y, TEXT, 14, anchor_x="right")
        _text(f"({_signed(growth)} per level)", x + 262, y, TEXT_FAINT, 12)
        y -= 22

    entries = item_effect_entries(item)
    if entries:
        y -= 16
        _heading("Effects", x, y)
        y -= 20
        for text, color in entries:
            y -= _wrapped(text, x, y, width, color, 13) + 6

    if item.set_id in ITEM_SETS:
        sdef = ITEM_SETS[item.set_id]
        count = player.equipment.set_piece_counts().get(item.set_id, 0)
        y -= 22
        _heading(f"{sdef.name}  ({count}/{sdef.max_pieces})", x, y)
        y -= 22
        for tier in sdef.tiers:
            active = count >= tier.pieces
            _text(f"({tier.pieces}) {tier.description}", x, y,
                  GOOD if active else TEXT_FAINT, 13)
            y -= 20

    # Upgrade box
    cost = item.upgrade_cost()
    affordable = player.xp >= cost
    box_top = bottom + 124
    _panel(left + 12, right - 12, bottom + 12, box_top, (20, 20, 32, 240))
    _text(f"Upgrade to Level {item.level + 1}", x, box_top - 28, TEXT, 15, bold=True)
    _text(f"{cost} XP", right - 30, box_top - 28, GOOD if affordable else BAD, 15,
          anchor_x="right")
    gains = compare_item(player, next_level, slot)
    _wrapped(f"Gives {gains.summary()}", x, box_top - 42, width, TEXT_DIM, 12)
    half = (width - 16) / 2
    draw_button(clicks, x, x + half, bottom + 20, bottom + 54,
                "Upgrade  [ENTER]" if affordable else "Not enough XP",
                ("inv_upgrade", slot), enabled=affordable, accent=GOOD)
    # Bulk upgrade: BULK_UPGRADE_LEVELS levels at once, only if all are affordable
    bulk_cost = item.upgrade_cost(BULK_UPGRADE_LEVELS)
    draw_button(clicks, x + half + 16, x + width, bottom + 20, bottom + 54,
                f"+{BULK_UPGRADE_LEVELS} levels: {bulk_cost} XP",
                ("inv_upgrade", slot, BULK_UPGRADE_LEVELS),
                enabled=player.xp >= bulk_cost, accent=GOOD)


def _draw_sword_details(player: "Player", x: float, width: float,
                        bottom: float, top: float) -> None:
    su = player.sword_upgrades
    _icon("sword", x + 32, top - 52, 64)
    _text("Sword", x + 80, top - 46, TEXT, 20)
    _text("Kept after death  ·  upgrades are permanent", x + 80, top - 68, TEXT_DIM, 12)
    y = top - 110
    _heading("Upgrade levels", x, y)
    y -= 24
    for stat, defn in SWORD_STAT_DEFS.items():
        _text(defn.display_name, x, y, TEXT, 14)
        _text(f"Lv {su.stat_levels.get(stat, 1)}", x + 200, y, TEXT_DIM, 14)
        _text(_fmt(su.stat_value(stat)), x + 330, y, TEXT, 14, anchor_x="right")
        y -= 22
    y -= 10
    _heading("Skills", x, y)
    y -= 22
    owned = [(sid, sdef) for sid, sdef in SWORD_SKILL_DEFS.items() if su.rank(sid)]
    if not owned:
        _text("None yet — buy skills in the sword menu", x, y, TEXT_FAINT, 13)
    for sid, sdef in owned:
        rank = su.rank(sid)
        _text(sdef.name, x, y, GOOD, 14)
        _text(f"Rank {rank}/{sdef.max_rank}", x + 330, y, TEXT_DIM, 12, anchor_x="right")
        y -= 18
        y -= _wrapped(sdef.describe(rank), x + 12, y + 14, width - 12, TEXT_DIM, 12) - 10


def _draw_character(player: "Player", left: float, right: float,
                    bottom: float, top: float) -> None:
    _panel(left, right, bottom, top)
    x = left + 18
    y = top - 24
    _heading("Character", x, y)
    y -= 26
    _text("Health", x, y, TEXT, 14)
    _text(f"{player.health:.0f} / {player.max_health:.0f}", right - 18, y, TEXT, 14,
          anchor_x="right")
    y -= 22
    for key, label in DISPLAY_STATS:
        if key == "max_health":
            continue
        value = player.stat_snapshot()[key]
        _text(label, x, y, TEXT, 14)
        if key == "speed" and value >= PLAYER_MAX_SPEED:
            _text("MAX", right - 80, y + 1, ACCENT, 11, anchor_x="right", bold=True)
        _text(_fmt(value), right - 18, y, TEXT, 14, anchor_x="right")
        y -= 22

    tiers = player.equipment.active_set_tiers()
    y -= 12
    _heading("Set bonuses", x, y)
    y -= 22
    if not tiers:
        _text("None active", x, y, TEXT_FAINT, 13)
        y -= 20
    for sid, active in tiers.items():
        _text(ITEM_SETS[sid].name, x, y, ITEM_SETS[sid].color, 13)
        y -= 20
        for tier in active:
            _text(f"  {tier.description}", x, y, GOOD, 12)
            y -= 18

    y -= 12
    _heading("Perks", x, y)
    y -= 22
    if not player.perks:
        _text("None yet — level up to choose", x, y, TEXT_FAINT, 13)
        y -= 20
    for perk_id, stacks in player.perks.items():
        pdef = PERK_DEFS[perk_id]
        _text(pdef.name + (f" x{stacks}" if stacks > 1 else ""), x, y, pdef.color, 13)
        y -= 21

    y -= 12
    _heading("Abilities", x, y)
    y -= 22
    if not player.abilities:
        _text("None yet — level up to learn one", x, y, TEXT_FAINT, 13)
        y -= 20
    for i, owned in enumerate(player.abilities):
        adef = owned.defn
        key = f"[{ABILITY_KEY_LABELS[i]}] " if adef.kind == ACTIVE else ""
        _text(f"{key}{adef.name}  Lv {owned.level}", x, y, adef.color, 13)
        y -= 21

    if player.buffs:
        y -= 12
        _heading("Buffs", x, y)
        y -= 22
        for buff in player.buffs.values():
            _text(f"{buff.defn.name}  {buff.remaining:.0f}s", x, y, buff.defn.color, 13)
            y -= 21


# --- Swap prompt --------------------------------------------------------------------


def draw_swap_prompt(cmp: ItemComparison, can_switch_slot: bool, salvage_xp: int,
                     clicks: ClickMap) -> None:
    """Side-by-side comparison of the equipped and the found item."""
    W, H = SCREEN_WIDTH, SCREEN_HEIGHT
    cx = W / 2
    left, right, bottom, top = cx - 600, cx + 600, H / 2 - 320, H / 2 + 300
    arcade.draw_lrbt_rectangle_filled(0, W, 0, H, (0, 0, 0, 110))
    _panel(left, right, bottom, top, BG)
    clicks.add_modal()

    # Title + verdict badge
    verdict = cmp.verdict
    vcolor = VERDICT_COLORS[verdict]
    _text("ITEM FOUND", left + 30, top - 48, ACCENT, 24, bold=True)
    badge = VERDICT_LABELS[verdict]
    bw = len(badge) * 13 + 30
    arcade.draw_lrbt_rectangle_filled(right - 30 - bw, right - 30, top - 56, top - 22, (*vcolor, 60))
    arcade.draw_lrbt_rectangle_outline(right - 30 - bw, right - 30, top - 56, top - 22, vcolor, 2)
    _text(badge, right - 30 - bw / 2, top - 46, vcolor, 16, anchor_x="center", bold=True)
    if can_switch_slot:
        _text(f"Comparing with {slot_label(cmp.slot)}  —  [C] compare other slot",
              left + 30, top - 76, TEXT_DIM, 13)

    # Item cards
    card_top, card_bottom = top - 92, top - 330
    _item_card(cmp.current, f"EQUIPPED  ({slot_label(cmp.slot)})", left + 24, cx - 12,
               card_bottom, card_top, clicks, ("swap", "leave"), "Click to keep")
    _item_card(cmp.new, "FOUND", cx + 12, right - 24, card_bottom, card_top,
               clicks, ("swap", "equip"), "Click to equip")

    # Character stat changes
    y = card_bottom - 30
    _heading("Changes to your character", left + 30, y)
    y -= 30
    changed = cmp.changed_stats
    if not changed:
        _text("No stat changes", left + 30, y, TEXT_DIM, 14)
        y -= 24
    col = [left + 30, left + 190, left + 330]
    for key, label in changed:
        d = cmp.delta(key)
        color = GOOD if d > 0 else BAD
        _text(label, col[0], y, TEXT, 15)
        _text(f"{_fmt(cmp.before[key])}  ->  {_fmt(cmp.after[key])}", col[1], y, TEXT_DIM, 15)
        _arrow(col[2] + 6, y + 6, d > 0, color)
        _text(_signed(d), col[2] + 18, y, color, 15, bold=True)
        y -= 24

    # Effects gained / lost (right half)
    ex, ey, ew = cx + 30, card_bottom - 60, right - cx - 60
    effect_rows = (
        [(f"+ {line.strip('[]')}", GOOD) for line in cmp.gained]
        + [(f"+ Removes {line.strip('[]')}", GOOD) for line in cmp.drawbacks_removed]
        + [(f"- Loses {line.strip('[]')}", BAD) for line in cmp.lost]
        + [(f"- Adds {line.strip('[]')}", BAD) for line in cmp.drawbacks_added]
    )
    for text, color in effect_rows:
        ey -= _wrapped(text, ex, ey, ew, color, 13) + 6
    if effect_rows:
        _heading("Effects", ex, card_bottom - 30)

    buttons = [("Equip  [Y]", ("swap", "equip"), GOOD),
               ("Leave it  [N]", ("swap", "leave"), None),
               (f"Salvage +{salvage_xp} XP  [X]", ("swap", "salvage"), ACCENT)]
    if can_switch_slot:
        buttons.append(("Other slot  [C]", ("swap", "other_slot"), None))
    bw, gap = 230, 16
    bx = cx - (len(buttons) * bw + (len(buttons) - 1) * gap) / 2
    for label, action, accent in buttons:
        draw_button(clicks, bx, bx + bw, bottom + 18, bottom + 58, label, action,
                    accent=accent)
        bx += bw + gap


def _item_card(item: Optional[Item], title: str, left: float, right: float,
               bottom: float, top: float, clicks: ClickMap, action: tuple,
               caption: str) -> None:
    """An item summary card; clicking it runs *action*."""
    _panel(left, right, bottom, top)
    hover = draw_hover_frame(clicks, left, right, bottom, top, action, border=3)
    x, width = left + 16, right - left - 32
    _heading(title, x, top - 22)
    _text(caption, right - 16, top - 22, ACCENT if hover else TEXT_FAINT, 11,
          anchor_x="right", bold=hover)
    if item is None:
        _text("— empty slot —", x, top - 56, TEXT_FAINT, 16)
        return
    _icon(item.slot, x + 26, top - 64, 52, glow=item.rarity_color)
    y = top - 40
    y -= _wrapped(item.display_name, x + 64, y, width - 64, item.rarity_color, 17)
    _text(f"{item.rarity_label}  ·  Level {item.level}", x + 64, y - 18, TEXT_DIM, 12)
    y = min(y - 34, top - 100)
    stats = "   ".join(f"+{_fmt(item.stat(s))} {stat_label(s)}" for s in item.template.base_stats)
    y -= _wrapped(stats, x, y, width, TEXT, 13) + 8
    for text, color in item_effect_entries(item):
        if y < bottom + 20:
            break
        y -= _wrapped(text, x, y, width, color, 12) + 4


# --- World-space loot indicator --------------------------------------------------------


def draw_drop_indicator(x: float, y: float, verdict: str) -> None:
    """Arrow above an item on the ground: green up = upgrade, red down, yellow = mixed."""
    color = VERDICT_COLORS[verdict]
    if verdict == UPGRADE:
        _arrow(x, y, True, color, 8)
    elif verdict == DOWNGRADE:
        _arrow(x, y, False, color, 8)
    elif verdict == MIXED:
        arcade.draw_polygon_filled([(x, y + 8), (x + 7, y), (x, y - 8), (x - 7, y)], color)
