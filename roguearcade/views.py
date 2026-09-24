"""Game views: Menu, Game, Death screen, and Upgrade overlay."""

from __future__ import annotations

import math
import random
from typing import List, Optional, Tuple

import arcade
import arcade.key as keys

from roguearcade.areas import Beam, Eruption, Explosion, GroundPatch
from roguearcade.biomes import (
    BIOME_DEFS,
    biome_at,
    biome_id_at,
    get_visible_hazards,
    player_hazard,
)
from roguearcade.constants import (
    AUTO_SALVAGE_DOWNGRADES,
    AUTO_SALVAGE_LOWER_RARITY,
    BULK_UPGRADE_LEVELS,
    BLOOD_MOON_DURATION,
    BLOOD_MOON_INTERVAL,
    BLOOD_MOON_SPEED_BOOST,
    BLOOD_MOON_XP_MULT,
    CONSUMABLE_DROP_CHANCE,
    CONSUMABLE_DROP_LIFETIME,
    DIFFICULTY_XP_SCALE,
    EQUIPMENT_SLOTS,
    HAZARD_DAMAGE_TICK,
    ITEM_DROP_CHANCE,
    MAX_ENEMIES,
    PORTAL_RADIUS,
    PORTAL_SPAWN_CHANCE,
    PORTAL_WAVE_SIZE,
    SALVAGE_BASE_XP,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SLOT_COLORS,
    SLOT_LABELS,
    SLOT_SWORD,
    TREASURE_GOBLIN_DROP_COUNT,
    TREASURE_GOBLIN_LIFETIME,
    TREASURE_GOBLIN_SPAWN_CHANCE,
    UNIQUE_DROP_CHANCE_DEN,
    UNIQUE_DROP_CHANCE_PORTAL,
    VISION_EASE,
    VISION_OFF,
    WORLD_RADIUS,
)
from roguearcade.consumables import CONSUMABLE_DEFS, roll_consumable
from roguearcade.perks import ABILITY, PERK_DEFS, roll_level_choices
from roguearcade.buttons import ClickMap, draw_button, draw_hover_frame
from roguearcade.comparison import DOWNGRADE, best_comparison, compare_item
from roguearcade.inventory_ui import (
    draw_drop_indicator,
    draw_inventory,
    draw_swap_prompt,
    slot_label,
)
from roguearcade.sprites import get_sprite, item_sprite
from roguearcade import audio
from roguearcade.ui_text import draw_text
from roguearcade.weather import Weather
from roguearcade.lighting import draw_darkness
from roguearcade.abilities import ABILITY_DEFS
from roguearcade.ability_ui import bar_width, draw_ability_bar
from roguearcade.levelup_ui import draw_level_up
from roguearcade.boss_ui import draw_boss_bar
from roguearcade.forge_ui import draw_forge, forge_items
from roguearcade.landmarks import (
    Landmark,
    LandmarkMap,
    can_raise_rarity,
    forge_rarity_cost,
    forge_reroll_cost,
    raise_rarity,
    reroll_enchantment,
)
from roguearcade.sword_ui import draw_sword_menu, menu_entries as sword_menu_entries
from roguearcade.combat import SwordAttack
from roguearcade.enemies import (
    Enemy,
    Projectile,
    choose_template,
    despawn_far_enemies,
    difficulty_at,
    spawn_enemies,
)
from roguearcade.affixes import roll_affixes
from roguearcade.items import (
    CURSE_CHANCE,
    ENEMY_DROP_TABLE,
    Equipment,
    ITEM_SETS,
    Item,
    RARITY_DEFS,
    SwordUpgrades,
    droppable_template_ids,
    roll_curse,
    roll_enchantment,
    roll_rarity,
    roll_unique,
)
from roguearcade.persistence import load_sword, save_sword
from roguearcade.player import Player


# ======================================================================
# Menu View
# ======================================================================


class _OptionMenuView(arcade.View):
    """A vertical list of option buttons: keyboard (W/S + ENTER) or mouse."""

    options: List[str] = []

    def __init__(self) -> None:
        super().__init__()
        self.selected = 0
        self.clicks = ClickMap()

    def _activate(self, index: int) -> None:
        raise NotImplementedError

    def _draw_options(self, cx: float, top: float, width: float = 320,
                      height: float = 54, gap: float = 16) -> None:
        self.clicks.clear()
        for i, label in enumerate(self.options):
            t = top - i * (height + gap)
            draw_button(self.clicks, cx - width / 2, cx + width / 2, t - height, t, label,
                        ("option", i), size=22,
                        accent=arcade.color.YELLOW[:3] if i == self.selected else None)

    def on_key_press(self, key: int, modifiers: int) -> None:
        if key in (keys.UP, keys.W):
            self.selected = (self.selected - 1) % len(self.options)
        elif key in (keys.DOWN, keys.S):
            self.selected = (self.selected + 1) % len(self.options)
        elif key in (keys.RETURN, keys.SPACE):
            self._activate(self.selected)

    def on_mouse_motion(self, x: int, y: int, dx: int, dy: int) -> None:
        self.clicks.mouse_x, self.clicks.mouse_y = x, y
        action = self.clicks.hit(x, y)
        if action is not None:
            self.selected = action[1]

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int) -> None:
        action = self.clicks.hit(x, y)
        if button == arcade.MOUSE_BUTTON_LEFT and action is not None:
            self._activate(action[1])


class MenuView(_OptionMenuView):
    options = ["Start Game", "Quit"]

    def on_show_view(self) -> None:
        arcade.set_background_color((20, 20, 30))

    def on_draw(self) -> None:
        self.clear()
        cx = SCREEN_WIDTH / 2
        cy = SCREEN_HEIGHT / 2

        draw_text(
            "ROGUEARCADE",
            cx,
            cy + 120,
            arcade.color.WHITE,
            48,
            anchor_x="center",
            anchor_y="center",
            font_name="Kenney Future",
        )
        self._draw_options(cx, cy + 30)
        draw_text(
            "Click an option, or use UP/DOWN and ENTER",
            cx,
            60,
            (150, 150, 150),
            16,
            anchor_x="center",
        )

    def _activate(self, index: int) -> None:
        if index == 0:
            self.window.show_view(GameView())
        else:
            arcade.exit()


# ======================================================================
# Death View
# ======================================================================


class DeathView(_OptionMenuView):
    options = ["Restart", "Main Menu", "Quit"]

    def __init__(self, xp_earned: int, enemies_killed: int) -> None:
        super().__init__()
        self.xp_earned = xp_earned
        self.enemies_killed = enemies_killed

    def on_show_view(self) -> None:
        arcade.set_background_color((40, 10, 10))

    def on_draw(self) -> None:
        self.clear()
        cx = SCREEN_WIDTH / 2
        cy = SCREEN_HEIGHT / 2

        draw_text(
            "YOU DIED",
            cx,
            cy + 140,
            (220, 40, 40),
            52,
            anchor_x="center",
            anchor_y="center",
        )

        draw_text(
            f"Enemies killed: {self.enemies_killed}    XP earned: {self.xp_earned}",
            cx,
            cy + 70,
            arcade.color.WHITE,
            20,
            anchor_x="center",
            anchor_y="center",
        )
        self._draw_options(cx, cy + 20)

    def _activate(self, index: int) -> None:
        if index == 0:
            self.window.show_view(GameView())
        elif index == 1:
            self.window.show_view(MenuView())
        else:
            arcade.exit()


# ======================================================================
# Game View
# ======================================================================


def _in_view(view: tuple, x: float, y: float, margin: float) -> bool:
    """True if a circle of radius *margin* at (x, y) overlaps the view bounds."""
    left, right, bottom, top = view
    return left - margin < x < right + margin and bottom - margin < y < top + margin


class GameView(arcade.View):
    def __init__(self) -> None:
        super().__init__()

        # Camera
        self.camera: Optional[arcade.camera.Camera2D] = None
        self.gui_camera: Optional[arcade.camera.Camera2D] = None

        # Equipment — load persistent sword upgrades
        self.equipment = Equipment()
        self.sword_upgrades = load_sword()
        # Keep a dummy sword Item in the equipment so slot checks still work
        self.equipment.equip(Item(template_id="basic_sword", level=1))

        # Player
        self.player = Player(self.equipment, self.sword_upgrades)

        # Enemies & projectiles
        self.enemies: List[Enemy] = []
        self.projectiles: List[Projectile] = []
        # Temporary allies (e.g. raised by the Crown of the Lich)
        self.allies: List[Enemy] = []
        # Area effects: damaging ground patches, and short-lived visuals
        # (explosions, beams) that only need update/draw/alive
        self.ground_patches: List[GroundPatch] = []
        self.fx: list = []
        self.patch_damage_timer: float = 0.0

        # Item and consumable drops on ground
        self.item_drops: List[_ItemDrop] = []
        self.consumable_drops: List[_ConsumableDrop] = []

        # Stats
        self.enemies_killed = 0
        self.total_xp_earned = 0

        # Spawn timer
        self.spawn_timer = 0.0

        # Upgrade menu state
        self.upgrade_open = False
        self.upgrade_selected = 0
        # Sword sub-menu state
        self.sword_submenu_open = False
        self.sword_submenu_selected = 0

        # Level-up cards (overlay is open while level_choices is non-empty):
        # (PERK, perk id) or (ABILITY, ability id), see perks.roll_level_choices
        self.pending_level_ups = 0
        self.level_choices: List[Tuple[str, str]] = []
        self.level_selected = 0

        # Item swap prompt state (swap_slot: which equipment slot to replace)
        self.pending_swap: Optional[_ItemDrop] = None
        self.swap_slot: str = ""

        # Mouse state (for continuous attacking)
        self.mouse_held = False
        # Clickable UI regions of the last drawn frame
        self.clicks = ClickMap()

        # Mouse world position (for aiming)
        self.mouse_world_x = 0.0
        self.mouse_world_y = 0.0

        # Biome / world systems.  Landmarks are procedural: a new map every run.
        self.landmarks = LandmarkMap(random.randrange(2**31))
        self.landmark_inside: Optional[Landmark] = None  # landmark the player stands on
        self.hazard_damage_timer: float = 0.0
        # Landmark waves (dens, cursed chests): on_cleared runs when all are gone
        self.active_wave: Optional[Landmark] = None
        self.wave_remaining: int = 0
        # Forge overlay (open while forge is set)
        self.forge: Optional[Landmark] = None
        self.forge_selected = 0
        # Notification text (e.g., "Healed at shrine!")
        self.notification_text: str = ""
        self.notification_timer: float = 0.0

        # World events
        # Blood moon
        self.blood_moon_timer: float = BLOOD_MOON_INTERVAL
        self.blood_moon_active: bool = False
        self.blood_moon_remaining: float = 0.0

        # Treasure goblin (spawned via chance in spawn cycle)
        self.treasure_goblin: Optional[Enemy] = None

        # Storms of the current biome, eruption warnings, and the sight radius
        # in dark areas (eased toward the target; None = no darkness)
        self.weather = Weather()
        self.eruptions: List[Eruption] = []
        self.vision: Optional[float] = None

        # Biome bosses: one per biome per run (see BiomeDef.boss)
        self.bosses_spawned: set = set()
        self.active_boss: Optional[Enemy] = None
        # Enemies summoned during the enemy update, added after the loop
        self.pending_spawns: List[Enemy] = []

        # Portal event
        self.portal: Optional[_Portal] = None
        self.portal_cooldown: float = 120.0  # wait before first portal
        self.portal_enemies_remaining: int = 0

    def on_show_view(self) -> None:
        arcade.set_background_color((30, 30, 40))
        self.camera = arcade.camera.Camera2D()
        self.gui_camera = arcade.camera.Camera2D()

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------

    def on_key_press(self, key: int, modifiers: int) -> None:
        # Perk choice takes priority (it only opens when no other overlay is up)
        if self.level_choices:
            self._handle_level_up_input(key)
            return

        # Item swap prompt
        if self.pending_swap is not None:
            self._handle_swap_input(key)
            return

        if self.forge is not None:
            self._handle_forge_input(key)
            return

        if key == keys.TAB:
            self._toggle_inventory()
            return

        if self.upgrade_open:
            self._handle_upgrade_input(key, modifiers)
            return

        if key in _HOTBAR_KEYS:
            self._use_hotbar(_HOTBAR_KEYS.index(key))
        elif key in _ABILITY_KEYS:
            self.player.cast_ability(_ABILITY_KEYS.index(key), self.mouse_world_x,
                                     self.mouse_world_y, self.enemies)
        elif key == keys.W:
            self.player.move_up = True
        elif key == keys.S:
            self.player.move_down = True
        elif key == keys.A:
            self.player.move_left = True
        elif key == keys.D:
            self.player.move_right = True

    def on_key_release(self, key: int, modifiers: int) -> None:
        if key == keys.W:
            self.player.move_up = False
        elif key == keys.S:
            self.player.move_down = False
        elif key == keys.A:
            self.player.move_left = False
        elif key == keys.D:
            self.player.move_right = False

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int) -> None:
        # UI buttons first: a click on a button never swings the sword
        if button == arcade.MOUSE_BUTTON_LEFT:
            action = self.clicks.hit(x, y)
            if action is not None:
                self._on_click(action)
                return
        if self.level_choices:
            return
        if button == arcade.MOUSE_BUTTON_RIGHT:
            if self.pending_swap is not None:
                # Decline swap
                self.pending_swap.declined = True
                self.pending_swap = None
                return
            if self.upgrade_open:
                if self.sword_submenu_open:
                    self.sword_submenu_open = False
                else:
                    self.upgrade_open = False
                return
        if self.upgrade_open or self.pending_swap is not None or self.forge is not None:
            return
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.mouse_held = True
            self.player.start_attack(self.mouse_world_x, self.mouse_world_y)

    def on_mouse_release(self, x: int, y: int, button: int, modifiers: int) -> None:
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.mouse_held = False

    def on_mouse_motion(self, x: int, y: int, dx: int, dy: int) -> None:
        self.clicks.mouse_x, self.clicks.mouse_y = x, y
        if self.camera is not None:
            # Convert screen coords to world coords
            # camera.position is the center of the view
            self.mouse_world_x = x + self.camera.position.x - SCREEN_WIDTH / 2
            self.mouse_world_y = y + self.camera.position.y - SCREEN_HEIGHT / 2

    # ------------------------------------------------------------------
    # Upgrade menu input
    # ------------------------------------------------------------------

    def _sword_submenu_entries(self):
        """('stat', name) and ('skill', id) rows of the sword menu, in display order."""
        return sword_menu_entries()

    def _handle_upgrade_input(self, key: int, modifiers: int = 0) -> None:
        # ENTER buys one level, SHIFT+ENTER buys BULK_UPGRADE_LEVELS
        levels = BULK_UPGRADE_LEVELS if modifiers & keys.MOD_SHIFT else 1
        if self.sword_submenu_open:
            self._handle_sword_submenu_input(key, levels)
            return

        # Inventory: one row per equipment slot (sword row opens the sword menu)
        total = len(EQUIPMENT_SLOTS)
        if key in (keys.UP, keys.W):
            self.upgrade_selected = (self.upgrade_selected - 1) % total
        elif key in (keys.DOWN, keys.S):
            self.upgrade_selected = (self.upgrade_selected + 1) % total
        elif key in (keys.RETURN, keys.SPACE):
            slot = EQUIPMENT_SLOTS[self.upgrade_selected]
            if slot == SLOT_SWORD:
                self._open_sword_menu()
            else:
                self._upgrade_item(slot, levels)

    def _handle_sword_submenu_input(self, key: int, levels: int = 1) -> None:
        entries = self._sword_submenu_entries()
        if not entries:
            return

        if key in (keys.UP, keys.W):
            self.sword_submenu_selected = (
                (self.sword_submenu_selected - 1) % len(entries)
            )
        elif key in (keys.DOWN, keys.S):
            self.sword_submenu_selected = (
                (self.sword_submenu_selected + 1) % len(entries)
            )
        elif key in (keys.ESCAPE, keys.BACKSPACE):
            self.sword_submenu_open = False
        elif key in (keys.RETURN, keys.SPACE):
            self._buy_sword_entry(self.sword_submenu_selected, levels)

    def _handle_forge_input(self, key: int) -> None:
        n = len(forge_items(self.player))
        if key in (keys.ESCAPE, keys.BACKSPACE):
            self.forge = None
        elif n and key in (keys.UP, keys.W):
            self.forge_selected = (self.forge_selected - 1) % n
        elif n and key in (keys.DOWN, keys.S):
            self.forge_selected = (self.forge_selected + 1) % n
        elif key == keys.KEY_1:
            self._forge_action("raise", self.forge_selected)
        elif key == keys.KEY_2:
            self._forge_action("reroll", self.forge_selected)

    def _forge_action(self, action: str, index: int) -> None:
        """Raise the rarity of / reroll the enchantment of forge item *index*."""
        items = forge_items(self.player)
        if self.forge is None or not 0 <= index < len(items):
            return
        _, item = items[index]
        difficulty = self.forge.difficulty
        if action == "raise":
            if not can_raise_rarity(item):
                return
            cost = forge_rarity_cost(item, difficulty)
        else:
            cost = forge_reroll_cost(item, difficulty)
        if self.player.xp < cost:
            return
        self.player.xp -= cost
        if action == "raise":
            raise_rarity(item)
            self.notify(f"Forge: {item.name} is now {item.rarity_label}!")
        else:
            reroll_enchantment(item)
            self.notify(f"Forge: {item.name} is now {item.display_name}")
        audio.play("forge")
        self.forge.used = True
        self.forge = None

    def _handle_swap_input(self, key: int) -> None:
        """Handle input for the item swap prompt."""
        choice = {keys.Y: "equip", keys.N: "leave", keys.ESCAPE: "leave",
                  keys.X: "salvage", keys.C: "other_slot"}.get(key)
        if choice:
            self._swap_choice(choice)

    # ------------------------------------------------------------------
    # UI actions (shared by keyboard shortcuts and mouse buttons)
    # ------------------------------------------------------------------

    def _on_click(self, action: tuple) -> None:
        """Run the action of a clicked button (see buttons.ClickMap)."""
        kind, *args = action
        audio.play("ui_click", 0.5)
        if kind == "toggle_inventory":
            self._toggle_inventory()
        elif kind == "use_hotbar":
            self._use_hotbar(*args)
        elif kind == "inv_row":
            # Clicking an item upgrades it; the sword row opens the sword menu
            self.upgrade_selected = args[0]
            slot = EQUIPMENT_SLOTS[args[0]]
            if slot == SLOT_SWORD:
                self._open_sword_menu()
            else:
                self._upgrade_item(slot)
        elif kind == "inv_upgrade":
            self._upgrade_item(*args)
        elif kind == "inv_close":
            self.upgrade_open = False
            self.sword_submenu_open = False
        elif kind == "open_sword":
            self._open_sword_menu()
        elif kind == "sword_buy":
            self.sword_submenu_selected = args[0]
            self._buy_sword_entry(*args)
        elif kind == "sword_back":
            self.sword_submenu_open = False
        elif kind == "swap" and self.pending_swap is not None:
            self._swap_choice(*args)
        elif kind == "level_choice" and self.level_choices:
            self._pick_level_choice(*args)
        elif kind == "forge_select":
            self.forge_selected = args[0]
        elif kind == "forge" and self.forge is not None:
            self._forge_action(*args)
        elif kind == "forge_close":
            self.forge = None

    def _toggle_inventory(self) -> None:
        self.upgrade_open = not self.upgrade_open
        self.sword_submenu_open = False

    def _open_sword_menu(self) -> None:
        self.sword_submenu_open = True
        self.sword_submenu_selected = 0

    def _upgrade_item(self, slot: str, levels: int = 1) -> None:
        """Buy *levels* item levels at once, if the XP covers all of them."""
        item = self.equipment.get(slot)
        if item is None:
            return
        cost = item.upgrade_cost(levels)
        if self.player.xp >= cost:
            self.player.xp -= cost
            item.level_up(levels)

    def _buy_sword_entry(self, index: int, levels: int = 1) -> None:
        """Upgrade a sword stat by *levels* levels, or buy a skill (entry of the sword menu)."""
        entries = self._sword_submenu_entries()
        if not 0 <= index < len(entries):
            return
        kind, entry_id = entries[index]
        su = self.sword_upgrades
        if kind == "stat":
            cost = su.stat_upgrade_cost(entry_id, levels)
            if self.player.xp >= cost:
                self.player.xp -= cost
                su.upgrade_stat(entry_id, levels)
                save_sword(su)
        elif kind == "skill" and su.can_buy(entry_id):
            cost = su.next_cost(entry_id)
            if self.player.xp >= cost:
                self.player.xp -= cost
                su.buy_rank(entry_id)
                save_sword(su)

    def _swap_choice(self, choice: str) -> None:
        """equip / leave / salvage the pending item, or compare another slot."""
        drop = self.pending_swap
        if choice == "equip":
            self.equipment.equip(drop.item, self.swap_slot)
            audio.play("equip")
            drop.picked_up = True
            self.pending_swap = None
        elif choice == "leave":
            drop.declined = True
            self.pending_swap = None
        elif choice == "salvage":
            self.pending_swap = None
            self._salvage(drop)
        elif choice == "other_slot":
            # Cycle which slot to compare/replace (e.g. Ring 1 / Ring 2)
            slots = self.equipment.slots_for(drop.item)
            self.swap_slot = slots[(slots.index(self.swap_slot) + 1) % len(slots)]

    # ------------------------------------------------------------------
    # XP, leveling and perks
    # ------------------------------------------------------------------

    def gain_xp(self, amount: int) -> None:
        """Grant spendable XP; it also counts toward the in-run level.

        Level XP is normalized by the distance XP multiplier, so level-up
        pacing doesn't speed up deeper in the world.
        """
        self.player.xp += amount
        self.total_xp_earned += amount
        diff = difficulty_at(self.player.x, self.player.y)
        level_xp = amount / DIFFICULTY_XP_SCALE ** diff
        self.pending_level_ups += self.player.add_level_xp(level_xp)

    def _open_level_up(self) -> None:
        self.level_choices = roll_level_choices(self.player)
        self.level_selected = 0
        if self.level_choices:
            audio.play("level_up")
        if not self.level_choices:
            self.pending_level_ups = 0  # every perk and ability is maxed

    def _pick_level_choice(self, index: int) -> None:
        if not 0 <= index < len(self.level_choices):
            return
        kind, choice_id = self.level_choices[index]
        if kind == ABILITY:
            is_new = self.player.ability(choice_id) is None
            self.player.learn_ability(choice_id)
            name = ABILITY_DEFS[choice_id].name
            if is_new:
                self.notify(f"Ability learned: {name}")
            else:
                level = self.player.ability(choice_id).level
                self.notify(f"{name} reached level {level}")
        else:
            self.player.add_perk(choice_id)
            self.notify(f"Perk gained: {PERK_DEFS[choice_id].name}")
        self.pending_level_ups -= 1
        self.level_choices = []
        if self.pending_level_ups > 0:
            self._open_level_up()

    def _handle_level_up_input(self, key: int) -> None:
        n = len(self.level_choices)
        if key in _HOTBAR_KEYS[:n]:
            self._pick_level_choice(_HOTBAR_KEYS.index(key))
        elif key in (keys.LEFT, keys.A):
            self.level_selected = (self.level_selected - 1) % n
        elif key in (keys.RIGHT, keys.D):
            self.level_selected = (self.level_selected + 1) % n
        elif key in (keys.RETURN, keys.SPACE):
            self._pick_level_choice(self.level_selected)

    def _should_auto_salvage(self, item: Item) -> bool:
        """True if picking up *item* should salvage it without asking.

        Only when every slot it fits is taken, and either:

        * it is of lower rarity than the item in every one of those slots
          (rarer items scale far better with level; uniques are exempt), or
        * it is strictly worse than the gear there (a DOWNGRADE) and not rarer
          than any of it (a rarer item may still be worth leveling up).
        """
        equipped = [self.equipment.slots[s] for s in self.equipment.slots_for(item)]
        if any(cur is None for cur in equipped):
            return False
        if (AUTO_SALVAGE_LOWER_RARITY and not item.is_unique
                and all(item.rarity_rank < cur.rarity_rank for cur in equipped)):
            return True
        if not AUTO_SALVAGE_DOWNGRADES:
            return False
        if any(item.rarity_rank > cur.rarity_rank for cur in equipped):
            return False
        return best_comparison(self.player, item).verdict == DOWNGRADE

    def _salvage(self, drop: "_ItemDrop", auto: bool = False) -> None:
        """Turn a ground item into XP."""
        xp = self._salvage_value(drop.item)
        self.gain_xp(xp)
        audio.play("pickup")
        drop.picked_up = True
        verb = "Auto-salvaged" if auto else "Salvaged"
        self.notify(f"{verb} {drop.item.display_name}: +{xp} XP")

    def _salvage_value(self, item: Item) -> int:
        """XP for salvaging *item*: level x rarity, scaled like enemy XP by distance."""
        diff = difficulty_at(self.player.x, self.player.y)
        value = (SALVAGE_BASE_XP * item.level * item.rarity_def.stat_multiplier
                 * DIFFICULTY_XP_SCALE ** diff)
        return max(1, int(value))

    def _use_hotbar(self, index: int) -> None:
        used = self.player.use_hotbar(index)
        if used is not None:
            self.notify(f"Used {CONSUMABLE_DEFS[used].name}")

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def on_update(self, delta_time: float) -> None:
        if (self.upgrade_open or self.pending_swap is not None or self.level_choices
                or self.forge is not None):
            return  # pause while a menu, prompt, level-up choice or the forge is open

        dt = delta_time

        # Continuous attack while mouse is held
        if self.mouse_held:
            self.player.start_attack(self.mouse_world_x, self.mouse_world_y)

        # Terrain (hazard slow, ice, pull), storms and enemy auras (Frost Aura elites)
        found = player_hazard(self.player.x, self.player.y)
        hazard = found[2] if found is not None else None
        px, py = self.player.x, self.player.y
        self.player.speed_multiplier = hazard.speed_multiplier if hazard else 1.0
        self.player.speed_multiplier *= self.weather.player_speed_mult()
        self.player.speed_multiplier *= min(
            (e.player_speed_mult_at(px, py) for e in self.enemies if e.is_elite),
            default=1.0,
        )
        self.player.slippery = hazard is not None and hazard.slippery
        if hazard is not None and hazard.pull > 0:
            # Void rift: drag the player toward its center
            hx, hy = found[0] - px, found[1] - py
            d = math.hypot(hx, hy)
            if d > 1:
                step = min(d, hazard.pull * dt)
                self.player.x += hx / d * step
                self.player.y += hy / d * step
            if self.hazard_damage_timer <= 0:
                audio.play("rift", 0.6)

        self.player.update(dt)

        # Keep the player inside the round world
        dist = math.hypot(self.player.x, self.player.y)
        if dist > WORLD_RADIUS:
            self.player.x *= WORLD_RADIUS / dist
            self.player.y *= WORLD_RADIUS / dist

        # Hazard damage (periodic ticks)
        if hazard is not None:
            self.hazard_damage_timer -= dt
            if self.hazard_damage_timer <= 0:
                self.player.take_hazard_damage(hazard.damage_per_second * HAZARD_DAMAGE_TICK)
                self.hazard_damage_timer = HAZARD_DAMAGE_TICK
        else:
            self.hazard_damage_timer = 0.0

        # Landmark interactions
        self._check_landmarks()

        # Notification timer
        if self.notification_timer > 0:
            self.notification_timer -= dt

        # --- World events ---
        self._update_blood_moon(dt)
        self._update_portal(dt)
        self._update_bosses()
        px, py = self.player.x, self.player.y
        self.weather.update(dt, biome_id_at(px, py), biome_at(px, py), px, py,
                            difficulty_at(px, py), self._add_world_object)
        self._update_vision(dt)

        # Spawn / despawn enemies (biome-aware)
        current_biome = biome_at(self.player.x, self.player.y)
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            spawn_enemies(self.enemies, self.player.x, self.player.y, current_biome)
            # During blood moon, spawn an extra batch
            if self.blood_moon_active:
                spawn_enemies(self.enemies, self.player.x, self.player.y, current_biome)
            # Chance to spawn treasure goblin
            if (self.treasure_goblin is None
                    and random.random() < TREASURE_GOBLIN_SPAWN_CHANCE):
                self._spawn_treasure_goblin()
            # Chance to spawn portal
            if (self.portal is None and self.portal_cooldown <= 0
                    and self.active_wave is None
                    and random.random() < PORTAL_SPAWN_CHANCE):
                self._spawn_portal()
            despawn_far_enemies(self.enemies, self.player.x, self.player.y)
            self.spawn_timer = 0.5

        # Update enemies (with blood moon speed boost)
        speed_mult = BLOOD_MOON_SPEED_BOOST if self.blood_moon_active else 1.0
        for enemy in self.enemies:
            # Temporarily boost speed during blood moon
            original_speed = enemy.speed
            enemy.speed *= speed_mult
            emitted = enemy.update(dt, self.player.x, self.player.y)
            enemy.speed = original_speed
            for obj in emitted:
                self._add_world_object(obj)

            # Melee hit on player (on_damaged effects such as thorns fire inside)
            if enemy.can_melee(self.player.x, self.player.y, self.player.radius):
                dmg_taken = self.player.take_damage(enemy.damage, attacker=enemy)
                self._enemy_hit_player(enemy, dmg_taken)

        # Enemies summoned this frame (boss minions) join after the loop
        self.enemies.extend(self.pending_spawns)
        self.pending_spawns = []

        # Allies fight nearby enemies
        self._update_allies(dt)

        # Ability cooldowns, auto-casting passives, orbiting blades and auras
        self.player.update_abilities(dt, self.enemies)

        # Sword hits on enemies
        self._resolve_sword_hits()

        # Update projectiles
        for proj in self.projectiles:
            proj.update(dt)
            if not proj.hostile:
                self._resolve_player_shot(proj)
                continue
            # Hit player?
            dist = math.hypot(proj.x - self.player.x, proj.y - self.player.y)
            if dist < self.player.radius + proj.radius:
                dmg_taken = self.player.take_damage(proj.damage)
                proj.alive = False
                if proj.owner is not None:
                    self._enemy_hit_player(proj.owner, dmg_taken)

        self.projectiles = [p for p in self.projectiles if p.alive]

        # Area effects: explosions (visual only after impact) and ground patches
        self._update_area_effects(dt)

        # Remove dead enemies, grant XP, drop items, spawn split children.
        # Enemies that left without being killed (escaped, self-destructed)
        # give no reward but still count toward den / portal waves.
        alive_enemies = []
        spawned: List[Enemy] = []
        xp_mult = BLOOD_MOON_XP_MULT if self.blood_moon_active else 1.0
        for enemy in self.enemies:
            if enemy.alive:
                alive_enemies.append(enemy)
                continue
            is_goblin = enemy.template_id == "treasure_goblin"
            if enemy.killed:
                self.player.on_kill(enemy, self.enemies)
                audio.play("kill", 0.6)
                for affix in enemy.affixes:
                    if affix.death_explosion is not None:  # Volatile elites
                        radius, mult = affix.death_explosion
                        self._add_world_object(Explosion(
                            enemy.x, enemy.y, radius, enemy.damage * mult,
                            color=affix.color, hurts_enemies=False))
                for item in self.equipment.register_kill():
                    self.notify(
                        f"The curse on {item.name} lifted! It is now {item.display_name}"
                    )
                self._try_drop_consumable(enemy)
                self.gain_xp(int(enemy.xp_reward * xp_mult))
                self.enemies_killed += 1
                # Treasure goblin killed — drops a shower of items
                if is_goblin:
                    self._drop_treasure_goblin_loot(enemy)
                elif enemy.template.boss:
                    self._boss_defeated(enemy)
                else:
                    self._try_drop_item(enemy, guaranteed=enemy.is_elite)
                spawned.extend(enemy.split_children())
            elif is_goblin:
                self.notify("The Treasure Goblin escaped!")
            if is_goblin:
                self.treasure_goblin = None
            # Track den wave
            if self.active_wave is not None and enemy.is_wave_spawn:
                self.wave_remaining -= 1
                if self.wave_remaining <= 0:
                    self._complete_wave()
            # Track portal wave
            if self.portal is not None and enemy.is_portal_spawn:
                self.portal_enemies_remaining -= 1
                if self.portal_enemies_remaining <= 0:
                    self._complete_portal()
        # Check if treasure goblin despawned (lifetime expired)
        if (self.treasure_goblin is not None
                and not self.treasure_goblin.alive):
            self.treasure_goblin = None
        self.enemies = alive_enemies + spawned

        # World objects created by player effects (bombs, trails, allies, sparks)
        for obj in self.player.take_outbox():
            self._add_world_object(obj)

        # Consumable drops: expire, pick up into the hotbar
        reach = self.player.radius + self.player.pickup_radius
        for cdrop in self.consumable_drops:
            cdrop.lifetime -= dt
            if math.hypot(cdrop.x - self.player.x, cdrop.y - self.player.y) < reach:
                if self.player.add_consumable(cdrop.consumable_id):
                    audio.play("pickup")
                    cdrop.lifetime = 0
        self.consumable_drops = [c for c in self.consumable_drops if c.lifetime > 0]

        # Pick up item drops
        for drop in self.item_drops:
            if drop.picked_up or drop.declined:
                continue
            dist = math.hypot(drop.x - self.player.x, drop.y - self.player.y)
            if dist < reach:
                free_slot = self.equipment.free_slot_for(drop.item)
                if free_slot is not None:
                    # Empty slot — auto-equip and show what it changed
                    cmp = compare_item(self.player, drop.item, free_slot)
                    self.equipment.equip(drop.item, free_slot)
                    drop.picked_up = True
                    audio.play("equip")
                    self._show_item_equipped_notification(drop.item, cmp)
                elif self._should_auto_salvage(drop.item):
                    self._salvage(drop, auto=True)
                else:
                    # All compatible slots occupied — show swap prompt
                    self.pending_swap = drop
                    self.swap_slot = self.equipment.slots_for(drop.item)[0]
                    break
        self.item_drops = [d for d in self.item_drops if not d.picked_up]

        # Offer level-up cards once no other overlay is open
        if self.pending_level_ups > 0 and self.pending_swap is None and self.forge is None:
            self._open_level_up()

        # Check death
        if self.player.health <= 0:
            self._on_death()

        # Update background color to match biome
        arcade.set_background_color(current_biome.bg_color)

        # Camera follow
        if self.camera is not None:
            self.camera.position = (self.player.x, self.player.y)

    def _enemy_hit_player(self, enemy: Enemy, damage: float) -> None:
        """*enemy* (or its shot) hurt the player: affix lifesteal, on-hit debuffs (chill)."""
        enemy.on_damaged_player(damage)
        debuff = enemy.template.on_hit_buff
        if debuff is not None and damage > 0:
            self.player.add_buff(*debuff)

    def _add_world_object(self, obj: object) -> None:
        """Add an object produced by an enemy or a player effect to the world."""
        if isinstance(obj, Projectile):
            self.projectiles.append(obj)
        elif isinstance(obj, Explosion):
            # Explosions deal their damage once, when added
            if obj.hurts_player and obj.covers(self.player.x, self.player.y, self.player.radius):
                self.player.take_damage(obj.damage)
            if obj.hurts_enemies:
                for enemy in self.enemies:
                    if (enemy.alive and not enemy.untargetable
                            and obj.covers(enemy.x, enemy.y, enemy.radius)):
                        enemy.take_damage(obj.damage)
                        if obj.status is not None:
                            enemy.apply_status(*obj.status)
            if obj.radius >= 90 and obj.damage > 0:
                audio.play("explosion", 0.8)
            self.fx.append(obj)
        elif isinstance(obj, GroundPatch):
            self.ground_patches.append(obj)
        elif isinstance(obj, Eruption):
            self.eruptions.append(obj)
        elif isinstance(obj, Beam):
            self.fx.append(obj)
        elif isinstance(obj, Enemy) and obj.ally:
            self.allies.append(obj)
        elif isinstance(obj, Enemy):
            self.pending_spawns.append(obj)

    def _update_allies(self, dt: float) -> None:
        """Allies chase the nearest hostile enemy (or follow the player) and hit it."""
        for ally in self.allies:
            targets = [e for e in self.enemies if e.alive and not e.untargetable]
            target = min(
                targets, key=lambda e: math.hypot(e.x - ally.x, e.y - ally.y), default=None
            )
            if target is None or math.hypot(target.x - ally.x, target.y - ally.y) > 600:
                ally.update(dt, self.player.x, self.player.y)
                continue
            ally.update(dt, target.x, target.y)
            if ally.can_melee(target.x, target.y, target.radius):
                target.take_damage(ally.damage)
        self.allies = [a for a in self.allies if a.alive]

    def _resolve_sword_hits(self) -> None:
        """Apply the current sword swing to enemies (shields, on_hit effects)."""
        attack = self.player.attack
        if attack is None or not attack.alive:
            return
        for enemy in self.enemies:
            if not enemy.alive or enemy.untargetable:
                continue
            if not attack.hits_enemy(enemy):
                continue
            if enemy.blocks_attack_from(self.player.x, self.player.y):
                enemy.block_flash = 0.15
                continue
            hit = self.player.modify_hit_damage(enemy, attack.damage, self.enemies)
            damage = hit.damage
            enemy.take_damage(damage)
            audio.play("crit" if hit.crit else "hit", 0.7)
            self.player.on_hit(enemy, damage, self.enemies)

    def _resolve_player_shot(self, proj: Projectile) -> None:
        """A player projectile hits enemies: shields block it, it may pierce or explode."""
        for enemy in self.enemies:
            if (not proj.alive or not enemy.alive or enemy.untargetable
                    or id(enemy) in proj.hit_ids):
                continue
            if math.hypot(enemy.x - proj.x, enemy.y - proj.y) >= enemy.radius + proj.radius:
                continue
            proj.hit_ids.add(id(enemy))
            # A shield blocks shots coming from its front (judged by where the shot came from)
            if enemy.blocks_attack_from(proj.x - proj.vx, proj.y - proj.vy):
                enemy.block_flash = 0.15
                proj.alive = False
                return
            if proj.explosion is not None:
                radius, damage = proj.explosion
                self._add_world_object(Explosion(
                    proj.x, proj.y, radius, damage, color=proj.color,
                    hurts_player=False, status=proj.status,
                ))
                proj.alive = False
                return
            enemy.take_damage(proj.damage)
            if proj.status is not None:
                enemy.apply_status(*proj.status)
            if proj.pierce <= 0:
                proj.alive = False
                return
            proj.pierce -= 1

    def _update_area_effects(self, dt: float) -> None:
        for fx in self.fx:
            fx.update(dt)
        self.fx = [fx for fx in self.fx if fx.alive]

        # Eruption warnings turn into blasts
        for eruption in self.eruptions:
            eruption.update(dt)
            blast = eruption.explosion()
            if blast is not None:
                audio.play("eruption", 0.7)
                self._add_world_object(blast)
        self.eruptions = [e for e in self.eruptions if e.alive]

        for patch in self.ground_patches:
            patch.update(dt)
        self.ground_patches = [p for p in self.ground_patches if p.alive]

        # Patches that hurt enemies burn them continuously
        for patch in self.ground_patches:
            if not patch.hurts_enemies:
                continue
            for enemy in self.enemies:
                if (enemy.alive and not enemy.untargetable
                        and patch.covers(enemy.x, enemy.y, enemy.radius * 0.5)):
                    enemy.take_damage(patch.dps * dt)

        # Patches that hurt the player tick like biome hazards
        touching = [p for p in self.ground_patches if p.hurts_player
                    and p.covers(self.player.x, self.player.y, self.player.radius * 0.5)]
        if touching:
            self.patch_damage_timer -= dt
            if self.patch_damage_timer <= 0:
                dps = max(p.dps for p in touching)
                self.player.take_hazard_damage(dps * HAZARD_DAMAGE_TICK)
                self.patch_damage_timer = HAZARD_DAMAGE_TICK
        else:
            self.patch_damage_timer = 0.0

    def _try_drop_consumable(self, enemy: Enemy) -> None:
        chance = CONSUMABLE_DROP_CHANCE * (1 + self.player.stat("consumable_find"))
        if random.random() < chance:
            self.consumable_drops.append(
                _ConsumableDrop(enemy.x, enemy.y, roll_consumable())
            )

    def _equipped_template_ids(self) -> set:
        return {item.template_id for _, item in self.equipment.equipped_items()}

    def drop_unique(self, x: float, y: float, chance: float) -> bool:
        """With *chance*, drop a unique item not already equipped.  Returns True if dropped."""
        if random.random() >= chance:
            return False
        tid = roll_unique(self._equipped_template_ids())
        if tid is None:
            return False
        self.item_drops.append(_ItemDrop(x + 30, y, Item(template_id=tid, rarity="legendary")))
        return True

    def _try_drop_item(self, enemy: Enemy, guaranteed: bool = False) -> None:
        if not guaranteed and random.random() > ITEM_DROP_CHANCE:
            return

        # Prefer set items matching the enemy type; fall back to any non-sword
        set_candidates = ENEMY_DROP_TABLE.get(enemy.template_id, [])
        equipped_tids = {
            item.template_id for _, item in self.equipment.equipped_items()
        }
        candidates = [tid for tid in set_candidates if tid not in equipped_tids]
        if not candidates:
            # Fall back to generic items
            candidates = droppable_template_ids(equipped_tids)
        if not candidates:
            return

        tid = random.choice(candidates)
        diff = difficulty_at(enemy.x, enemy.y)
        item = Item(
            template_id=tid,
            level=1,
            rarity=roll_rarity(diff),
            enchantment=roll_enchantment(),
        )
        # Roll for curse
        curse = roll_curse()
        if curse is not None:
            item.cursed = True
            item.curse_penalty = curse

        self.item_drops.append(_ItemDrop(enemy.x, enemy.y, item))

    def _on_death(self) -> None:
        # Save sword upgrades (persistent)
        save_sword(self.sword_upgrades)
        # Clear non-sword items
        self.equipment.clear_non_sword()
        # Show death screen
        self.window.show_view(DeathView(self.total_xp_earned, self.enemies_killed))

    def _check_landmarks(self) -> None:
        """Trigger a landmark when the player steps onto it (again, after leaving)."""
        if self.active_wave is not None:
            return  # don't trigger landmarks during a landmark wave
        px, py, pr = self.player.x, self.player.y, self.player.radius
        touching = next(
            (lm for lm in self.landmarks.near(px, py, pr + 100)
             if not lm.used and math.hypot(lm.x - px, lm.y - py) < lm.defn.radius + pr),
            None,
        )
        if touching is not None and touching is not self.landmark_inside:
            audio.play(touching.defn.sound)
            touching.defn.activate(self, touching)
        self.landmark_inside = touching

    def _complete_wave(self) -> None:
        """All enemies of a landmark wave are gone: hand out its reward."""
        lm = self.active_wave
        self.active_wave = None
        if lm is not None and lm.defn.on_cleared is not None:
            lm.defn.on_cleared(self, lm)

    # ------------------------------------------------------------------
    # World API used by landmark handlers (see landmarks.py)
    # ------------------------------------------------------------------

    def drop_loot(self, x: float, y: float, count: int, rarity_bonus: float = 0.0,
                  level: int = 1, curse_chance: float = CURSE_CHANCE) -> None:
        """Scatter *count* random non-equipped items around (x, y).

        Rarity rolls as if *rarity_bonus* further out; each item is cursed
        with *curse_chance*.
        """
        candidates = droppable_template_ids(self._equipped_template_ids())
        diff = difficulty_at(x, y)
        for tid in random.sample(candidates, min(count, len(candidates))):
            item = Item(template_id=tid, level=level,
                        rarity=roll_rarity(diff, rarity_bonus),
                        enchantment=roll_enchantment())
            curse = roll_curse(curse_chance)
            if curse is not None:
                item.cursed = True
                item.curse_penalty = curse
            a = random.uniform(0, 2 * math.pi)
            d = random.uniform(20, 50)
            self.item_drops.append(_ItemDrop(x + math.cos(a) * d, y + math.sin(a) * d, item))

    def start_wave(self, lm: Landmark, count: int, elite: bool = False) -> None:
        """Spawn a wave around *lm*; its on_cleared runs once every wave enemy is gone."""
        self.active_wave = lm
        self.wave_remaining = count
        diff = difficulty_at(lm.x, lm.y)
        biome = biome_at(lm.x, lm.y)
        for _ in range(count):
            a = random.uniform(0, 2 * math.pi)
            d = random.uniform(60, 120)
            enemy = Enemy(choose_template(diff, biome.enemy_weights),
                          lm.x + math.cos(a) * d, lm.y + math.sin(a) * d, diff)
            if elite:
                enemy.make_elite(roll_affixes(diff, force=True))
            enemy.is_wave_spawn = True
            self.enemies.append(enemy)

    def open_forge(self, lm: Landmark) -> None:
        self.forge = lm
        self.forge_selected = 0

    def notify(self, text: str) -> None:
        self.notification_text = text
        self.notification_timer = 3.0

    def _show_item_equipped_notification(self, item: Item, cmp) -> None:
        """Notification when an item is auto-equipped into an empty slot."""
        text = f"Equipped {item.display_name}: {cmp.summary()}"
        extras = [line.strip("[]") for line in cmp.gained + cmp.drawbacks_added]
        if extras:
            text += f"  ({'; '.join(extras)})"
        self.notify(text)

    # ------------------------------------------------------------------
    # World events
    # ------------------------------------------------------------------

    def _update_blood_moon(self, dt: float) -> None:
        """Tick the blood moon timer."""
        if self.blood_moon_active:
            self.blood_moon_remaining -= dt
            if self.blood_moon_remaining <= 0:
                self.blood_moon_active = False
                self.blood_moon_timer = BLOOD_MOON_INTERVAL
                self.notify("Blood Moon fades...")
        else:
            self.blood_moon_timer -= dt
            if self.blood_moon_timer <= 0:
                self.blood_moon_active = True
                self.blood_moon_remaining = BLOOD_MOON_DURATION
                self.notify("BLOOD MOON RISES! x2 XP, enemies faster!")

    def _spawn_treasure_goblin(self) -> None:
        """Spawn a treasure goblin near the player."""
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(300, 500)
        ex = self.player.x + math.cos(angle) * dist
        ey = self.player.y + math.sin(angle) * dist
        diff = difficulty_at(ex, ey)
        goblin = Enemy("treasure_goblin", ex, ey, diff)
        goblin.lifetime = TREASURE_GOBLIN_LIFETIME
        self.treasure_goblin = goblin
        self.enemies.append(goblin)
        self.notify("A Treasure Goblin appears! Kill it for loot!")

    def _drop_treasure_goblin_loot(self, enemy: Enemy) -> None:
        """Drop a shower of items from a killed treasure goblin."""
        diff = difficulty_at(enemy.x, enemy.y)
        equipped_tids = {
            item.template_id for _, item in self.equipment.equipped_items()
        }
        candidates = droppable_template_ids()
        for i in range(TREASURE_GOBLIN_DROP_COUNT):
            tid = random.choice(candidates)
            item = Item(
                template_id=tid,
                level=max(1, int(diff)),
                rarity=roll_rarity(diff, 1),
                enchantment=roll_enchantment(),
            )
            offset_angle = random.uniform(0, 2 * math.pi)
            ox = enemy.x + math.cos(offset_angle) * random.uniform(15, 40)
            oy = enemy.y + math.sin(offset_angle) * random.uniform(15, 40)
            self.item_drops.append(_ItemDrop(ox, oy, item))
        self.notify("Treasure Goblin slain! Loot everywhere!")

    def _update_vision(self, dt: float) -> None:
        """Ease the sight radius toward the biome's darkness (or a blizzard's)."""
        biome = biome_at(self.player.x, self.player.y)
        limits = [r for r in (biome.vision_radius, self.weather.vision_radius()) if r]
        target = min(limits) + self.player.vision_bonus if limits else None
        current = self.vision if self.vision is not None else VISION_OFF
        goal = target if target is not None else VISION_OFF
        current += (goal - current) * min(1.0, VISION_EASE * dt)
        self.vision = None if target is None and current > VISION_OFF - 50 else current

    def _update_bosses(self) -> None:
        """Spawn the current biome's boss once the player is far enough in."""
        if self.active_boss is not None:
            if self.active_boss not in self.enemies:
                self.active_boss = None  # killed (rewards handled in death cleanup)
            return
        px, py = self.player.x, self.player.y
        biome_id = biome_id_at(px, py)
        biome = BIOME_DEFS[biome_id]
        if (biome.boss is None or biome_id in self.bosses_spawned
                or math.hypot(px, py) < biome.boss_distance):
            return
        self.bosses_spawned.add(biome_id)
        # Spawn ahead of the player (further from the origin)
        angle = math.atan2(py, px) + random.uniform(-0.6, 0.6)
        bx, by = px + math.cos(angle) * 550, py + math.sin(angle) * 550
        boss = Enemy(biome.boss, bx, by, difficulty_at(bx, by))
        self.enemies.append(boss)
        self.active_boss = boss
        audio.play("boss_roar")
        self.notify(f"{boss.name} approaches!")

    def _boss_defeated(self, boss: Enemy) -> None:
        """A boss always drops a unique and two good items.

        Bosses with a ``boss_unique`` drop that item as Mythic (a random unique
        if it is already equipped).
        """
        if boss is self.active_boss:
            self.active_boss = None
        own = boss.template.boss_unique
        if own is not None and own not in self._equipped_template_ids():
            self.item_drops.append(_ItemDrop(boss.x + 30, boss.y, Item(own, rarity="mythic")))
        else:
            self.drop_unique(boss.x, boss.y, 1.0)
        self.drop_loot(boss.x, boss.y, 2, rarity_bonus=2)
        audio.play("boss_death")
        self.notify(f"{boss.name} defeated!")

    def _spawn_portal(self) -> None:
        """Spawn a portal event near the player."""
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(300, 500)
        px = self.player.x + math.cos(angle) * dist
        py = self.player.y + math.sin(angle) * dist
        self.portal = _Portal(px, py)
        self.notify("A mysterious Portal has opened!")

    def _update_portal(self, dt: float) -> None:
        """Tick portal state."""
        self.portal_cooldown -= dt
        if self.portal is None:
            return
        if not self.portal.activated:
            # Check if player walks into portal
            dist = math.hypot(
                self.portal.x - self.player.x,
                self.portal.y - self.player.y,
            )
            if dist < PORTAL_RADIUS + self.player.radius:
                self._activate_portal()
        elif self.portal.activated and self.portal_enemies_remaining <= 0:
            # Portal already completed — handled in _complete_portal
            pass

    def _activate_portal(self) -> None:
        """Activate portal: spawn a challenging wave."""
        portal = self.portal
        portal.activated = True
        self.portal_enemies_remaining = PORTAL_WAVE_SIZE
        diff = difficulty_at(portal.x, portal.y) + 1  # harder than normal
        biome = biome_at(portal.x, portal.y)
        for _ in range(PORTAL_WAVE_SIZE):
            angle = random.uniform(0, 2 * math.pi)
            d = random.uniform(80, 150)
            ex = portal.x + math.cos(angle) * d
            ey = portal.y + math.sin(angle) * d
            tid = choose_template(diff, biome.enemy_weights)
            enemy = Enemy(tid, ex, ey, diff)
            enemy.is_portal_spawn = True
            self.enemies.append(enemy)
        self.notify("Portal Challenge! Defeat all enemies!")

    def _complete_portal(self) -> None:
        """Called when all portal wave enemies are defeated."""
        portal = self.portal
        self.portal = None
        self.portal_cooldown = 120.0
        if portal is None:
            return
        # Guaranteed rare+ drop
        equipped_tids = {
            item.template_id for _, item in self.equipment.equipped_items()
        }
        candidates = droppable_template_ids(equipped_tids)
        if candidates:
            tid = random.choice(candidates)
            diff = difficulty_at(portal.x, portal.y)
            item = Item(
                template_id=tid,
                level=max(1, int(diff) + 1),
                rarity=roll_rarity(diff, 3),  # heavily boosted rarity
                enchantment=roll_enchantment(),
            )
            self.item_drops.append(_ItemDrop(portal.x, portal.y, item))
        got_unique = self.drop_unique(portal.x, portal.y, UNIQUE_DROP_CHANCE_PORTAL)
        bonus = int(80 * max(1, math.hypot(portal.x, portal.y) / 1000))
        self.gain_xp(bonus)
        suffix = " A unique item dropped!" if got_unique else ""
        self.notify(f"Portal cleared! +{bonus} XP + rare loot!{suffix}")

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------

    def _view_bounds(self) -> tuple:
        """(left, right, bottom, top) of the world area the camera shows."""
        cx, cy = (self.camera.position if self.camera is not None
                  else (self.player.x, self.player.y))
        return (cx - SCREEN_WIDTH / 2, cx + SCREEN_WIDTH / 2,
                cy - SCREEN_HEIGHT / 2, cy + SCREEN_HEIGHT / 2)

    def on_draw(self) -> None:
        self.clear()
        self.clicks.clear()

        # World camera
        if self.camera is not None:
            self.camera.use()

        # Ground grid
        self._draw_ground()

        # Hazard zones
        self._draw_hazards()

        # Lingering ground patches (e.g. magma trails)
        for patch in self.ground_patches:
            patch.draw()
        for eruption in self.eruptions:
            eruption.draw()

        # Edge of the world (a faint ring where the player is stopped)
        if math.hypot(self.player.x, self.player.y) > WORLD_RADIUS - SCREEN_WIDTH:
            arcade.draw_circle_outline(0, 0, WORLD_RADIUS + 40, (140, 60, 200, 160), 6,
                                       num_segments=720)

        # Landmarks
        for lm in self.landmarks.in_rect(*self._landmark_view_rect()):
            lm.draw()

        # Portal (world space)
        if self.portal is not None:
            self.portal.draw()

        # Item and consumable drops
        signature = self._equipment_signature()
        for drop in self.item_drops:
            drop.draw(self._drop_verdict(drop, signature))
        for cdrop in self.consumable_drops:
            cdrop.draw()

        # Enemies (skip the ones outside the view: most spawn off-screen)
        view = self._view_bounds()
        for enemy in self.enemies:
            if not _in_view(view, enemy.x, enemy.y, enemy.visual_radius):
                continue
            enemy.draw()
            # Treasure goblin gold glow
            if enemy.template_id == "treasure_goblin":
                arcade.draw_circle_filled(
                    enemy.x, enemy.y, enemy.radius + 8, (255, 215, 0, 40)
                )

        # Projectiles
        for proj in self.projectiles:
            proj.draw()

        # Allies
        for ally in self.allies:
            if _in_view(view, ally.x, ally.y, ally.visual_radius):
                ally.draw()

        # Explosions, beams
        for fx in self.fx:
            fx.draw()

        # Ability attachments (auras, orbiting blades) under the player
        for attachment in self.player.attachments.values():
            attachment.draw(self.player)

        # Player
        self.player.draw()
        self.player.draw_health_bar()

        # Darkness: only the light around the player stays visible
        if self.vision is not None:
            draw_darkness(self.player.x, self.player.y, self.vision, self._view_bounds())

        # Blood moon red overlay (world space)
        if self.blood_moon_active and self.camera is not None:
            vl = self.camera.position.x - SCREEN_WIDTH / 2
            vb = self.camera.position.y - SCREEN_HEIGHT / 2
            arcade.draw_lrbt_rectangle_filled(
                vl, vl + SCREEN_WIDTH, vb, vb + SCREEN_HEIGHT,
                (180, 0, 0, 30),
            )

        # GUI camera (screen-space)
        if self.gui_camera is not None:
            self.gui_camera.use()

        self.weather.draw_overlay(SCREEN_WIDTH, SCREEN_HEIGHT)
        self._draw_hud()

        # Storm HUD indicator (below the blood moon one if both are up)
        storm = self.weather.active
        if storm is not None:
            y = SCREEN_HEIGHT - (50 if self.blood_moon_active else 25)
            draw_text(f"{storm.name.upper()}  {int(self.weather.remaining)}s", SCREEN_WIDTH / 2,
                      y, storm.color, 18, anchor_x="center", anchor_y="center", bold=True)

        # Blood moon HUD indicator
        if self.blood_moon_active:
            draw_text(
                f"BLOOD MOON  {int(self.blood_moon_remaining)}s",
                SCREEN_WIDTH / 2,
                SCREEN_HEIGHT - 25,
                (255, 60, 60),
                18,
                anchor_x="center",
                anchor_y="center",
                bold=True,
            )

        # Notification
        if self.notification_timer > 0:
            alpha = min(255, int(255 * min(1.0, self.notification_timer)))
            draw_text(
                self.notification_text,
                SCREEN_WIDTH / 2,
                SCREEN_HEIGHT - 60,
                (*arcade.color.YELLOW[:3], alpha),
                20,
                anchor_x="center",
                anchor_y="center",
            )

        if self.upgrade_open:
            self._draw_upgrade_menu()

        if self.pending_swap is not None:
            self._draw_swap_prompt()

        if self.forge is not None:
            draw_forge(self.player, self.forge, self.forge_selected, self.clicks)

        if self.level_choices:
            draw_level_up(self.player, self.level_choices, self.level_selected,
                          self.pending_level_ups, self.clicks)

    def _draw_ground(self) -> None:
        """Draw grid with biome-colored tint."""
        spacing = 200
        cam = self.camera
        if cam is None:
            return
        view_left = cam.position.x - SCREEN_WIDTH / 2
        view_bottom = cam.position.y - SCREEN_HEIGHT / 2
        view_right = cam.position.x + SCREEN_WIDTH / 2
        view_top = cam.position.y + SCREEN_HEIGHT / 2

        left = int(view_left // spacing) * spacing
        bottom = int(view_bottom // spacing) * spacing

        # Biome ground tint.  Biomes are rings, so if the nearest and farthest
        # points of the view are in the same ring the whole view is: one rect.
        near_x = min(max(0.0, view_left), view_right)
        near_y = min(max(0.0, view_bottom), view_top)
        far_x = view_right if abs(view_right) > abs(view_left) else view_left
        far_y = view_top if abs(view_top) > abs(view_bottom) else view_bottom
        near_biome, far_biome = biome_at(near_x, near_y), biome_at(far_x, far_y)
        if near_biome is far_biome:
            if near_biome.ground_tint[3] > 0:
                arcade.draw_lrbt_rectangle_filled(view_left, view_right, view_bottom, view_top,
                                                  near_biome.ground_tint)
            cells = range(0)  # nothing left to tint per cell
        else:
            cells = range(left, int(view_right) + spacing, spacing)
        for gx in cells:
            for gy in range(bottom, int(view_top) + spacing, spacing):
                cx = gx + spacing / 2
                cy = gy + spacing / 2
                biome = biome_at(cx, cy)
                tint = biome.ground_tint
                if tint[3] > 0:
                    arcade.draw_lrbt_rectangle_filled(
                        gx, gx + spacing, gy, gy + spacing, tint
                    )

        # Grid lines using player's current biome color
        player_biome = biome_at(self.player.x, self.player.y)
        grid_color = player_biome.grid_color

        for gx in range(left, int(view_right) + spacing, spacing):
            arcade.draw_line(gx, view_bottom, gx, view_top, grid_color, 1)
        for gy in range(bottom, int(view_top) + spacing, spacing):
            arcade.draw_line(view_left, gy, view_right, gy, grid_color, 1)

        # Draw origin crosshair (spawn)
        if view_left < 20 and view_right > -20 and view_bottom < 20 and view_top > -20:
            arcade.draw_line(-20, 0, 20, 0, (100, 100, 40), 2)
            arcade.draw_line(0, -20, 0, 20, (100, 100, 40), 2)

    def _draw_hazards(self) -> None:
        """Draw environmental hazard patches in the viewport."""
        cam = self.camera
        if cam is None:
            return
        vl = cam.position.x - SCREEN_WIDTH / 2
        vb = cam.position.y - SCREEN_HEIGHT / 2
        vr = cam.position.x + SCREEN_WIDTH / 2
        vt = cam.position.y + SCREEN_HEIGHT / 2

        for hx, hy, hdef in get_visible_hazards(vl, vb, vr, vt):
            arcade.draw_circle_filled(hx, hy, hdef.radius, hdef.color)
            # Inner detail
            inner_color = (hdef.color[0], hdef.color[1], hdef.color[2],
                           min(255, hdef.color[3] + 40))
            arcade.draw_circle_filled(hx, hy, hdef.radius * 0.5, inner_color)

    def _landmark_view_rect(self) -> tuple:
        """(left, bottom, right, top) of the view, padded so labels don't pop in."""
        left, right, bottom, top = self._view_bounds()
        return left - 80, bottom - 80, right + 80, top + 80

    def _draw_hud(self) -> None:
        """Heads-up display in screen space."""
        pad = 15
        self._draw_hud_panels(pad)

        # Health bar
        bar_w = 200
        bar_h = 18
        bx = pad
        by = SCREEN_HEIGHT - pad - bar_h
        arcade.draw_lrbt_rectangle_filled(bx, bx + bar_w, by, by + bar_h, (60, 60, 60))
        ratio = max(0, self.player.health / self.player.max_health)
        arcade.draw_lrbt_rectangle_filled(
            bx, bx + bar_w * ratio, by, by + bar_h, (220, 40, 40)
        )
        draw_text(
            f"HP: {int(self.player.health)}/{int(self.player.max_health)}",
            bx + 5,
            by + 1,
            arcade.color.WHITE,
            12,
        )

        # XP and level (bar = progress to next level)
        draw_text(
            f"XP: {self.player.xp}",
            bx,
            by - 24,
            arcade.color.YELLOW,
            14,
        )
        lvl_ratio = self.player.level_xp / self.player.xp_to_next_level
        draw_text(f"Lv {self.player.level}", bx + bar_w, by - 24, (140, 220, 255), 14,
                         anchor_x="right")
        arcade.draw_lrbt_rectangle_filled(bx, bx + bar_w, by - 31, by - 27, (50, 50, 70))
        arcade.draw_lrbt_rectangle_filled(
            bx, bx + bar_w * lvl_ratio, by - 31, by - 27, (140, 220, 255)
        )

        # Kills
        draw_text(
            f"Kills: {self.enemies_killed}",
            bx,
            by - 48,
            (180, 180, 180),
            13,
        )

        # Distance from spawn
        dist = int(math.hypot(self.player.x, self.player.y))
        draw_text(
            f"Distance: {dist}",
            bx,
            by - 70,
            (140, 140, 140),
            12,
        )

        # Biome name
        current_biome = biome_at(self.player.x, self.player.y)
        # Grid colors are very dark; brighten them so the name is readable
        biome_color = tuple(min(255, int(c * 2.2) + 40) for c in current_biome.grid_color)
        draw_text(
            current_biome.name,
            bx,
            by - 92,
            biome_color,
            13,
        )

        # Perks taken this run
        py = by - 122
        for perk_id, stacks in self.player.perks.items():
            pdef = PERK_DEFS[perk_id]
            label = pdef.name if stacks == 1 else f"{pdef.name} x{stacks}"
            draw_text(label, bx, py, pdef.color, 11)
            py -= 16

        # Equipment summary (right side)
        ey = SCREEN_HEIGHT - pad
        for slot in EQUIPMENT_SLOTS:
            if slot == SLOT_SWORD:
                su = self.sword_upgrades
                label = f"Sword: D{su.stat_levels.get('damage',1)} R{su.stat_levels.get('range',1)} A{su.stat_levels.get('arc',1)}"
                color = SLOT_COLORS.get(slot, (180, 180, 180))
            else:
                item = self.equipment.get(slot)
                if item:
                    # Short form; full details live in the inventory (TAB)
                    color = item.rarity_color
                    name = item.name if len(item.name) <= 22 else item.name[:20] + "..."
                    label = f"{slot_label(slot)}: {name} Lv{item.level}"
                    if item.cursed:
                        label += " (cursed)"
                else:
                    color = (100, 100, 100)
                    label = f"{slot_label(slot)}: ---"
            ey -= 22
            draw_text(label, SCREEN_WIDTH - 300, ey, color, 12)

        # Set bonuses: every tier, lit up once unlocked
        set_counts = self.equipment.set_piece_counts()
        if set_counts:
            ey -= 10
            for sid, count in set_counts.items():
                if sid not in ITEM_SETS:
                    continue
                sdef = ITEM_SETS[sid]
                any_active = bool(sdef.active_tiers(count))
                sc = sdef.color if any_active else (100, 100, 100)
                ey -= 18
                draw_text(
                    f"{sdef.name} ({count}/{sdef.max_pieces})", SCREEN_WIDTH - 300, ey, sc, 11
                )
                for tier in sdef.tiers:
                    active = count >= tier.pieces
                    ey -= 14
                    draw_text(
                        f"  ({tier.pieces}) {tier.description}", SCREEN_WIDTH - 300, ey,
                        (140, 200, 140) if active else (90, 90, 90), 10
                    )

        hotbar_left = self._draw_hotbar()
        draw_ability_bar(self.player, self.clicks, hotbar_left - 30 - bar_width(), 16)
        if self.active_boss is not None and self.active_boss.alive:
            draw_boss_bar(self.active_boss)
        self._draw_buffs()

        draw_button(self.clicks, SCREEN_WIDTH - 190, SCREEN_WIDTH - pad, pad, pad + 36,
                    "Inventory  [TAB]", ("toggle_inventory",))

    def _draw_hud_panels(self, pad: float) -> None:
        """Translucent backings behind the left stats and right equipment list."""
        backing = (10, 10, 18, 150)
        left_bottom = SCREEN_HEIGHT - pad - 18 - 122 - 16 * len(self.player.perks) - 4
        arcade.draw_lrbt_rectangle_filled(
            pad - 8, pad + 212, left_bottom, SCREEN_HEIGHT - pad + 8, backing
        )
        set_counts = self.equipment.set_piece_counts()
        sets_h = sum(18 + 14 * len(ITEM_SETS[sid].tiers) for sid in set_counts if sid in ITEM_SETS)
        right_h = 22 * len(EQUIPMENT_SLOTS) + (10 + sets_h if set_counts else 0) + 14
        arcade.draw_lrbt_rectangle_filled(
            SCREEN_WIDTH - 310, SCREEN_WIDTH - pad + 8,
            SCREEN_HEIGHT - pad - right_h, SCREEN_HEIGHT - pad + 8, backing,
        )

    def _equipment_signature(self) -> tuple:
        """Changes whenever anything that affects item comparisons changes."""
        return tuple(
            (slot, id(it), it.level, it.rarity, it.enchantment, it.cursed)
            for slot, it in self.equipment.equipped_items()
        ) + tuple(sorted(self.player.perks.items()))

    def _drop_verdict(self, drop: "_ItemDrop", signature: tuple) -> str:
        """Upgrade/downgrade verdict for a ground item, cached per equipment state."""
        if drop.verdict_signature != signature:
            drop.verdict = best_comparison(self.player, drop.item).verdict
            drop.verdict_signature = signature
        return drop.verdict

    def _draw_hotbar(self) -> float:
        """Consumable slots at the bottom center, bound to keys 1-3.  Returns the left edge."""
        size, gap = 56, 10
        n = len(self.player.hotbar)
        left = SCREEN_WIDTH / 2 - (n * size + (n - 1) * gap) / 2
        bottom = 16
        for i, slot in enumerate(self.player.hotbar):
            x = left + i * (size + gap)
            arcade.draw_lrbt_rectangle_filled(x, x + size, bottom, bottom + size, (20, 20, 30, 200))
            arcade.draw_lrbt_rectangle_outline(x, x + size, bottom, bottom + size, (110, 110, 130), 2)
            if slot is not None:
                draw_hover_frame(self.clicks, x, x + size, bottom, bottom + size,
                                 ("use_hotbar", i))
            draw_text(str(i + 1), x + 4, bottom + size - 14, (150, 150, 150), 10)
            if slot is None:
                continue
            cdef = CONSUMABLE_DEFS[slot[0]]
            cx, cy = x + size / 2, bottom + size / 2
            tex = get_sprite(cdef.sprite_name)
            if tex is not None:
                arcade.draw_texture_rect(tex, arcade.XYWH(cx, cy, 40, 40), pixelated=True)
            else:
                arcade.draw_circle_filled(cx, cy, 14, cdef.color)
            draw_text(f"x{slot[1]}", x + size - 4, bottom + 4, arcade.color.WHITE, 11,
                             anchor_x="right")
        return left

    def _draw_buffs(self) -> None:
        """Active buffs with remaining time, above the hotbar."""
        y = 16 + 56 + 12
        for i, buff in enumerate(self.player.buffs.values()):
            draw_text(
                f"{buff.defn.name} {buff.remaining:.0f}s",
                SCREEN_WIDTH / 2, y + i * 18, buff.defn.color, 12, anchor_x="center",
            )

    def _draw_upgrade_menu(self) -> None:
        """Inventory screen, or the sword upgrade sub-menu."""
        if not self.sword_submenu_open:
            draw_inventory(self.player, self.upgrade_selected, self.clicks)
            return
        arcade.draw_lrbt_rectangle_filled(
            100, SCREEN_WIDTH - 100, 80, SCREEN_HEIGHT - 80, (20, 20, 30, 230),
        )
        self.clicks.add_modal()
        draw_sword_menu(self.player, self.sword_submenu_selected, self.clicks,
                        SCREEN_WIDTH / 2, SCREEN_HEIGHT - 120)

    def _draw_swap_prompt(self) -> None:
        drop = self.pending_swap
        cmp = compare_item(self.player, drop.item, self.swap_slot)
        can_switch = len(self.equipment.slots_for(drop.item)) > 1
        draw_swap_prompt(cmp, can_switch, self._salvage_value(drop.item), self.clicks)


# ======================================================================
# Helper: item drop on the ground
# ======================================================================


# Keys 1-3 use the matching hotbar slot
_HOTBAR_KEYS = [keys.KEY_1, keys.KEY_2, keys.KEY_3]
# Ability slot keys, matching constants.ABILITY_KEY_LABELS
_ABILITY_KEYS = [keys.Q, keys.E, keys.R, keys.F]


class _ItemDrop:
    def __init__(self, x: float, y: float, item: Item) -> None:
        self.x = x
        self.y = y
        self.item = item
        self.picked_up = False
        self.declined = False
        self.texture = item_sprite(item.slot)
        # Cached comparison verdict (see GameView._drop_verdict)
        self.verdict = ""
        self.verdict_signature: Optional[tuple] = None

    def draw(self, verdict: str = "") -> None:
        # Rarity-colored outline ring
        rcolor = self.item.rarity_color
        arcade.draw_circle_outline(self.x, self.y, 28, rcolor, 3)

        if self.texture is not None:
            arcade.draw_texture_rect(
                self.texture, arcade.XYWH(self.x, self.y, 48, 48), pixelated=True
            )
        else:
            color = SLOT_COLORS.get(self.item.slot, (200, 200, 200))
            arcade.draw_circle_filled(self.x, self.y, 16, color)

        # Cursed indicator (red inner glow)
        if self.item.cursed:
            arcade.draw_circle_filled(self.x, self.y, 12, (200, 40, 40, 80))

        # Better / worse than what is equipped
        if verdict:
            draw_drop_indicator(self.x, self.y + 40, verdict)


class _ConsumableDrop:
    """A potion or bomb on the ground; vanishes after a while."""

    def __init__(self, x: float, y: float, consumable_id: str) -> None:
        self.x = x
        self.y = y
        self.consumable_id = consumable_id
        self.lifetime = CONSUMABLE_DROP_LIFETIME
        self.texture = get_sprite(CONSUMABLE_DEFS[consumable_id].sprite_name)

    def draw(self) -> None:
        # Blink during the last 5 seconds
        if self.lifetime < 5 and int(self.lifetime * 6) % 2 == 0:
            return
        color = CONSUMABLE_DEFS[self.consumable_id].color
        arcade.draw_circle_filled(self.x, self.y, 18, (*color, 50))
        if self.texture is not None:
            arcade.draw_texture_rect(
                self.texture, arcade.XYWH(self.x, self.y, 32, 32), pixelated=True
            )
        else:
            arcade.draw_circle_filled(self.x, self.y, 10, color)


# ======================================================================
# Helper: Portal event
# ======================================================================


class _Portal:
    """A portal rift in the world."""

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
        self.activated = False
        self.pulse = 0.0  # visual pulse timer

    def draw(self) -> None:
        self.pulse += 0.05
        pulse_offset = math.sin(self.pulse) * 5

        if not self.activated:
            # Inactive portal: purple swirling rift
            r = PORTAL_RADIUS + pulse_offset
            arcade.draw_circle_filled(self.x, self.y, r, (100, 40, 160, 80))
            arcade.draw_circle_outline(self.x, self.y, r, (160, 80, 220), 3)
            arcade.draw_circle_filled(self.x, self.y, r * 0.5, (140, 60, 200, 100))
            # Label
            draw_text(
                "Portal",
                self.x,
                self.y + PORTAL_RADIUS + 12,
                (160, 80, 220),
                11,
                anchor_x="center",
                anchor_y="center",
            )
        else:
            # Active portal: red pulsing
            r = PORTAL_RADIUS * 0.7 + pulse_offset
            arcade.draw_circle_filled(self.x, self.y, r, (160, 40, 40, 60))
            arcade.draw_circle_outline(self.x, self.y, r, (200, 60, 60), 2)
