"""Player entity."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import arcade

from roguearcade.constants import (
    ABILITY_SLOTS,
    ICE_TRACTION,
    EQUIPMENT_SLOTS,
    HOTBAR_SLOTS,
    HOTBAR_STACK,
    PICKUP_RADIUS,
    PLAYER_COLOR,
    PLAYER_MAX_HEALTH,
    PLAYER_MAX_SPEED,
    PLAYER_RADIUS,
    PLAYER_SPEED,
    SLOT_ARMOR,
    SLOT_BELT,
    SLOT_CLOAK,
    SLOT_FEET,
    SLOT_HELMET,
    SLOT_LEGS,
    SLOT_NECKLACE,
    SLOT_RING,
    SLOT_RING2,
    SLOT_SHOULDERPADS,
    SLOT_SWORD,
)
from roguearcade.buffs import ActiveBuff
from roguearcade.consumables import CONSUMABLE_DEFS
from roguearcade.perks import PERK_DEFS, xp_to_next_level
from roguearcade.items import Equipment, Item, SwordUpgrades
from roguearcade.combat import SwordAttack
from roguearcade.sprites import equip_sprite, get_sprite
from roguearcade import audio
from roguearcade.abilities import ABILITY_DEFS, ACTIVE, OwnedAbility
from roguearcade.effects import (
    CastEvent,
    DamagedEvent,
    Effect,
    HitEvent,
    KillEvent,
    SwingEvent,
    TickEvent,
    UseEvent,
    stat_add,
    stat_mult,
    trigger,
)

if TYPE_CHECKING:
    from roguearcade.enemies import Enemy


# Equipment overlays (equip_<slot>.png) share the player sprite's grid, so they
# are drawn over the body in the same rect.  The cloak goes behind the body.
_EQUIP_BEHIND = (SLOT_CLOAK,)
_EQUIP_FRONT = (
    SLOT_LEGS, SLOT_FEET, SLOT_ARMOR, SLOT_BELT, SLOT_NECKLACE,
    SLOT_SHOULDERPADS, SLOT_HELMET, SLOT_RING, SLOT_RING2,
)


class Player:
    """The player character."""

    def __init__(self, equipment: Equipment, sword_upgrades: SwordUpgrades) -> None:
        # Position (world coords, start at origin)
        self.x: float = 0.0
        self.y: float = 0.0
        self.radius: float = PLAYER_RADIUS

        # Equipment (shared reference — sword persists across runs)
        self.equipment: Equipment = equipment
        self.sword_upgrades: SwordUpgrades = sword_upgrades

        # Buffs and perks feed active_effects(), which max_health reads below,
        # so they must exist before the stats are set
        self.buffs: Dict[str, ActiveBuff] = {}  # buff id -> active buff
        self.perks: Dict[str, int] = {}  # perk id -> stacks
        # Abilities in slot order (slot i is cast with ABILITY_KEY_LABELS[i])
        self.abilities: List[OwnedAbility] = []
        # Attachments of continuous passive abilities (ability id -> Orbiter / Aura)
        self.attachments: Dict[str, Any] = {}
        # Per-effect scratch state (keyed by id of the effect's params)
        self.effect_state: Dict[int, Dict[str, Any]] = {}
        # World objects produced by effects this frame (drained by GameView)
        self._outbox: List[Any] = []

        # Stats
        self.base_max_health: float = PLAYER_MAX_HEALTH
        self.health: float = self.max_health
        self.base_speed: float = PLAYER_SPEED

        # XP (spendable) and in-run level (from XP earned, see perks.py)
        self.xp: int = 0
        self.level: int = 1
        self.level_xp: float = 0.0  # level XP earned toward the next level

        # Movement input state
        self.move_up = False
        self.move_down = False
        self.move_left = False
        self.move_right = False

        # Current sword swing (None when not attacking)
        self.attack: Optional[SwordAttack] = None

        # Dash (ability): velocity replaces WASD movement while dash_timer runs
        self.dash_timer: float = 0.0
        self.dash_vx: float = 0.0
        self.dash_vy: float = 0.0

        # Invincibility timer after being hit (seconds)
        self.invincible_timer: float = 0.0
        self.invincible_duration: float = 0.5

        # Speed multiplier (e.g., reduced by hazards)
        self.speed_multiplier: float = 1.0
        # Velocity; on slippery ground (set by GameView) it eases toward the
        # input instead of following it at once, so the player slides
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.slippery: bool = False

        # Consumable hotbar: each slot is [consumable_id, count] or None
        self.hotbar: List[Optional[List[Any]]] = [None] * HOTBAR_SLOTS

        # Sprite
        self.texture: arcade.Texture | None = get_sprite("player")

    # ------------------------------------------------------------------
    # Derived stats
    # ------------------------------------------------------------------

    def active_effects(self) -> List[Effect]:
        """Every effect currently applying to the player."""
        effects = self.equipment.active_effects() + self.sword_upgrades.active_effects()
        for buff in self.buffs.values():
            effects.extend(buff.defn.effects)
        for perk_id, stacks in self.perks.items():
            effects.extend(PERK_DEFS[perk_id].effects * stacks)
        for owned in self.abilities:
            effects.extend(owned.defn.effects_at(owned.level))
        return effects

    # ------------------------------------------------------------------
    # Leveling and perks
    # ------------------------------------------------------------------

    @property
    def xp_to_next_level(self) -> int:
        return xp_to_next_level(self.level)

    def add_level_xp(self, amount: float) -> int:
        """Count level XP toward leveling.  Returns the number of levels gained."""
        self.level_xp += amount
        gained = 0
        while self.level_xp >= self.xp_to_next_level:
            self.level_xp -= self.xp_to_next_level
            self.level += 1
            gained += 1
        return gained

    def add_perk(self, perk_id: str) -> None:
        self.perks[perk_id] = self.perks.get(perk_id, 0) + 1

    # ------------------------------------------------------------------
    # Abilities
    # ------------------------------------------------------------------

    def ability(self, ability_id: str) -> Optional[OwnedAbility]:
        return next((a for a in self.abilities if a.ability_id == ability_id), None)

    def learn_ability(self, ability_id: str) -> None:
        """Learn a new ability into the next free slot, or level up an owned one."""
        owned = self.ability(ability_id)
        if owned is None:
            if len(self.abilities) >= ABILITY_SLOTS:
                return
            owned = OwnedAbility(ability_id)
            self.abilities.append(owned)
        else:
            owned.level = min(owned.level + 1, owned.defn.max_level)
        defn = ABILITY_DEFS[ability_id]
        if defn.attachment is not None:
            self.attachments[ability_id] = defn.attachment(defn.params_at(owned.level))

    def cast_ability(self, slot: int, x: float, y: float, enemies: List["Enemy"]) -> bool:
        """Cast the active ability in *slot* toward (x, y).  Returns True if it was cast."""
        if not 0 <= slot < len(self.abilities):
            return False
        owned = self.abilities[slot]
        if owned.defn.kind != ACTIVE or owned.cooldown > 0:
            return False
        return self._cast(owned, x, y, enemies)

    def _cast(self, owned: OwnedAbility, x: float, y: float, enemies: List["Enemy"]) -> bool:
        event = CastEvent(self, x, y, enemies)
        trigger(owned.defn.effects_at(owned.level), "on_cast", event)
        if event.cancelled:
            return False
        audio.play(owned.defn.sound)
        cooldown_mult = stat_mult(self.active_effects(), "cooldown")
        owned.cooldown = owned.defn.cooldown_at(owned.level) * cooldown_mult
        owned.cooldown_total = owned.cooldown
        return True

    def update_abilities(self, dt: float, enemies: List["Enemy"]) -> None:
        """Tick cooldowns, auto-cast ready passives and update attachments."""
        for owned in self.abilities:
            owned.cooldown = max(0.0, owned.cooldown - dt)
            if owned.defn.auto_casts and owned.cooldown <= 0:
                if not self._cast(owned, self.x, self.y, enemies):
                    owned.cooldown = 0.25  # nothing in range: look again shortly
        for attachment in self.attachments.values():
            attachment.update(dt, self, enemies)

    def dash(self, angle: float, distance: float, duration: float) -> None:
        """Move *distance* along *angle* over *duration* seconds, invulnerable."""
        speed = distance / duration
        self.dash_vx, self.dash_vy = math.cos(angle) * speed, math.sin(angle) * speed
        self.dash_timer = duration
        self.invincible_timer = max(self.invincible_timer, duration + 0.1)

    def stat(self, name: str, base: float = 0.0) -> float:
        """(base + item stats + additive effects) * multiplicative effects."""
        effects = self.active_effects()
        total = base + self.equipment.total_stat(name) + stat_add(effects, name)
        return total * stat_mult(effects, name)

    @property
    def max_health(self) -> float:
        return self.stat("max_health", self.base_max_health)

    @property
    def speed(self) -> float:
        """Movement speed, capped at PLAYER_MAX_SPEED (hazards slow on top of this)."""
        return min(self.stat("speed", self.base_speed), PLAYER_MAX_SPEED)

    @property
    def armor(self) -> float:
        return self.stat("armor")

    @property
    def attack_damage(self) -> float:
        """Current sword damage (used by swings and damage-scaled effects)."""
        return self.stat("damage", self.sword_upgrades.stat_value("damage"))

    @property
    def attack_range(self) -> float:
        return self.stat("range", self.sword_upgrades.stat_value("range"))

    @property
    def attack_arc(self) -> float:
        return self.stat("arc", self.sword_upgrades.stat_value("arc"))

    def stat_snapshot(self) -> Dict[str, float]:
        """Derived stats shown in the inventory and item comparisons (see DISPLAY_STATS)."""
        return {
            "max_health": self.max_health,
            "armor": self.armor,
            "speed": self.speed,
            "damage": self.attack_damage,
            "range": self.attack_range,
            "arc": self.attack_arc,
            "pickup_radius": self.pickup_radius,
        }

    @property
    def vision_bonus(self) -> float:
        """Extra sight radius in dark areas (the ``vision`` stat)."""
        return self.stat("vision")

    @property
    def pickup_radius(self) -> float:
        """Reach beyond the player's radius for picking up drops."""
        return self.stat("pickup_radius", PICKUP_RADIUS)

    @property
    def is_moving(self) -> bool:
        moving = (self.move_up != self.move_down) or (self.move_left != self.move_right)
        return moving and self.speed_multiplier > 0

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def auto_attack(self, enemies: List["Enemy"]) -> None:
        """Swing at the nearest enemy within sword reach (the sword attacks on its own)."""
        if self.attack is not None and self.attack.alive:
            return  # already swinging
        reach = self.attack_range
        best, best_gap = None, 0.0
        for e in enemies:
            if not e.alive or e.untargetable or e.ally:
                continue
            gap = math.hypot(e.x - self.x, e.y - self.y) - e.radius
            if gap <= reach and (best is None or gap < best_gap):
                best, best_gap = e, gap
        if best is not None:
            self.start_attack(best.x, best.y)

    def start_attack(self, target_x: float, target_y: float) -> None:
        """Begin a sword swing aimed at (target_x, target_y) in world coords."""
        if self.attack is not None and self.attack.alive:
            return  # already swinging

        sword = self.equipment.get(SLOT_SWORD)
        if sword is None:
            return

        angle = math.atan2(target_y - self.y, target_x - self.x)
        audio.play("swing", 0.5)
        swing = SwingEvent(self, arc=self.attack_arc, damage=self.attack_damage)
        trigger(self.active_effects(), "on_swing", swing)
        self.attack = SwordAttack(
            cx=self.x,
            cy=self.y,
            angle=angle,
            damage=swing.damage,
            reach=self.attack_range,
            arc_degrees=swing.arc,
        )

    def take_damage(self, raw_damage: float, attacker: Optional["Enemy"] = None) -> float:
        """Apply damage reduced by armor and scaled by damage_taken effects.

        *attacker* is the enemy that dealt the hit (None for projectiles and
        area damage).  Returns actual damage taken.
        """
        if self.invincible_timer > 0:
            return 0
        reduced = max(1, raw_damage - self.armor)
        reduced *= stat_mult(self.active_effects(), "damage_taken")
        if reduced <= 0:
            return 0  # fully negated (e.g. invulnerability buff)
        self.health -= reduced
        audio.play("player_hurt")
        self.invincible_timer = self.invincible_duration
        trigger(self.active_effects(), "on_damaged", DamagedEvent(self, attacker, reduced))
        return reduced

    def heal(self, amount: float) -> None:
        self.health = min(self.health + amount, self.max_health)

    def modify_hit_damage(
        self, enemy: "Enemy", damage: float, enemies: List["Enemy"]
    ) -> HitEvent:
        """Let before_hit effects (Executioner, crits) adjust a sword hit.

        Returns the event: its ``damage`` is final, ``crit`` tells if it crit.
        """
        event = HitEvent(self, enemy, damage, enemies)
        trigger(self.active_effects(), "before_hit", event)
        return event

    def on_hit(self, enemy: "Enemy", damage: float, enemies: List["Enemy"]) -> None:
        """Notify effects that the sword hit *enemy* for *damage*."""
        trigger(self.active_effects(), "on_hit", HitEvent(self, enemy, damage, enemies))

    def on_kill(self, enemy: "Enemy", enemies: List["Enemy"]) -> None:
        """Notify effects that *enemy* died."""
        trigger(self.active_effects(), "on_kill", KillEvent(self, enemy, enemies))

    def take_hazard_damage(self, raw_damage: float) -> float:
        """Apply environmental hazard damage (ignores invincibility frames, reduced by armor)."""
        reduced = max(1, raw_damage - self.armor * 0.5)
        reduced *= stat_mult(self.active_effects(), "damage_taken")
        self.health -= reduced
        return reduced

    # ------------------------------------------------------------------
    # Buffs, world output, consumables
    # ------------------------------------------------------------------

    def add_buff(self, buff_id: str, duration: float) -> None:
        """Apply a timed buff; re-applying refreshes the longer duration."""
        active = self.buffs.get(buff_id)
        if active is None:
            self.buffs[buff_id] = ActiveBuff(buff_id, duration)
        else:
            active.remaining = max(active.remaining, duration)

    def emit(self, obj: Any) -> None:
        """Hand a world object (explosion, patch, ally, beam) to GameView."""
        self._outbox.append(obj)

    def take_outbox(self) -> List[Any]:
        out, self._outbox = self._outbox, []
        return out

    def add_consumable(self, consumable_id: str) -> bool:
        """Put a consumable on the hotbar.  Returns False if there is no room."""
        for slot in self.hotbar:
            if slot is not None and slot[0] == consumable_id and slot[1] < HOTBAR_STACK:
                slot[1] += 1
                return True
        for i, slot in enumerate(self.hotbar):
            if slot is None:
                self.hotbar[i] = [consumable_id, 1]
                return True
        return False

    def use_hotbar(self, index: int) -> Optional[str]:
        """Use the consumable in hotbar slot *index*.  Returns its id, or None."""
        if not 0 <= index < len(self.hotbar) or self.hotbar[index] is None:
            return None
        consumable_id, count = self.hotbar[index]
        trigger(CONSUMABLE_DEFS[consumable_id].effects, "on_use", UseEvent(self))
        self.hotbar[index] = [consumable_id, count - 1] if count > 1 else None
        return consumable_id

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def update(self, dt: float) -> None:
        # Movement (a dash overrides WASD)
        if self.dash_timer > 0:
            step = min(dt, self.dash_timer)
            self.x += self.dash_vx * step
            self.y += self.dash_vy * step
            self.dash_timer -= dt
        else:
            dx = int(self.move_right) - int(self.move_left)
            dy = int(self.move_up) - int(self.move_down)
            length = math.hypot(dx, dy)
            if length > 0:
                dx /= length
                dy /= length
            target_vx = dx * self.speed * self.speed_multiplier
            target_vy = dy * self.speed * self.speed_multiplier
            if self.slippery:
                k = min(1.0, ICE_TRACTION * dt)
                self.vx += (target_vx - self.vx) * k
                self.vy += (target_vy - self.vy) * k
            else:
                self.vx, self.vy = target_vx, target_vy
            self.x += self.vx * dt
            self.y += self.vy * dt

        # Attack
        if self.attack is not None:
            self.attack.update(dt, self.x, self.y)
            if not self.attack.alive:
                self.attack = None

        # Invincibility cooldown
        if self.invincible_timer > 0:
            self.invincible_timer -= dt

        # Buff timers
        for bid, buff in list(self.buffs.items()):
            buff.remaining -= dt
            if buff.remaining <= 0:
                del self.buffs[bid]

        # Per-frame effects (e.g. regeneration)
        trigger(self.active_effects(), "on_tick", TickEvent(self, dt))

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw(self) -> None:
        # Flash when invincible
        is_flash = self.invincible_timer > 0 and int(self.invincible_timer * 10) % 2 == 0

        if self.texture is not None:
            if is_flash:
                # Draw white flash by drawing a white circle behind
                arcade.draw_circle_filled(self.x, self.y, self.radius, (255, 255, 255, 120))
            self._draw_equipment(_EQUIP_BEHIND)
            arcade.draw_texture_rect(self.texture, self._sprite_rect(), pixelated=True)
            self._draw_equipment(_EQUIP_FRONT)
        else:
            color = (255, 255, 255) if is_flash else PLAYER_COLOR
            arcade.draw_circle_filled(self.x, self.y, self.radius, color)

        # One ring per active buff, in the buff's color
        for i, buff in enumerate(self.buffs.values()):
            arcade.draw_circle_outline(
                self.x, self.y, self.radius + 6 + i * 5, (*buff.defn.color, 200), 3
            )

        # Sword swing
        if self.attack is not None:
            self.attack.draw()

    def _sprite_rect(self) -> arcade.Rect:
        size = self.radius * 2.5
        return arcade.XYWH(self.x, self.y, size, size)

    def _draw_equipment(self, slots) -> None:
        """Draw the overlays of the equipped items in ``slots`` on the player model."""
        rect = self._sprite_rect()
        for slot in slots:
            if self.equipment.get(slot) is None:
                continue
            tex = equip_sprite(slot)
            if tex is not None:
                arcade.draw_texture_rect(tex, rect, pixelated=True)

    def draw_health_bar(self) -> None:
        """Draw health bar above player."""
        bar_w = 80
        bar_h = 8
        bx = self.x - bar_w / 2
        by = self.y + self.radius + 8
        # Background
        arcade.draw_lrbt_rectangle_filled(bx, bx + bar_w, by, by + bar_h, (60, 60, 60))
        # Fill
        ratio = max(0, self.health / self.max_health)
        arcade.draw_lrbt_rectangle_filled(
            bx, bx + bar_w * ratio, by, by + bar_h, (220, 40, 40)
        )
