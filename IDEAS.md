# Roguearcade - Extension Ideas

## Biomes & World Structure

- **Biome zones**: Divide the world into themed regions (forest, cave, graveyard, lava) that change visuals and enemy pools as the player moves further out.
- **Landmarks**: Spawn rare structures (ruined shrines, treasure vaults, monster dens) at fixed distance thresholds that reward exploration.
- **Fog of war**: Only reveal the world as the player explores it; show a minimap of discovered areas in a corner.
- **Environmental hazards**: Lava pools, poison swamps, spike traps, or collapsing floor tiles that add terrain strategy.

## Enemies

- **Boss enemies**: Every 2000 px from origin, spawn a boss with unique attack patterns (charge attack, AoE slam, minion summon). Drop guaranteed rare loot.
- **Enemy variants**: Elite versions of existing enemies with a glow effect, extra stats, and a guaranteed item drop.
- **Swarm enemies**: Tiny enemies (rats, insects) that spawn in packs of 10-15 with very low HP but overwhelm through numbers.
- **Mimic**: An enemy disguised as an item drop that attacks when the player approaches.
- **Necromancer**: Ranged enemy that resurrects nearby dead enemies as weaker versions.
- **Shield skeleton**: Blocks frontal attacks; must be hit from behind or with a wide arc.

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

## Items & Equipment

- **Item rarities**: Common (white), Uncommon (green), Rare (blue), Epic (purple), Legendary (orange) with increasing stat rolls and visual flair.
- **Set bonuses**: Equipping 3+ items from the same set (e.g., "Bone Set" from skeleton drops) grants a bonus effect.
- **Cursed items**: Powerful stats but with a drawback (e.g., +50% damage but -20% speed). Can be cleansed at a shrine.
- **Item enchantments**: Random bonus effects on drops (fire damage, thorns, health regen).

## Progression & Meta

- **Achievement system**: Track milestones (kill 1000 enemies, reach distance 10000, die 50 times) and unlock cosmetic rewards or starting bonuses.
- **Unlockable characters**: Each with a unique starting weapon and passive ability (e.g., a mage with projectile attacks, a rogue with stealth).
- **Persistent currency**: Earn gold that persists across runs (alongside sword upgrades) to buy permanent passive buffs from a shop at spawn.
- **Daily challenge**: A seeded run with fixed conditions (double enemy speed, no item drops, etc.) with a leaderboard.
- **Prestige system**: After reaching a distance milestone, reset sword upgrades for a permanent multiplier.

## Quality of Life & UI

- **Damage numbers**: Floating numbers on hit showing damage dealt, color-coded for crits or lifesteal.
- **Screen shake**: Subtle screen shake on big hits for impact feedback.
- **Kill effects**: Small particle explosions or screen flash when enemies die.
- **Sound effects & music**: Ambient dungeon music, attack swooshes, hit impacts, item pickup chimes.
- **Settings menu**: Volume sliders, keybind remapping, resolution options.
- **Run statistics**: Post-death screen showing DPS graph, distance traveled, items found, time survived.
- **Inventory screen**: Visual grid showing all equipped items with detailed stat tooltips.

## Multiplayer & Social

- **Local co-op**: Second player on controller or split keyboard, shared screen with camera zoom-out.
- **Ghost runs**: Save your best run's movement/actions as a ghost that replays in future runs.
- **Leaderboard**: Online high scores for distance, kills, and survival time.

## World Events

- **Blood moon**: Periodic event (every 5 minutes) where enemy spawn rate doubles and all enemies gain a speed boost for 30 seconds. Bonus XP during the event.
- **Treasure goblin**: Rare fast-moving enemy that drops a shower of items if killed before it escapes.
- **Merchant NPC**: Randomly spawns and offers 3 items for purchase with XP. Disappears after 30 seconds.
- **Portal event**: A rift opens leading to a small challenge arena; survive the waves for a guaranteed rare drop.

## Visual Polish

- **Directional lighting**: Light emanates from the player, casting shadows from enemies and landmarks.
- **Weather effects**: Rain, snow, or dust storms in different biomes, with optional gameplay effects (rain = slippery movement).
- **Trail effects**: Player leaves footprints or a fading trail; sword swings leave colored arcs that linger briefly.
- **Enemy death animations**: Enemies fade, dissolve, or shatter instead of disappearing instantly.
- **Day/night cycle**: Gradually shift ambient lighting; nighttime increases enemy spawn rates and activates special nocturnal enemies.
