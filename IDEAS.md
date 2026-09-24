# Roguearcade - Extension Ideas

# New content (prioritized)

## Tier 1: mostly registry entries

### Abilities (`ABILITY_DEFS` + an `on_cast` hook in `effects.py`)
- **Meteor**: an `Eruption` at the cursor that leaves a burning `GroundPatch`; +1 meteor at levels 3 and 5. Needs `hurts_player` / `hurts_enemies` flags on `Eruption`.
- **Poison Cloud**: a lingering patch at the cursor that stacks poison. Needs an optional `status` on `GroundPatch`.
- **Blink Strike**: teleport to the cursor (the Dash movement) and an `Explosion` at the landing spot. Level 5: kills reset the cooldown.
- **Spirit Arrows** (passive, auto): homing player `Projectile`s at the nearest enemies. Needs a `homing` turn rate on `Projectile`.
- **Frost Aura / Vampiric Aura** (passive): an `Aura` that slows enemies inside it, or heals per enemy inside it.
- **Sentry Totem**: a stationary ally (`Enemy.make_ally`) with a new `turret` behavior that fires player projectiles.
- **Time Warp**: slow every enemy on screen and halve hostile projectile speed for 3s.
- **Healing Pulse**: heal a % of max HP, remove Chilled and grant a short Blessed.

### Enemies (`ENEMY_TEMPLATES`, existing behaviors)
- **Rat Swarm** (plains, forest): `pack_size` (8, 12), very low HP, overwhelms through numbers.
- **Necromancer** (graveyard, `kite`): raises skeletons where enemies died near it, through `pending_spawns`. Kill priority.
- **War Totem** (past the cave): stationary, gives nearby enemies the Hasted affix's speed. Kill priority.
- **Mimic**: drawn as an item drop until the player comes within ~120 px, then chases. Vaults sometimes hold one. Drops a real item.
- A second exclusive for the outer biomes: **Frost Archer** (Frozen Wastes, shots Chill), **Shadow Stalker** (Shadow Realm, invisible until close, `phase`), **Void Leech** (Abyss, drains spendable XP on hit).

### Elite affixes (`AFFIX_DEFS`)
- **Teleporting** (blinks next to the player), **Summoner** (spawns weak minions every few seconds), **Molten** (fire `TrailDef`), **Shielded** (frontal shield on any enemy).

### Items and loot
- **Frost Set / Void Set**: sets for the outer biomes (`ITEM_SETS`), dropping more often there.
- **Enchantments**: Quickcast (lower cooldowns), Echo (chance to cast an ability twice), Spellblade (+% ability damage).
- **Consumables**: Frost Bomb, Smoke Bomb (enemies lose track of you for 3s), Elixir of Fury (War Cry buff), Recall Scroll (teleport 2000 px toward the origin).

## Tier 2: new small systems
- **Ability-modifying items**: an `ability_mod` effect `{ability, param, add|mult}` applied on top of `AbilityDef.params_at()` ("Fireball: +2 projectiles", "Frost Nova: radius x1.5", "Dash ends in a Frost Nova"). Makes ability builds possible.
- **Ability evolutions**: an `EVOLUTION_DEFS` registry. A level 5 ability plus its matching perk offers an evolution card in `roll_level_choices` (Fireball + Kindling -> Inferno Orb, Frost Nova + Frostbite -> Absolute Zero, Bone Army + Necromancy -> Legion, Orbiting Blades + Sharpened Edge -> Blade Storm).
- **Guardian Shield** (passive: blocks one hit every N seconds) and a **Last Stand** perk. Both need a `before_damaged` hook that can cancel or reduce a hit.
- **Landmarks** (`LANDMARK_DEFS`):
  - **Bounty Board**: kill N of an enemy type within a time limit for loot.
  - **Ability Tome**: learn a random ability or level an owned one.
  - **Gambler's Idol**: spend XP to reroll an equipped item's rarity, up or down.
  - **Captive**: free an ally that follows you for the rest of the run (`make_ally` with no lifetime).
  - **Sealed Gate**: opened by a key that dens drop; holds a guaranteed unique.
- **World events**:
  - **Meteor Shower**: eruptions rain around the player for 20s and leave loot at a few impact sites.
  - **Invasion**: a boss from an earlier biome comes back as a miniboss with an affix.
  - **Elite Hunt**: a marked elite with a bounty and an edge-of-screen arrow.

## Tier 3: bigger features
- **Win condition**: killing The Devourer opens a **Heart of the World** at the rim; reaching it shows a victory screen with run stats (pairs with *Run records* below).
- **Ascension levels**: a victory unlocks Ascension 1-10. Each level adds a rule (more elites, an extra affix, -25% healing, bosses enrage earlier) and is saved with the sword.
- **Starting classes**: a `CLASS_DEFS` registry picked in the menu. Each class starts with one ability and one perk (Knight: War Cry + Toughness, Pyromancer: Fireball + Kindling, Necromancer: Bone Army + Necromancy). Killing bosses unlocks more classes.
- **More uniques**: about 2 per biome (16 total instead of 8), most of them ability-modifying once `ability_mod` exists.

# From the September 2026 review (not picked yet)
- **Progression rebalance**: sword damage grows linearly (+3/level at level^1.4 cost) while enemy HP doubles every 1000 px, so the graveyard and lava are effectively out of reach (a lava skeleton has ~7,200 HP). Make sword damage compound (e.g. +6%/level), soften `DIFFICULTY_HP_SCALE` (~1.7), and give rarer items % damage.
- **Game feel pack**: floating damage numbers, hit flash, knockback on every hit, screen shake on big hits and explosions, death puffs.
- **Pause and settings**: ESC pause overlay (resume, settings, quit to menu); volume, auto-salvage toggle and FPS cap saved to `settings.json`.
- **Navigation**: minimap corner and edge-of-screen arrows to the nearest landmarks, the portal, the treasure goblin and the active boss.
- **Run records**: best distance, kills, level, time and bosses killed, saved with the sword; a run summary on the death screen and records in the main menu.
- **Tech**: a pytest suite from the headless test scripts, split `views.py` (world events into their own module), and batched enemy rendering (SpriteList) to hold 240 FPS with 100 enemies on screen. This matters most in the outer areas: many elites (glow, aura, label) and fast enemies crowding the player drop the Abyss to ~90 FPS with 70 enemies on screen.

# Other (not picked yet)
- **Secondary weapon**: right-click dagger (fast), hammer (AoE) or spear (reach), each with its own swing pattern.
- **Combo system**: hits within a short window build a damage and XP multiplier.
- **Parry**: a well-timed button press reflects damage and stuns the attacker.
- **Spin attack**: hold attack to charge a 360 spin that costs HP.
- **Persistent currency**: gold that survives death, spent on permanent passives at spawn.
- **Prestige**: past a distance milestone, reset sword upgrades for a permanent multiplier.
- **Leaderboard**: online high scores for distance, kills and survival time.
- **Visual polish**: directional lighting with shadows, footprints and lingering swing arcs, enemy death animations, a day/night cycle with nocturnal enemies.
