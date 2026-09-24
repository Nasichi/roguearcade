"""Sword upgrade screen, reached from the death screen.

The sword can only be upgraded after death, with the XP the run left unspent.
The view spends XP from its *owner* (the death screen, which holds
``sword_upgrades`` and ``xp``) and returns to it when closed, so XP left over
stays available until the player leaves the death screen.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import arcade
import arcade.key as keys

from roguearcade import audio
from roguearcade.buttons import ClickMap, draw_button
from roguearcade.constants import BULK_UPGRADE_LEVELS, SCREEN_HEIGHT, SCREEN_WIDTH
from roguearcade.persistence import save_sword
from roguearcade.sword_ui import draw_sword_menu, menu_entries

if TYPE_CHECKING:
    from roguearcade.views import DeathView


class SwordUpgradeView(arcade.View):
    def __init__(self, owner: "DeathView") -> None:
        super().__init__()
        self.owner = owner
        self.selected = 0
        self.clicks = ClickMap()

    def on_show_view(self) -> None:
        arcade.set_background_color((20, 20, 30))

    def on_draw(self) -> None:
        self.clear()
        self.clicks.clear()
        cx = SCREEN_WIDTH / 2
        draw_sword_menu(self.owner.sword_upgrades, self.owner.xp, self.selected,
                        self.clicks, cx, SCREEN_HEIGHT - 120)
        draw_button(self.clicks, cx - 120, cx + 120, 100, 140, "Done  [ESC]", ("close",))

    def buy(self, index: int, levels: int = 1) -> None:
        """Upgrade a sword stat by *levels* levels, or buy a skill rank (menu row *index*)."""
        entries = menu_entries()
        if not 0 <= index < len(entries):
            return
        kind, entry_id = entries[index]
        su = self.owner.sword_upgrades
        if kind == "stat":
            cost = su.stat_upgrade_cost(entry_id, levels)
        elif su.can_buy(entry_id):
            cost = su.next_cost(entry_id)
        else:
            return
        if self.owner.xp < cost:
            return
        self.owner.xp -= cost
        if kind == "stat":
            su.upgrade_stat(entry_id, levels)
        else:
            su.buy_rank(entry_id)
        save_sword(su)

    def close(self) -> None:
        self.window.show_view(self.owner)

    def on_key_press(self, key: int, modifiers: int) -> None:
        n = len(menu_entries())
        if key in (keys.UP, keys.W):
            self.selected = (self.selected - 1) % n
        elif key in (keys.DOWN, keys.S):
            self.selected = (self.selected + 1) % n
        elif key in (keys.RETURN, keys.SPACE):
            # SHIFT+ENTER buys BULK_UPGRADE_LEVELS levels of a stat
            self.buy(self.selected, BULK_UPGRADE_LEVELS if modifiers & keys.MOD_SHIFT else 1)
        elif key in (keys.ESCAPE, keys.BACKSPACE, keys.TAB):
            self.close()

    def on_mouse_motion(self, x: int, y: int, dx: int, dy: int) -> None:
        self.clicks.mouse_x, self.clicks.mouse_y = x, y

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int) -> None:
        if button == arcade.MOUSE_BUTTON_RIGHT:
            self.close()
            return
        action = self.clicks.hit(x, y)
        if button != arcade.MOUSE_BUTTON_LEFT or action is None:
            return
        audio.play("ui_click", 0.5)
        kind, *args = action
        if kind == "sword_buy":
            self.selected = args[0]
            self.buy(*args)
        elif kind == "close":
            self.close()
