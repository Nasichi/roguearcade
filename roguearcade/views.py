"""Game views: Menu, Game, Death screen, and Upgrade overlay."""

from __future__ import annotations

import math
import random
from typing import List, Optional

import arcade
import arcade.key as keys

from roguearcade.constants import (
    EQUIPMENT_SLOTS,
    ITEM_DROP_CHANCE,
    MAX_ENEMIES,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SLOT_COLORS,
    SLOT_SWORD,
    SPRITE_DIR,
    WORLD_SIZE,
)
from roguearcade.combat import SwordAttack
from roguearcade.enemies import (
    Enemy,
    Projectile,
    despawn_far_enemies,
    spawn_enemies,
)
from roguearcade.items import (
    Equipment,
    Item,
    ITEM_TEMPLATES,
    SWORD_SKILL_DEFS,
    SWORD_STAT_DEFS,
    SwordUpgrades,
)
from roguearcade.persistence import load_sword, save_sword
from roguearcade.player import Player


# ======================================================================
# Menu View
# ======================================================================


class MenuView(arcade.View):
    def __init__(self) -> None:
        super().__init__()
        self.selected = 0  # 0 = Start, 1 = Quit
        self.options = ["Start Game", "Quit"]

    def on_show_view(self) -> None:
        arcade.set_background_color((20, 20, 30))

    def on_draw(self) -> None:
        self.clear()
        cx = SCREEN_WIDTH / 2
        cy = SCREEN_HEIGHT / 2

        arcade.draw_text(
            "ROGUEARCADE",
            cx,
            cy + 120,
            arcade.color.WHITE,
            48,
            anchor_x="center",
            anchor_y="center",
            font_name="Kenney Future",
        )

        for i, label in enumerate(self.options):
            color = arcade.color.YELLOW if i == self.selected else arcade.color.WHITE
            arcade.draw_text(
                label,
                cx,
                cy - i * 50,
                color,
                28,
                anchor_x="center",
                anchor_y="center",
            )

        arcade.draw_text(
            "Use UP/DOWN and ENTER to select",
            cx,
            60,
            (150, 150, 150),
            16,
            anchor_x="center",
        )

    def on_key_press(self, key: int, modifiers: int) -> None:
        if key in (keys.UP, keys.W):
            self.selected = (self.selected - 1) % len(self.options)
        elif key in (keys.DOWN, keys.S):
            self.selected = (self.selected + 1) % len(self.options)
        elif key in (keys.RETURN, keys.SPACE):
            if self.selected == 0:
                self.window.show_view(GameView())
            else:
                arcade.exit()


# ======================================================================
# Death View
# ======================================================================


class DeathView(arcade.View):
    def __init__(self, xp_earned: int, enemies_killed: int) -> None:
        super().__init__()
        self.xp_earned = xp_earned
        self.enemies_killed = enemies_killed
        self.selected = 0
        self.options = ["Restart", "Main Menu", "Quit"]

    def on_show_view(self) -> None:
        arcade.set_background_color((40, 10, 10))

    def on_draw(self) -> None:
        self.clear()
        cx = SCREEN_WIDTH / 2
        cy = SCREEN_HEIGHT / 2

        arcade.draw_text(
            "YOU DIED",
            cx,
            cy + 140,
            (220, 40, 40),
            52,
            anchor_x="center",
            anchor_y="center",
        )

        arcade.draw_text(
            f"Enemies killed: {self.enemies_killed}    XP earned: {self.xp_earned}",
            cx,
            cy + 70,
            arcade.color.WHITE,
            20,
            anchor_x="center",
            anchor_y="center",
        )

        for i, label in enumerate(self.options):
            color = arcade.color.YELLOW if i == self.selected else arcade.color.WHITE
            arcade.draw_text(
                label,
                cx,
                cy - 10 - i * 45,
                color,
                26,
                anchor_x="center",
                anchor_y="center",
            )

    def on_key_press(self, key: int, modifiers: int) -> None:
        if key in (keys.UP, keys.W):
            self.selected = (self.selected - 1) % len(self.options)
        elif key in (keys.DOWN, keys.S):
            self.selected = (self.selected + 1) % len(self.options)
        elif key in (keys.RETURN, keys.SPACE):
            if self.selected == 0:
                self.window.show_view(GameView())
            elif self.selected == 1:
                self.window.show_view(MenuView())
            else:
                arcade.exit()


# ======================================================================
# Game View
# ======================================================================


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

        # Item drops on ground
        self.item_drops: List[_ItemDrop] = []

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

        # Item swap prompt state
        self.pending_swap: Optional[_ItemDrop] = None

        # Mouse state (for continuous attacking)
        self.mouse_held = False

        # Mouse world position (for aiming)
        self.mouse_world_x = 0.0
        self.mouse_world_y = 0.0

    def on_show_view(self) -> None:
        arcade.set_background_color((30, 30, 40))
        self.camera = arcade.camera.Camera2D()
        self.gui_camera = arcade.camera.Camera2D()

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------

    def on_key_press(self, key: int, modifiers: int) -> None:
        # Item swap prompt takes priority
        if self.pending_swap is not None:
            self._handle_swap_input(key)
            return

        if key == keys.TAB:
            self.upgrade_open = not self.upgrade_open
            self.sword_submenu_open = False
            return

        if self.upgrade_open:
            self._handle_upgrade_input(key)
            return

        if key == keys.W:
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
        if self.upgrade_open or self.pending_swap is not None:
            return
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.mouse_held = True
            self.player.start_attack(self.mouse_world_x, self.mouse_world_y)

    def on_mouse_release(self, x: int, y: int, button: int, modifiers: int) -> None:
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.mouse_held = False

    def on_mouse_motion(self, x: int, y: int, dx: int, dy: int) -> None:
        if self.camera is not None:
            # Convert screen coords to world coords
            # camera.position is the center of the view
            self.mouse_world_x = x + self.camera.position.x - SCREEN_WIDTH / 2
            self.mouse_world_y = y + self.camera.position.y - SCREEN_HEIGHT / 2

    # ------------------------------------------------------------------
    # Upgrade menu input
    # ------------------------------------------------------------------

    def _upgradable_items(self):
        """Return list of (slot, item) for non-sword equipped items."""
        return [
            (slot, item)
            for slot, item in self.equipment.equipped_items()
            if slot != SLOT_SWORD
        ]

    def _sword_submenu_entries(self):
        """Return list of entries for the sword sub-menu.

        Each entry is ('stat', stat_name) or ('skill', skill_id).
        """
        entries = [("stat", name) for name in SWORD_STAT_DEFS]
        entries += [("skill", sid) for sid in SWORD_SKILL_DEFS]
        return entries

    def _handle_upgrade_input(self, key: int) -> None:
        if self.sword_submenu_open:
            self._handle_sword_submenu_input(key)
            return

        # Main upgrade menu: sword entry + non-sword items
        # Index 0 is always sword, rest are equipment items
        items = self._upgradable_items()
        total = 1 + len(items)  # sword + equipment

        if key in (keys.UP, keys.W):
            self.upgrade_selected = (self.upgrade_selected - 1) % total
        elif key in (keys.DOWN, keys.S):
            self.upgrade_selected = (self.upgrade_selected + 1) % total
        elif key in (keys.RETURN, keys.SPACE):
            if self.upgrade_selected == 0:
                # Open sword sub-menu
                self.sword_submenu_open = True
                self.sword_submenu_selected = 0
            else:
                idx = self.upgrade_selected - 1
                if idx < len(items):
                    slot, item = items[idx]
                    cost = item.upgrade_cost()
                    if self.player.xp >= cost:
                        self.player.xp -= cost
                        item.level_up()

    def _handle_sword_submenu_input(self, key: int) -> None:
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
            kind, entry_id = entries[self.sword_submenu_selected]
            if kind == "stat":
                cost = self.sword_upgrades.stat_upgrade_cost(entry_id)
                if self.player.xp >= cost:
                    self.player.xp -= cost
                    self.sword_upgrades.upgrade_stat(entry_id)
                    save_sword(self.sword_upgrades)
            elif kind == "skill":
                if not self.sword_upgrades.has_skill(entry_id):
                    skill_def = SWORD_SKILL_DEFS[entry_id]
                    if self.player.xp >= skill_def.cost:
                        self.player.xp -= skill_def.cost
                        self.sword_upgrades.purchase_skill(entry_id)
                        save_sword(self.sword_upgrades)

    def _handle_swap_input(self, key: int) -> None:
        """Handle input for the item swap prompt."""
        if key in (keys.Y,):
            drop = self.pending_swap
            self.equipment.equip(drop.item)
            drop.picked_up = True
            self.pending_swap = None
        elif key in (keys.N, keys.ESCAPE):
            drop = self.pending_swap
            drop.declined = True
            self.pending_swap = None

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def on_update(self, delta_time: float) -> None:
        if self.upgrade_open or self.pending_swap is not None:
            return  # pause while upgrading or swap prompt

        dt = delta_time

        # Continuous attack while mouse is held
        if self.mouse_held:
            self.player.start_attack(self.mouse_world_x, self.mouse_world_y)

        self.player.update(dt)

        # Clamp player to world bounds
        ws = WORLD_SIZE
        self.player.x = max(-ws, min(ws, self.player.x))
        self.player.y = max(-ws, min(ws, self.player.y))

        # Spawn / despawn enemies
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            spawn_enemies(self.enemies, self.player.x, self.player.y)
            despawn_far_enemies(self.enemies, self.player.x, self.player.y)
            self.spawn_timer = 0.5

        # Update enemies
        for enemy in self.enemies:
            proj = enemy.update(dt, self.player.x, self.player.y)
            if proj is not None:
                self.projectiles.append(proj)

            # Melee hit on player
            if enemy.can_melee(self.player.x, self.player.y, self.player.radius):
                self.player.take_damage(enemy.damage)

        # Sword hits on enemies
        attack = self.player.attack
        if attack is not None and attack.alive:
            for enemy in self.enemies:
                if attack.hits_enemy(enemy):
                    enemy.take_damage(attack.damage)
                    # Apply lifesteal skill
                    if self.sword_upgrades.has_skill("lifesteal"):
                        pct = SWORD_SKILL_DEFS["lifesteal"].params["percent"]
                        heal = attack.damage * pct
                        self.player.health = min(
                            self.player.health + heal, self.player.max_health
                        )

        # Update projectiles
        for proj in self.projectiles:
            proj.update(dt)
            # Hit player?
            dist = math.hypot(proj.x - self.player.x, proj.y - self.player.y)
            if dist < self.player.radius + proj.radius:
                self.player.take_damage(proj.damage)
                proj.alive = False

        self.projectiles = [p for p in self.projectiles if p.alive]

        # Remove dead enemies, grant XP, drop items
        alive_enemies = []
        for enemy in self.enemies:
            if enemy.alive:
                alive_enemies.append(enemy)
            else:
                self.player.xp += enemy.xp_reward
                self.total_xp_earned += enemy.xp_reward
                self.enemies_killed += 1
                self._try_drop_item(enemy)
        self.enemies = alive_enemies

        # Pick up item drops
        for drop in self.item_drops:
            if drop.picked_up or drop.declined:
                continue
            dist = math.hypot(drop.x - self.player.x, drop.y - self.player.y)
            if dist < self.player.radius + 12:
                existing = self.equipment.get(drop.item.slot)
                if existing is None:
                    # Empty slot — auto-equip
                    self.equipment.equip(drop.item)
                    drop.picked_up = True
                else:
                    # Slot occupied — show swap prompt
                    self.pending_swap = drop
                    break
        self.item_drops = [d for d in self.item_drops if not d.picked_up]

        # Check death
        if self.player.health <= 0:
            self._on_death()

        # Camera follow
        if self.camera is not None:
            self.camera.position = (self.player.x, self.player.y)

    def _try_drop_item(self, enemy: Enemy) -> None:
        if random.random() > ITEM_DROP_CHANCE:
            return
        # Choose a random non-sword template the player doesn't already have
        equipped_tids = {
            item.template_id
            for _, item in self.equipment.equipped_items()
        }
        candidates = [
            tid
            for tid, tmpl in ITEM_TEMPLATES.items()
            if tmpl.slot != SLOT_SWORD and tid not in equipped_tids
        ]
        if not candidates:
            return
        tid = random.choice(candidates)
        item = Item(template_id=tid, level=1)
        self.item_drops.append(_ItemDrop(enemy.x, enemy.y, item))

    def _on_death(self) -> None:
        # Save sword upgrades (persistent)
        save_sword(self.sword_upgrades)
        # Clear non-sword items
        self.equipment.clear_non_sword()
        # Show death screen
        self.window.show_view(DeathView(self.total_xp_earned, self.enemies_killed))

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------

    def on_draw(self) -> None:
        self.clear()

        # World camera
        if self.camera is not None:
            self.camera.use()

        # Ground grid
        self._draw_ground()

        # Item drops
        for drop in self.item_drops:
            drop.draw()

        # Enemies
        for enemy in self.enemies:
            enemy.draw()

        # Projectiles
        for proj in self.projectiles:
            proj.draw()

        # Player
        self.player.draw()
        self.player.draw_health_bar()

        # GUI camera (screen-space)
        if self.gui_camera is not None:
            self.gui_camera.use()

        self._draw_hud()

        if self.upgrade_open:
            self._draw_upgrade_menu()

        if self.pending_swap is not None:
            self._draw_swap_prompt()

    def _draw_ground(self) -> None:
        """Minimal grid so the player can see movement."""
        spacing = 200
        cam = self.camera
        if cam is None:
            return
        # Compute visible world bounds from camera center
        view_left = cam.position.x - SCREEN_WIDTH / 2
        view_bottom = cam.position.y - SCREEN_HEIGHT / 2
        view_right = cam.position.x + SCREEN_WIDTH / 2
        view_top = cam.position.y + SCREEN_HEIGHT / 2

        left = int(view_left // spacing) * spacing
        bottom = int(view_bottom // spacing) * spacing

        for gx in range(left, int(view_right) + spacing, spacing):
            arcade.draw_line(gx, view_bottom, gx, view_top, (50, 50, 60), 1)
        for gy in range(bottom, int(view_top) + spacing, spacing):
            arcade.draw_line(view_left, gy, view_right, gy, (50, 50, 60), 1)

        # Draw origin crosshair (spawn)
        if view_left < 20 and view_right > -20 and view_bottom < 20 and view_top > -20:
            arcade.draw_line(-20, 0, 20, 0, (100, 100, 40), 2)
            arcade.draw_line(0, -20, 0, 20, (100, 100, 40), 2)

    def _draw_hud(self) -> None:
        """Heads-up display in screen space."""
        pad = 15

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
        arcade.draw_text(
            f"HP: {int(self.player.health)}/{int(self.player.max_health)}",
            bx + 5,
            by + 1,
            arcade.color.WHITE,
            12,
        )

        # XP
        arcade.draw_text(
            f"XP: {self.player.xp}",
            bx,
            by - 24,
            arcade.color.YELLOW,
            14,
        )

        # Kills
        arcade.draw_text(
            f"Kills: {self.enemies_killed}",
            bx,
            by - 48,
            (180, 180, 180),
            13,
        )

        # Distance from spawn
        dist = int(math.hypot(self.player.x, self.player.y))
        arcade.draw_text(
            f"Distance: {dist}",
            bx,
            by - 70,
            (140, 140, 140),
            12,
        )

        # Equipment summary (right side)
        ey = SCREEN_HEIGHT - pad
        for slot in EQUIPMENT_SLOTS:
            color = SLOT_COLORS.get(slot, (180, 180, 180))
            if slot == SLOT_SWORD:
                su = self.sword_upgrades
                label = f"Sword: D{su.stat_levels.get('damage',1)} R{su.stat_levels.get('range',1)} A{su.stat_levels.get('arc',1)}"
            else:
                item = self.equipment.get(slot)
                label = f"{slot.capitalize()}: "
                if item:
                    label += f"{item.name} Lv{item.level}"
                else:
                    label += "---"
            ey -= 22
            arcade.draw_text(label, SCREEN_WIDTH - 250, ey, color, 13)

        # TAB hint
        arcade.draw_text(
            "[TAB] Upgrades",
            SCREEN_WIDTH - 160,
            pad,
            (120, 120, 120),
            13,
        )

    def _draw_upgrade_menu(self) -> None:
        """Draw the upgrade overlay."""
        # Semi-transparent background
        arcade.draw_lrbt_rectangle_filled(
            100,
            SCREEN_WIDTH - 100,
            80,
            SCREEN_HEIGHT - 80,
            (20, 20, 30, 210),
        )

        cx = SCREEN_WIDTH / 2
        top = SCREEN_HEIGHT - 120

        if self.sword_submenu_open:
            self._draw_sword_submenu(cx, top)
            return

        arcade.draw_text(
            "UPGRADE EQUIPMENT",
            cx,
            top,
            arcade.color.YELLOW,
            28,
            anchor_x="center",
        )
        arcade.draw_text(
            f"Available XP: {self.player.xp}",
            cx,
            top - 35,
            arcade.color.WHITE,
            18,
            anchor_x="center",
        )

        # Index 0: Sword entry
        y = top - 90
        selected = self.upgrade_selected == 0
        color = arcade.color.YELLOW if selected else arcade.color.WHITE
        su = self.sword_upgrades
        arcade.draw_text("Sword", 200, y, color, 20)
        stat_parts = [
            f"dmg:{su.stat_value('damage'):.0f}",
            f"rng:{su.stat_value('range'):.0f}",
            f"arc:{su.stat_value('arc'):.0f}",
        ]
        arcade.draw_text("  ".join(stat_parts), 200, y - 22, (160, 160, 160), 14)
        hint = "[ENTER] Open" if selected else ""
        arcade.draw_text(hint, SCREEN_WIDTH - 300, y, (80, 220, 80), 16)

        # Non-sword equipment items
        items = self._upgradable_items()
        for i, (slot, item) in enumerate(items):
            row_idx = i + 1
            y = top - 90 - row_idx * 70
            selected = row_idx == self.upgrade_selected
            color = arcade.color.YELLOW if selected else arcade.color.WHITE
            cost = item.upgrade_cost()
            can_afford = self.player.xp >= cost

            arcade.draw_text(
                f"{item.name} (Lv {item.level})",
                200,
                y,
                color,
                20,
            )

            stat_parts = []
            for stat_name in item.template.base_stats:
                val = item.stat(stat_name)
                stat_parts.append(f"{stat_name}: {val:.0f}")
            arcade.draw_text(
                "  ".join(stat_parts),
                200,
                y - 22,
                (160, 160, 160),
                14,
            )

            cost_color = (80, 220, 80) if can_afford else (180, 60, 60)
            cost_text = f"Upgrade: {cost} XP"
            if selected:
                cost_text += "  [ENTER]"
            arcade.draw_text(
                cost_text,
                SCREEN_WIDTH - 300,
                y,
                cost_color,
                16,
            )

        arcade.draw_text(
            "[TAB] Close",
            cx,
            100,
            (120, 120, 120),
            14,
            anchor_x="center",
        )

    def _draw_sword_submenu(self, cx: float, top: float) -> None:
        """Draw the sword upgrade sub-menu."""
        arcade.draw_text(
            "SWORD UPGRADES",
            cx,
            top,
            arcade.color.YELLOW,
            28,
            anchor_x="center",
        )
        arcade.draw_text(
            f"Available XP: {self.player.xp}",
            cx,
            top - 35,
            arcade.color.WHITE,
            18,
            anchor_x="center",
        )

        entries = self._sword_submenu_entries()
        su = self.sword_upgrades

        for i, (kind, entry_id) in enumerate(entries):
            y = top - 90 - i * 55
            selected = i == self.sword_submenu_selected
            color = arcade.color.YELLOW if selected else arcade.color.WHITE

            if kind == "stat":
                defn = SWORD_STAT_DEFS[entry_id]
                level = su.stat_levels.get(entry_id, 1)
                value = su.stat_value(entry_id)
                cost = su.stat_upgrade_cost(entry_id)
                can_afford = self.player.xp >= cost

                arcade.draw_text(
                    f"{defn.display_name} (Lv {level})",
                    200,
                    y,
                    color,
                    20,
                )
                arcade.draw_text(
                    f"Current: {value:.0f}  (+{defn.growth:.0f}/lv)",
                    200,
                    y - 20,
                    (160, 160, 160),
                    13,
                )
                cost_color = (80, 220, 80) if can_afford else (180, 60, 60)
                cost_text = f"{cost} XP"
                if selected:
                    cost_text += "  [ENTER]"
                arcade.draw_text(cost_text, SCREEN_WIDTH - 300, y, cost_color, 16)

            elif kind == "skill":
                skill_def = SWORD_SKILL_DEFS[entry_id]
                owned = su.has_skill(entry_id)

                label = skill_def.name
                if owned:
                    label += " (owned)"
                arcade.draw_text(label, 200, y, color, 20)
                arcade.draw_text(
                    skill_def.description,
                    200,
                    y - 20,
                    (160, 160, 160),
                    13,
                )

                if owned:
                    arcade.draw_text(
                        "Purchased",
                        SCREEN_WIDTH - 300,
                        y,
                        (100, 100, 100),
                        16,
                    )
                else:
                    can_afford = self.player.xp >= skill_def.cost
                    cost_color = (80, 220, 80) if can_afford else (180, 60, 60)
                    cost_text = f"{skill_def.cost} XP"
                    if selected:
                        cost_text += "  [ENTER]"
                    arcade.draw_text(
                        cost_text, SCREEN_WIDTH - 300, y, cost_color, 16
                    )

        arcade.draw_text(
            "[ESC] Back    [TAB] Close",
            cx,
            100,
            (120, 120, 120),
            14,
            anchor_x="center",
        )

    def _draw_swap_prompt(self) -> None:
        """Draw the item swap confirmation prompt."""
        drop = self.pending_swap
        existing = self.equipment.get(drop.item.slot)

        # Overlay
        arcade.draw_lrbt_rectangle_filled(
            200,
            SCREEN_WIDTH - 200,
            SCREEN_HEIGHT / 2 - 80,
            SCREEN_HEIGHT / 2 + 80,
            (20, 20, 30, 230),
        )

        cx = SCREEN_WIDTH / 2
        cy = SCREEN_HEIGHT / 2

        arcade.draw_text(
            "SWAP ITEM?",
            cx,
            cy + 50,
            arcade.color.YELLOW,
            24,
            anchor_x="center",
        )

        current_text = f"Current: {existing.name} (Lv {existing.level})" if existing else "Current: ---"
        new_text = f"Found: {drop.item.name} (Lv {drop.item.level})"

        arcade.draw_text(
            current_text, cx, cy + 10, (180, 180, 180), 16, anchor_x="center"
        )
        arcade.draw_text(
            new_text, cx, cy - 15, arcade.color.WHITE, 16, anchor_x="center"
        )
        arcade.draw_text(
            "[Y] Swap    [N] Keep current",
            cx,
            cy - 55,
            (120, 120, 120),
            14,
            anchor_x="center",
        )


# ======================================================================
# Helper: item drop on the ground
# ======================================================================


_item_texture_cache: dict = {}


def _get_item_texture(template_id: str) -> Optional[arcade.Texture]:
    if template_id not in _item_texture_cache:
        import os
        # Map template_id to sprite name: "basic_helmet" -> "item_helmet"
        sprite_name = "item_" + template_id.removeprefix("basic_")
        path = os.path.join(SPRITE_DIR, f"{sprite_name}.png")
        if os.path.exists(path):
            _item_texture_cache[template_id] = arcade.load_texture(path)
        else:
            _item_texture_cache[template_id] = None
    return _item_texture_cache[template_id]


class _ItemDrop:
    def __init__(self, x: float, y: float, item: Item) -> None:
        self.x = x
        self.y = y
        self.item = item
        self.picked_up = False
        self.declined = False
        self.texture = _get_item_texture(item.template_id)

    def draw(self) -> None:
        if self.texture is not None:
            arcade.draw_texture_rect(
                self.texture, arcade.XYWH(self.x, self.y, 24, 24)
            )
        else:
            color = SLOT_COLORS.get(self.item.slot, (200, 200, 200))
            arcade.draw_circle_filled(self.x, self.y, 8, color)
            arcade.draw_circle_outline(self.x, self.y, 12, color, 2)
