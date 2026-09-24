# Roguearcade - Extension Ideas

## Enemies

- **Boss enemies**: Every 2000 px from origin, spawn a boss with unique attack patterns (charge attack, AoE slam, minion summon). Drop guaranteed rare loot.
- **Enemy variants**: Elite versions of existing enemies with a glow effect, extra stats, and a guaranteed item drop.
- **Swarm enemies**: Tiny enemies (rats, insects) that spawn in packs of 10-15 with very low HP but overwhelm through numbers.
- **Mimic**: An enemy disguised as an item drop that attacks when the player approaches.
- **Necromancer**: Ranged enemy that resurrects nearby dead enemies as weaker versions.

## Combat & Abilities

- **Dash / dodge roll**: Short invincible dash on spacebar with a cooldown. Could be upgradeable (distance, cooldown, damage trail).
- **Secondary weapon slot**: Allow a secondary weapon (dagger for speed, hammer for AoE, spear for range) with right-click, each with different swing patterns.
- **Sword skills tree**: Expand beyond lifesteal:
  - **Cleave**: Attacks hit in a full 360 arc.
  - **Crit chance**: Percentage chance for double damage with a screen flash.
  - **Knockback**: Push enemies away on hit.
  - **Chain lightning**: Damage jumps to a nearby enemy on kill.
  - **Spin attack**: Hold attack to charge a 360 spin that costs HP.
- **Combo system**: Successive hits within a window build a combo multiplier for XP and damage.
- **Parry / block**: Timed button press when an enemy attacks to reflect damage and stun the enemy briefly.


## Progression & Meta

- **Unlockable characters**: Each with a unique starting weapon and passive ability (e.g., a mage with projectile attacks, a rogue with stealth).
- **Persistent currency**: Earn gold that persists across runs (alongside sword upgrades) to buy permanent passive buffs from a shop at spawn.
- **Prestige system**: After reaching a distance milestone, reset sword upgrades for a permanent multiplier.

## Quality of Life & UI

- **Damage numbers**: Floating numbers on hit showing damage dealt, color-coded for crits or lifesteal.
- **Kill effects**: Small particle explosions or screen flash when enemies die.
- **Settings menu**: Volume sliders, keybind remapping, resolution options.
- **Inventory screen**: Visual grid showing all equipped items with detailed stat tooltips.

## Multiplayer & Social

- **Leaderboard**: Online high scores for distance, kills, and survival time.

## World Events

- **Blood moon**: Periodic event (every 5 minutes) where enemy spawn rate doubles and all enemies gain a speed boost for 30 seconds. Bonus XP during the event.
- **Treasure goblin**: Rare fast-moving enemy that drops a shower of items if killed before it escapes.
- **Portal event**: A rift opens leading to a small challenge arena; survive the waves for a guaranteed rare drop.

## Visual Polish

- **Directional lighting**: Light emanates from the player, casting shadows from enemies and landmarks.
- **Weather effects**: Rain, snow, or dust storms in different biomes, with optional gameplay effects (rain = slippery movement).
- **Trail effects**: Player leaves footprints or a fading trail; sword swings leave colored arcs that linger briefly.
- **Enemy death animations**: Enemies fade, dissolve, or shatter instead of disappearing instantly.
- **Day/night cycle**: Gradually shift ambient lighting; nighttime increases enemy spawn rates and activates special nocturnal enemies.

# Player model
- A player model so you can see all the equipped items on the model

# small tweaks
- if you pick up new items you see the effect of the items and your currently equipped one
# Abilities (backlog)
The starter set is implemented (see `abilities.py`): Dash, Fireball, Ground Slam, Frost Nova, Chain Lightning, Bone Army, War Cry, Orbiting Blades, Immolation, Thunderstrike.

- **Meteor**: delayed impact at the cursor with a telegraph ring, leaves a lava patch. Needs `Explosion(delay=...)`.
- **Blink Strike**: teleport to the cursor and damage enemies at the landing spot.
- **Whirlwind**: spin for 1.5s, hitting everything around you while you move (a temporary `Aura`).
- **Guardian Shield** (passive): blocks one hit every N seconds. Needs a `before_damaged` hook.
- **Spirit Arrows** (passive, auto): homing arrows at the nearest enemy.
- **Frost Aura / Vampiric Aura** (passive): slow nearby enemies, or heal per enemy in the aura.
- **Sentry Totem**: place a turret that shoots player projectiles for 10s.
- **Poison Cloud**: a lingering ground patch with stacking poison.
- **Time Warp**: slow all enemies and projectiles on screen for 3s.
- **Magnet Pulse**: pull all drops on screen to you and knock enemies back.
- **Mirror Image**: a decoy that enemies target for a few seconds.
- **Ricochet Dagger**: a projectile that bounces between enemies.
- **Healing Pulse**: heal a % of max HP and cleanse hazard slows.
- Items or unique affixes that modify abilities (e.g. "Fireball explodes twice").
- Ability evolutions at max level combined with a matching perk.

# From the September 2026 review (not picked yet)
- **Progression rebalance**: sword damage grows linearly (+3/level at level^1.4 cost) while enemy HP doubles every 1000 px, so the graveyard and lava are effectively out of reach (a lava skeleton has ~7,200 HP). Make sword damage compound (e.g. +6%/level), soften `DIFFICULTY_HP_SCALE` (~1.7), and give rarer items % damage.
- **Game feel pack**: floating damage numbers, hit flash, knockback on every hit, screen shake on big hits and explosions, death puffs.
- **Pause and settings**: ESC pause overlay (resume, settings, quit to menu); volume, auto-salvage toggle and FPS cap saved to `settings.json`.
- **Navigation**: minimap corner and edge-of-screen arrows to the nearest landmarks, the portal, the treasure goblin and the active boss.
- **Run records**: best distance, kills, level, time and bosses killed, saved with the sword; a run summary on the death screen and records in the main menu.
- **Tech**: a pytest suite from the headless test scripts, split `views.py` (world events into their own module), and batched enemy rendering (SpriteList) to hold 240 FPS with 100 enemies on screen. This matters most in the outer areas: many elites (glow, aura, label) and fast enemies crowding the player drop the Abyss to ~90 FPS with 70 enemies on screen.
