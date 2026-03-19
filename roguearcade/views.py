"""Game views: Menu, Game, Death screen, and Upgrade overlay."""

from __future__ import annotations

import math
import random
from typing import List, Optional

import arcade
import arcade.key as keys

from roguearcade.biomes import (
    HAZARD_RADIUS,
    biome_at,
    generate_landmarks,
    get_visible_hazards,
    player_hazard,
)
from roguearcade.constants import (
    EQUIPMENT_SLOTS,
    HAZARD_DAMAGE_TICK,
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
    choose_template,
    despawn_far_enemies,
    difficulty_at,
    spawn_enemies,
)
from roguearcade.items import (
    ENEMY_DROP_TABLE,
    ENCHANTMENT_DEFS,
    Equipment,
    ITEM_SETS,
    Item,
    ITEM_TEMPLATES,
    RARITY_DEFS,
    SWORD_SKILL_DEFS,
    SWORD_STAT_DEFS,
    SwordUpgrades,
    roll_curse,
    roll_enchantment,
    roll_rarity,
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

        # Biome / world systems
        self.landmarks: List[Landmark] = generate_landmarks()
        self.hazard_damage_timer: float = 0.0
        # For den landmarks: track active den waves
        self.active_den: Optional[Landmark] = None
        self.den_enemies_remaining: int = 0
        # Notification text (e.g., "Healed at shrine!")
        self.notification_text: str = ""
        self.notification_timer: float = 0.0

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

        # Apply hazard speed modifier
        hazard = player_hazard(self.player.x, self.player.y)
        if hazard is not None:
            self.player.speed_multiplier = hazard.speed_multiplier
        else:
            self.player.speed_multiplier = 1.0

        self.player.update(dt)

        # Clamp player to world bounds
        ws = WORLD_SIZE
        self.player.x = max(-ws, min(ws, self.player.x))
        self.player.y = max(-ws, min(ws, self.player.y))

        # Hazard damage (periodic ticks)
        if hazard is not None:
            self.hazard_damage_timer -= dt
            if self.hazard_damage_timer <= 0:
                self.player.take_hazard_damage(hazard.damage_per_second * HAZARD_DAMAGE_TICK)
                self.hazard_damage_timer = HAZARD_DAMAGE_TICK
        else:
            self.hazard_damage_timer = 0.0

        # Health regen (from set bonuses + enchantments)
        regen = self.equipment.total_regen_per_sec()
        if regen > 0:
            self.player.health = min(
                self.player.health + regen * dt, self.player.max_health
            )

        # Landmark interactions
        self._check_landmarks()

        # Notification timer
        if self.notification_timer > 0:
            self.notification_timer -= dt

        # Spawn / despawn enemies (biome-aware)
        current_biome = biome_at(self.player.x, self.player.y)
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            spawn_enemies(self.enemies, self.player.x, self.player.y,
                          current_biome.enemy_weights)
            despawn_far_enemies(self.enemies, self.player.x, self.player.y)
            self.spawn_timer = 0.5

        # Update enemies
        for enemy in self.enemies:
            proj = enemy.update(dt, self.player.x, self.player.y)
            if proj is not None:
                self.projectiles.append(proj)

            # Melee hit on player
            if enemy.can_melee(self.player.x, self.player.y, self.player.radius):
                dmg_taken = self.player.take_damage(enemy.damage)
                # Thorns reflect
                thorns_pct = self.equipment.total_thorns_pct()
                if thorns_pct > 0 and dmg_taken > 0:
                    enemy.take_damage(dmg_taken * thorns_pct)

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
                dmg_taken = self.player.take_damage(proj.damage)
                proj.alive = False
                # Thorns doesn't really apply to projectiles (no enemy to reflect to)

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
                # Track den wave kills
                if self.active_den is not None and enemy.is_den_spawn:
                    self.den_enemies_remaining -= 1
                    if self.den_enemies_remaining <= 0:
                        self._complete_den()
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

        # Update background color to match biome
        arcade.set_background_color(current_biome.bg_color)

        # Camera follow
        if self.camera is not None:
            self.camera.position = (self.player.x, self.player.y)

    def _try_drop_item(self, enemy: Enemy) -> None:
        if random.random() > ITEM_DROP_CHANCE:
            return

        # Prefer set items matching the enemy type; fall back to any non-sword
        set_candidates = ENEMY_DROP_TABLE.get(enemy.template_id, [])
        equipped_tids = {
            item.template_id for _, item in self.equipment.equipped_items()
        }
        candidates = [tid for tid in set_candidates if tid not in equipped_tids]
        if not candidates:
            # Fall back to generic items
            candidates = [
                tid for tid, tmpl in ITEM_TEMPLATES.items()
                if tmpl.slot != SLOT_SWORD and tid not in equipped_tids
            ]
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
        """Check if the player is near any unused landmark and trigger it."""
        if self.active_den is not None:
            return  # don't trigger landmarks during a den wave

        for lm in self.landmarks:
            if lm.used:
                continue
            dist = math.hypot(lm.x - self.player.x, lm.y - self.player.y)
            if dist < lm.defn.radius + self.player.radius:
                self._activate_landmark(lm)
                break

    def _activate_landmark(self, lm: Landmark) -> None:
        """Trigger a landmark's effect."""
        ltype = lm.defn.landmark_type

        if ltype == "shrine":
            # Full heal + cleanse one cursed item
            self.player.health = self.player.max_health
            cleansed = self.equipment.cleanse_one()
            lm.used = True
            if cleansed:
                self._show_notification(f"Shrine: Healed + cleansed {cleansed.name}!")
            else:
                self._show_notification("Shrine: Health restored!")

        elif ltype == "vault":
            # Drop 2-3 items with higher rarity chance
            lm.used = True
            num_drops = random.randint(2, 3)
            equipped_tids = {
                item.template_id for _, item in self.equipment.equipped_items()
            }
            candidates = [
                tid for tid, tmpl in ITEM_TEMPLATES.items()
                if tmpl.slot != SLOT_SWORD and tid not in equipped_tids
            ]
            diff = difficulty_at(lm.x, lm.y)
            for i in range(min(num_drops, len(candidates))):
                tid = random.choice(candidates)
                candidates.remove(tid)
                item = Item(
                    template_id=tid, level=1,
                    rarity=roll_rarity(diff + 2),  # vault items have boosted rarity
                    enchantment=roll_enchantment(),
                )
                offset_angle = random.uniform(0, 2 * math.pi)
                ox = lm.x + math.cos(offset_angle) * 30
                oy = lm.y + math.sin(offset_angle) * 30
                self.item_drops.append(_ItemDrop(ox, oy, item))
            self._show_notification("Vault: Treasure found!")

        elif ltype == "den":
            # Spawn a wave of enemies around the den
            lm.used = True
            self.active_den = lm
            wave_size = random.randint(6, 10)
            self.den_enemies_remaining = wave_size
            diff = difficulty_at(lm.x, lm.y)
            biome = biome_at(lm.x, lm.y)
            for _ in range(wave_size):
                angle = random.uniform(0, 2 * math.pi)
                d = random.uniform(60, 120)
                ex = lm.x + math.cos(angle) * d
                ey = lm.y + math.sin(angle) * d
                tid = choose_template(diff, biome.enemy_weights)
                enemy = Enemy(tid, ex, ey, diff)
                enemy.is_den_spawn = True
                self.enemies.append(enemy)
            self._show_notification("Monster Den: Defeat all enemies!")

    def _complete_den(self) -> None:
        """Called when all den wave enemies are defeated."""
        den = self.active_den
        self.active_den = None
        if den is None:
            return
        # Guaranteed item drop
        equipped_tids = {
            item.template_id for _, item in self.equipment.equipped_items()
        }
        candidates = [
            tid for tid, tmpl in ITEM_TEMPLATES.items()
            if tmpl.slot != SLOT_SWORD and tid not in equipped_tids
        ]
        if candidates:
            tid = random.choice(candidates)
            diff = difficulty_at(den.x, den.y)
            item = Item(
                template_id=tid,
                level=max(1, int(math.hypot(den.x, den.y) / 1000)),
                rarity=roll_rarity(diff + 1),  # den rewards slightly boosted rarity
                enchantment=roll_enchantment(),
            )
            self.item_drops.append(_ItemDrop(den.x, den.y, item))
        # Bonus XP
        bonus = int(50 * max(1, math.hypot(den.x, den.y) / 1000))
        self.player.xp += bonus
        self.total_xp_earned += bonus
        self._show_notification(f"Den cleared! +{bonus} XP")

    def _show_notification(self, text: str) -> None:
        self.notification_text = text
        self.notification_timer = 3.0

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

        # Hazard zones
        self._draw_hazards()

        # Landmarks
        self._draw_landmarks()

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

        # Notification
        if self.notification_timer > 0:
            alpha = min(255, int(255 * min(1.0, self.notification_timer)))
            arcade.draw_text(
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

        # Draw biome ground tint per cell
        for gx in range(left, int(view_right) + spacing, spacing):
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
            arcade.draw_circle_filled(hx, hy, HAZARD_RADIUS, hdef.color)
            # Inner detail
            inner_color = (hdef.color[0], hdef.color[1], hdef.color[2],
                           min(255, hdef.color[3] + 40))
            arcade.draw_circle_filled(hx, hy, HAZARD_RADIUS * 0.5, inner_color)

    def _draw_landmarks(self) -> None:
        """Draw landmarks visible in the viewport."""
        cam = self.camera
        if cam is None:
            return
        vl = cam.position.x - SCREEN_WIDTH / 2 - 60
        vb = cam.position.y - SCREEN_HEIGHT / 2 - 60
        vr = cam.position.x + SCREEN_WIDTH / 2 + 60
        vt = cam.position.y + SCREEN_HEIGHT / 2 + 60

        for lm in self.landmarks:
            if lm.x < vl or lm.x > vr or lm.y < vb or lm.y > vt:
                continue
            defn = lm.defn
            if lm.used:
                # Greyed out
                color = (80, 80, 80)
                outline = (60, 60, 60)
            else:
                color = defn.color
                outline = (
                    min(255, color[0] + 40),
                    min(255, color[1] + 40),
                    min(255, color[2] + 40),
                )

            # Draw landmark structure
            r = defn.radius
            # Base platform
            arcade.draw_circle_filled(lm.x, lm.y, r, (*color, 60))
            arcade.draw_circle_outline(lm.x, lm.y, r, outline, 2)

            # Icon based on type
            if defn.landmark_type == "shrine":
                # Cross shape
                arcade.draw_lrbt_rectangle_filled(
                    lm.x - 3, lm.x + 3, lm.y - 12, lm.y + 12, color)
                arcade.draw_lrbt_rectangle_filled(
                    lm.x - 10, lm.x + 10, lm.y - 3, lm.y + 3, color)
            elif defn.landmark_type == "vault":
                # Chest shape
                arcade.draw_lrbt_rectangle_filled(
                    lm.x - 12, lm.x + 12, lm.y - 8, lm.y + 8, color)
                arcade.draw_lrbt_rectangle_filled(
                    lm.x - 12, lm.x + 12, lm.y + 2, lm.y + 8,
                    (min(255, color[0] + 20), min(255, color[1] + 20), min(255, color[2] + 20)))
                arcade.draw_lrbt_rectangle_filled(
                    lm.x - 3, lm.x + 3, lm.y - 2, lm.y + 4, outline)
            elif defn.landmark_type == "den":
                # Skull-like shape
                arcade.draw_circle_filled(lm.x, lm.y + 4, 10, color)
                arcade.draw_lrbt_rectangle_filled(
                    lm.x - 6, lm.x + 6, lm.y - 10, lm.y - 2, color)
                # Eyes
                eye_color = (40, 40, 40) if not lm.used else (60, 60, 60)
                arcade.draw_circle_filled(lm.x - 4, lm.y + 6, 3, eye_color)
                arcade.draw_circle_filled(lm.x + 4, lm.y + 6, 3, eye_color)

            # Label
            if not lm.used:
                arcade.draw_text(
                    defn.name,
                    lm.x,
                    lm.y + r + 8,
                    color,
                    10,
                    anchor_x="center",
                    anchor_y="center",
                )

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

        # Biome name
        current_biome = biome_at(self.player.x, self.player.y)
        arcade.draw_text(
            current_biome.name,
            bx,
            by - 92,
            current_biome.grid_color,
            13,
        )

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
                    # Use rarity color
                    color = item.rarity_color
                    label = f"{slot.capitalize()}: {item.display_name} Lv{item.level}"
                    # Append enchantment/curse markers
                    extras = []
                    if item.enchantment:
                        extras.append(f"[{ENCHANTMENT_DEFS[item.enchantment].name}]")
                    if item.cursed:
                        extras.append("[Cursed]")
                    if extras:
                        label += " " + " ".join(extras)
                else:
                    color = (100, 100, 100)
                    label = f"{slot.capitalize()}: ---"
            ey -= 22
            arcade.draw_text(label, SCREEN_WIDTH - 300, ey, color, 12)

        # Set bonuses
        active_sets = self.equipment.active_set_bonuses()
        set_counts = self.equipment.set_piece_counts()
        if set_counts:
            ey -= 10
            for sid, count in set_counts.items():
                if sid in ITEM_SETS:
                    sdef = ITEM_SETS[sid]
                    active = sid in active_sets
                    sc = sdef.color if active else (100, 100, 100)
                    status = "ACTIVE" if active else f"{count}/{sdef.pieces_required}"
                    label = f"{sdef.name} ({status})"
                    ey -= 18
                    arcade.draw_text(label, SCREEN_WIDTH - 300, ey, sc, 11)
                    if active:
                        ey -= 14
                        arcade.draw_text(
                            f"  {sdef.bonus_description}",
                            SCREEN_WIDTH - 300, ey, (140, 200, 140), 10
                        )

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
            color = arcade.color.YELLOW if selected else item.rarity_color
            cost = item.upgrade_cost()
            can_afford = self.player.xp >= cost

            # Name with rarity and markers
            name_label = f"{item.display_name} (Lv {item.level})"
            arcade.draw_text(name_label, 200, y, color, 20)

            # Rarity label
            rarity_label = f"[{item.rarity_def.name}]"
            extras = []
            if item.enchantment:
                edef = ENCHANTMENT_DEFS[item.enchantment]
                extras.append(f"[{edef.name}: {edef.description}]")
            if item.cursed and item.curse_penalty:
                extras.append(f"[Curse: {item.curse_penalty.description}]")
            info_text = f"{rarity_label}  " + "  ".join(extras)

            stat_parts = []
            for stat_name in item.template.base_stats:
                val = item.stat(stat_name)
                stat_parts.append(f"{stat_name}: {val:.0f}")
            arcade.draw_text(
                "  ".join(stat_parts) + "    " + info_text,
                200,
                y - 22,
                (160, 160, 160),
                12,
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
        new_item = drop.item

        # Overlay
        arcade.draw_lrbt_rectangle_filled(
            150,
            SCREEN_WIDTH - 150,
            SCREEN_HEIGHT / 2 - 100,
            SCREEN_HEIGHT / 2 + 100,
            (20, 20, 30, 230),
        )

        cx = SCREEN_WIDTH / 2
        cy = SCREEN_HEIGHT / 2

        arcade.draw_text(
            "SWAP ITEM?",
            cx,
            cy + 75,
            arcade.color.YELLOW,
            24,
            anchor_x="center",
        )

        # Current item
        if existing:
            cur_color = existing.rarity_color
            current_text = f"Current: {existing.display_name} (Lv {existing.level}) [{existing.rarity_def.name}]"
        else:
            cur_color = (180, 180, 180)
            current_text = "Current: ---"
        arcade.draw_text(
            current_text, cx, cy + 35, cur_color, 15, anchor_x="center"
        )

        # New item
        new_color = new_item.rarity_color
        new_text = f"Found: {new_item.display_name} (Lv {new_item.level}) [{new_item.rarity_def.name}]"
        arcade.draw_text(
            new_text, cx, cy + 10, new_color, 15, anchor_x="center"
        )

        # Show enchantment/curse details for new item
        details = []
        if new_item.enchantment:
            edef = ENCHANTMENT_DEFS[new_item.enchantment]
            details.append(f"{edef.name}: {edef.description}")
        if new_item.cursed and new_item.curse_penalty:
            details.append(f"CURSED: {new_item.curse_penalty.description}")
        if details:
            detail_text = "  |  ".join(details)
            detail_color = (200, 60, 60) if new_item.cursed else (160, 160, 160)
            arcade.draw_text(
                detail_text, cx, cy - 15, detail_color, 13, anchor_x="center"
            )

        # Stat comparison
        if existing:
            stat_parts = []
            for stat_name in new_item.template.base_stats:
                old_val = existing.stat(stat_name)
                new_val = new_item.stat(stat_name)
                diff_val = new_val - old_val
                sign = "+" if diff_val >= 0 else ""
                stat_parts.append(f"{stat_name}: {new_val:.0f} ({sign}{diff_val:.0f})")
            arcade.draw_text(
                "  ".join(stat_parts), cx, cy - 40,
                (140, 140, 140), 12, anchor_x="center"
            )

        arcade.draw_text(
            "[Y] Swap    [N] Keep current",
            cx,
            cy - 75,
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
        # Try exact match first: "basic_helmet" -> "item_helmet"
        # Then try stripping set prefix: "bone_helmet" -> "item_helmet"
        base_name = template_id.removeprefix("basic_")
        for prefix in ("bone_", "slime_", "shadow_", "hunter_"):
            base_name = base_name.removeprefix(prefix)
            # Only strip one prefix, then stop
            if base_name != template_id.removeprefix("basic_"):
                break
        # Re-derive: strip known prefixes from template_id to get the slot-based name
        slot_name = template_id
        for prefix in ("basic_", "bone_", "slime_", "shadow_", "hunter_"):
            if template_id.startswith(prefix):
                slot_name = template_id[len(prefix):]
                break
        sprite_name = "item_" + slot_name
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
        # Rarity-colored outline ring
        rcolor = self.item.rarity_color
        arcade.draw_circle_outline(self.x, self.y, 14, rcolor, 2)

        if self.texture is not None:
            arcade.draw_texture_rect(
                self.texture, arcade.XYWH(self.x, self.y, 24, 24)
            )
        else:
            color = SLOT_COLORS.get(self.item.slot, (200, 200, 200))
            arcade.draw_circle_filled(self.x, self.y, 8, color)

        # Cursed indicator (red inner glow)
        if self.item.cursed:
            arcade.draw_circle_filled(self.x, self.y, 6, (200, 40, 40, 80))
