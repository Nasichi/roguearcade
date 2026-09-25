# Roguearcade - Extension Ideas

# Next big features: weapons and area progression

## Multiple weapons (all persistent, all leveled after death)
The sword becomes one entry in a `WEAPON_DEFS` registry. The player carries every weapon in their loadout at once, and each weapon auto-attacks on its own timer with its own targeting rule. All weapons survive death and are leveled only on the death screen with the run's unspent XP, so the weapons compete for the same XP.

- **Roles**: sword = close crowds (arc), bow = single-target burst at range, staff = support (weakens, barely damages). Later weapons fill other niches.
- **Loadout**: `WEAPON_SLOTS` (3). The sword, bow and staff are owned from the start. Further weapons unlock the first time a given boss is killed (saved), and the loadout is picked in the main menu. A 4th slot could be an expensive permanent purchase.
- **Bow**: long range (~450 px), slow draw (~1.2 s), high damage per arrow. It targets the enemy with the most HP in range (elites and bosses first), unlike the sword's nearest enemy. It fires player `Projectile`s (`hostile=False`, already supports pierce/status/explode).
  - Stats: damage, range, draw speed.
  - Skills: **Piercing Shot** (arrows pass through N enemies) → **Multishot** (+1/+2 arrows in a fan); **Hunter's Mark** (consecutive hits on the same target +X% damage, stacking) → **Deadeye** (every 5th arrow crits for 3x); **Sniper** (+damage per 100 px distance to target); **Explosive Tips** (small `Explosion` on hit).
- **Mage Staff**: fires a slow hex bolt about every 1.5 s at the strongest enemy in range that isn't hexed yet. Tiny damage. Its job is statuses, through `Enemy.apply_status`.
  - Stats: potency, range, cast speed.
  - New statuses in `status.py`: **Weakened** (enemy deals −X% damage), **Vulnerable** (already exists: takes +X% damage, which pairs with the bow), **Silenced** (can't shoot or use boss attacks for a moment), **Doomed** (bursts on death for a % of its max HP).
  - Skills: **Enfeeble** (Weakened potency) → **Silence**; **Frailty** (Vulnerable potency) → **Doom**; **Spreading Hex** (the hex jumps to a nearby enemy on death); **Chilling Hex** (adds slow).
- **Later weapons** (unlocked by bosses):
  - **Spear**: a narrow long thrust that pierces a line.
  - **Hammer**: slow slam, AoE plus stun.
  - **Throwing Daggers**: fast short-range volleys that apply bleed (a new DoT status).
  - **Boomerang**: flies out and back, hitting on both passes.
  - **Whip**: a wide sweep that pulls enemies in.
  - **Summoner's Wand**: keeps up to N ghost allies (`Enemy.make_ally`).
- **Synergies**: the weapons are built to combine. Staff Vulnerable + bow crit; staff Weakened lets the sword player stand in crowds; hammer stun + dagger bleed. Optionally, a **Resonance** bonus when two weapons hit the same enemy within 1 s.
- **Hooks**: `on_hit` fires for every weapon hit, with `event.weapon` set so effects can filter ("bow hits only"). Ability damage still never fires `on_hit`.
- **Items and perks**: weapon stats such as `bow_damage`, `bow_speed`, `staff_potency` and `sword_arc`. Weapon perks in level-up cards (Quick Draw, Hex Mastery, Broad Swings). Sets: **Ranger** (bow), **Archmage** (staff), **Warlord** (sword).
- **Death screen**: the sword upgrade screen becomes a weapon upgrade screen with a tab per weapon. Each weapon has its own stat levels and skill tree.

## Areas: larger, boss-gated, bosses at random places
- **Ring widths grow outward.** A `BiomeDef.width` replaces the hardcoded `BIOME_RINGS` thresholds, for example plains 1200, forest 1600, cave 2000, graveyard 2400, lava 2800, frozen 3200, shadow 3600, abyss 4000, and +400 for every area after that. Larger areas get more landmarks per ring (a landmark count or density on `BiomeDef`), so they don't feel empty.
- **Sealed boundaries (per run).** The outer edge of the furthest open area is a glowing rune wall.
  - The player can't cross it: position is clamped in `Player.update`. Spawns and landmarks stay inside it.
  - Walking up to it shows "Defeat the Slime King to break the seal".
  - Killing the area's boss shatters the seal (sound, screen flash, notification) and opens the next area.
  - Every run starts with only the plains open.
  - State: `GameView.unlocked_areas` (an index).
- **Boss lairs at random positions.** When a run starts, each area gets a lair at a random angle and a random distance within the middle 20–80% of the ring, placed from the run seed like `LandmarkMap`.
  - The lair is drawn as a landmark (a skull gate).
  - The boss sleeps there until the player comes within ~600 px. Then an **arena ring** (~700 px) closes, and the player can't leave until the boss dies.
  - `boss_distance` and the distance check in `_update_bosses` go away. `bosses_spawned` / `active_boss` stay.
- **Finding the lair.** An edge-of-screen compass arrow appears after `BOSS_REVEAL_KILLS` kills in that area, or right away after using a new **Seer Stone** landmark. A "the ground trembles" hint shows within ~1500 px. This ties into the Navigation idea below.
- **Difficulty by area.** With larger rings, raw distance inflates numbers. `difficulty_at` becomes `area.base_difficulty + progress_in_area × area.difficulty_span`, which replaces the `DIFFICULTY_SOFTEN_*` constants. Outer areas still get harder mainly through their rules.
- **Area clear reward.** Beyond the unique drop, a boss kill offers a pick-1-of-3 **Relic** card (a strong run-only modifier) using the level-up card overlay. Examples: "all weapons +1 projectile", "hexes spread on death", "arena seals heal you to full".

## New areas (after The Abyss, each with a hazard, a rule, a storm, a signature enemy and a boss)
- **Sunken Ruins**: deep water slows the player and has currents that push them (a new `push` vector on `HazardDef`). Storm: **Tidal Surge**, a telegraphed wave line that sweeps the screen. Enemies: **Drowned** (rise from water, `phase`) and **Siren** (kites, and her song pulls the player). Boss: **Leviathan** (submerges, then bursts up under a telegraphed spot).
- **Crystal Caverns**: crystal clusters bounce hostile projectiles. Rule: every elite is **Prismatic**, immune to the last status applied to it (the staff has to rotate). Enemy: **Crystal Golem**, which shatters into shard projectiles on death. Boss: **Prism Queen**, with rotating laser beams (a new sweeping-beam attack for the `boss` behavior).
- **Storm Peaks**: a constant wind pushes the player and changes direction every ~20 s. Storm: **Lightning** strikes at telegraphed spots. Enemies: **Harpy** (dives from off-screen, `charge`) and **Thunder Elemental** (its shots chain between enemies). Boss: **Thunderbird**, which calls lightning onto storm rods around the arena.
- **Clockwork Citadel**: conveyor-belt floor moves the player, and saw blades run along rails. Rule: enemies have **armor** (flat damage reduction per hit), which favors the bow's big hits over many small ones. Enemies: **Turret** (a stationary `turret` behavior) and **Drone** swarms. Boss: **The Artificer**, who builds turrets and repairs them.
- **Astral Void**: the whole area is slippery (`ICE_TRACTION`), and gravity wells pull (`HazardDef.pull`). Rule: enemies blink short distances. Storm: **Starfall**. Enemy: **Star Wisp**. Boss: **Astral Sovereign**, with bullet-hell radial patterns.
- **The Endless Rift** (repeats forever, keeping the game endless): each new ring rolls two hazards and two rules from earlier areas and grows +500 px wider. Its boss is a random earlier boss, "ascended", with 2 affixes and a new attack. Rift depth is the record to beat.

## Further ideas that fit this direction
- **Area-specific landmarks**:
  - **Sunken Shrine**: trade HP for a relic.
  - **Crystal Resonator**: a weapon deals double damage for 60 s.
  - **Scrap Pile**: salvage an item for a random weapon perk.
- **Weapon mastery**: kills with a weapon give it mastery points (saved). Mastery milestones unlock a skin or recolor and a small flat bonus, which rewards playing every weapon.
- **Enemy counters**: shielded enemies block arrows from the front (the shield already exists); **Warded** elites resist statuses; armored enemies shrug off the sword's small hits. Area rules push the player to level all three weapons rather than just one.
- **Miniboss guardians**: a stronger elite guards the path to each lair and drops the lair's compass right away.
- **Boss rematch event**: the existing Invasion idea, with bosses from cleared areas rising again as affixed minibosses in later areas.
- **Run records**: add the furthest area sealed, and bosses killed per run (extends "Run records" below).

## Build order
1. **Area gating**:
   - `BiomeDef.width` and derived ring thresholds
   - `difficulty_at` by area
   - rune wall and `unlocked_areas`
   - boss lairs (random position, awaken radius, arena)
   - compass arrow
   - Checks: seals open only on a boss kill, and lairs land inside their ring.
2. **Weapon system core**:
   - `weapons.py` with `WeaponDef` (id, name, attack factory, target rule, stat defs, skill defs)
   - `WeaponUpgrades` generalizing `SwordUpgrades`, with a save migration in `persistence.py` from the sword-only save to `{"weapons": {"sword": ...}}`
   - `Player.weapons` with a timer per weapon
   - `SwordAttack` becomes the sword's attack
3. **Bow and staff**: projectiles, new statuses (Weakened, Silenced, Doomed), skill trees, sprites and sounds (`generate_sprites.py`, `generate_sounds.py`).
4. **Weapon upgrade screen**: `sword_ui.py` / `sword_view.py` become weapon tabs.
5. **New areas one at a time**: registry entries first. New mechanics (`push`, armor, the turret behavior, the beam attack) come in only where an area needs them.
6. **Relics, weapon unlocks from bosses, later weapons, the Endless Rift.**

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
The game is endless: no win condition, and the difficulty scaling stays as it is.
- **Ascension levels**: killing The Devourer unlocks Ascension 1-10, an optional harder mode for the next run. Each level adds a rule (more elites, an extra affix, -25% healing, bosses enrage earlier) and is saved with the sword.
- **Starting classes**: a `CLASS_DEFS` registry picked in the menu. Each class starts with one ability and one perk (Knight: War Cry + Toughness, Pyromancer: Fireball + Kindling, Necromancer: Bone Army + Necromancy). Killing bosses unlocks more classes.
- **More uniques**: about 2 per biome (16 total instead of 8), most of them ability-modifying once `ability_mod` exists.

# From the September 2026 review (not picked yet)
- **Game feel pack**: floating damage numbers, hit flash, knockback on every hit, screen shake on big hits and explosions, death puffs.
- **Pause and settings**: ESC pause overlay (resume, settings, quit to menu); volume, auto-salvage toggle and FPS cap saved to `settings.json`.
- **Navigation**: minimap corner and edge-of-screen arrows to the nearest landmarks, the portal, the treasure goblin and the active boss.
- **Run records**: best distance, kills, level, time and bosses killed, saved with the sword; a run summary on the death screen (next to the sword upgrades) and records in the main menu.
- **Tech**: a pytest suite from the headless test scripts, split `views.py` (world events into their own module), and batched enemy rendering (SpriteList) to hold 240 FPS with 100 enemies on screen. This matters most in the outer areas: many elites (glow, aura, label) and fast enemies crowding the player drop the Abyss to ~90 FPS with 70 enemies on screen.

# Other (not picked yet)
- **Combo system**: hits within a short window build a damage and XP multiplier.
- **Parry**: a well-timed button press reflects damage and stuns the attacker.
- **Spin attack**: hold attack to charge a 360 spin that costs HP.
- **Persistent currency**: gold that survives death, spent on permanent passives at spawn.
- **Prestige**: past a distance milestone, reset sword upgrades for a permanent multiplier.
- **Leaderboard**: online high scores for distance, kills and survival time.
- **Visual polish**: directional lighting with shadows, footprints and lingering swing arcs, enemy death animations, a day/night cycle with nocturnal enemies.
