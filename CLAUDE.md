# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Game

Use the conda environment called `roguearcade` to run the game, NOT venv (there is no `.venv`). Dependencies are `arcade` 3.x and `Pillow` (sprite generation only). There is no requirements file.

```bash
conda run -n roguearcade python run.py
```

Run from the repo root: `SPRITE_DIR` and `SAVE_FILE` in `constants.py` are paths relative to the current directory.

There is no build step, test suite, or linter configured.

## Regenerating Sprites

```bash
conda run -n roguearcade python generate_sprites.py
```

Outputs PNG files to `assets/sprites/`. Each sprite is drawn in code by a `make_<name>()` function. To add a sprite, write a new function and call it from the `__main__` block.

Characters, enemies and items are drawn on a `Canvas`: a grid of one-character palette keys filled with shapes (`rect`, `ellipse`, `poly`, `line`, `px`), stamped rows (`stamp`) or symmetric half rows (`sym`, which mirrors around the center). The key `_` erases. `Canvas.render(palette, flat=..., shadow=...)` colors the keys, shades each region with light from the top left, adds the dark outline and, for characters, a drop shadow. Keys listed in `flat` (eyes, gems, glows) skip shading. The two sword sprites are hand-authored with `_from_rows` and are left as they are.

## Regenerating Sounds

```bash
conda run -n roguearcade python generate_sounds.py
```

Writes WAVs to `assets/sounds/`. Sounds are synthesized with the standard library only (`tone`, `noise`, `mix`, `seq`), since numpy isn't installed. Add a sound by adding a `save(...)` line to `make_sounds()`.

## Architecture

Roguearcade is a top-down roguelike action game built with the Python `arcade` library. The world is a disc of radius `WORLD_RADIUS` (14000) centered on the origin, made of ring biomes, with difficulty scaling by distance.

### Core loop

`run.py` → creates `arcade.Window` → shows `MenuView` → on start shows `GameView` → on death shows `DeathView` (→ `SwordUpgradeView` and back).

The window runs at `TARGET_FPS` (240). `run.py` turns off pyglet's per-call OpenGL error checking (`pyglet.options.debug_gl`), which otherwise costs a large share of each frame. All timing must use `dt`, never per-frame counts. `on_draw` skips enemies and allies outside the camera view (`Enemy.visual_radius`).

`GameView` owns the update/draw loop. All game state lives on this class: player, enemies, items, world events, UI overlays. The sword swings on its own: each frame `Player.auto_attack` starts a swing at the nearest targetable enemy within sword reach, unless a swing is still running. `on_update` returns early (the game pauses) while the upgrade menu, swap prompt or level-up cards are open. Otherwise it runs in this order: player update (movement + on_tick effects such as regen) → hazards → landmarks → world events → spawn → enemy AI → allies → abilities (`Player.update_abilities`: cooldowns, auto-casts, attachments) → combat → projectiles → death cleanup → item pickup → death check → camera.

### Module responsibilities

- **`views.py`** — All three views (Menu, Game, Death) plus HUD drawing. Contains game loop, input handling, item drop/pickup logic, world event orchestration. This is the largest file; put new UI in its own module (like `inventory_ui.py`) rather than growing it.
- **`sword_view.py`** / **`sword_ui.py`** — The sword upgrade screen (`SwordUpgradeView`, input and buying) and its drawing (`draw_sword_menu`). It is only reachable from the death screen and spends the `DeathView`'s unspent XP.
- **`inventory_ui.py`** — Pure drawing for the TAB inventory (slot list / item details / character sheet), the item swap prompt, and the upgrade arrows above items on the ground. Input for these stays in `GameView`.
- **`comparison.py`** — `compare_item()` / `best_comparison()`: what equipping an item would do to the player's derived stats (`Player.stat_snapshot()`), including set tiers and curses, plus benefits and drawbacks gained or lost and an upgrade/downgrade/mixed verdict. The swap prompt, pickup notification, inventory upgrade preview and ground arrows all use it.
- **`buttons.py`** — Immediate-mode clickable UI. While drawing, UI code calls `draw_button` / `draw_hover_frame`, which register a screen rect and an action tuple on a `ClickMap`. `GameView._on_click()` maps actions to the same methods the keyboard shortcuts call. Every clickable thing in the game goes through this, so new buttons must too. Overlays call `clicks.add_modal()` first so clicks don't fall through to the HUD, The sword attacks on its own, so the mouse only clicks UI and aims abilities.
- **`audio.py`** — `play(name, volume)` plays `assets/sounds/<name>.wav`, rate-limited per sound (`SOUND_MIN_INTERVAL`) and scaled by `SFX_VOLUME`. It does nothing if a file or the audio device is missing. Registries name their sounds (e.g. `AbilityDef.sound`). Test scripts set `audio.ENABLED = False`.
- **`sprites.py`** — Shared cached sprite loader (`get_sprite`, `item_sprite`) for UI and drops.
- **`ui_text.py`** — `draw_text`, a cached drop-in for `arcade.draw_text` (which lays text out again on every call and was the biggest per-frame cost). Use it for all UI text.
- **`player.py`** — Player entity: position, stats (derived from equipment), movement, attack initiation, damage, drawing with equipment overlay.
- **`enemies.py`** — Enemy templates (data-driven registry), Enemy class, Projectile class, spawner, difficulty scaling. Add new enemies by adding to `ENEMY_TEMPLATES`. Templates also set spawn weight, biome exclusivity, splitting, a frontal shield, and a ground trail. `Enemy.update()` returns whatever the enemy produced that frame (projectiles, explosions, ground patches), and `GameView._add_world_object()` adds them to the world.
- **`behaviors.py`** — `BEHAVIORS` registry (chase, kite, flee, charge, orbit, bomber, phase, boss). A template picks one by name, with optional `behavior_params`. Behaviors move through `enemy.move()` and shoot through `enemy.try_shoot()`, so statuses apply automatically. Per-enemy state lives in `enemy.ai_state`.
- **`status.py`** — `STATUS_DEFS` for enemy statuses (burn, poison, slow, freeze, stun, vulnerable). What `potency` means depends on each status's flags. Applied with `Enemy.apply_status()`.
- **`affixes.py`** — `AFFIX_DEFS` for elite enemies (Vampiric, Hasted, Frost Aura, Splitting, plus Warded and Volatile, which have `min_difficulty` 8 so they only appear past the lava). `spawn_enemies` calls `roll_affixes` for natural spawns only, with the biome's `elite_bonus` and `extra_affixes`. Elite tuning lives in `constants.py` (`ELITE_*`).
- **`areas.py`** — `Explosion` (damages the player and all enemies once, when added) and `GroundPatch` (a lingering area that ticks damage like a hazard), plus `TrailDef` for enemies that leave patches behind.
- **`effects.py`** — `EFFECT_DEFS` registry and the `Effect` (id + params) instances. Effects either modify stats (`stat_mode` "add"/"mult") or run hooks (`before_hit`, `on_hit`, `on_damaged`, `on_kill`, `on_tick`, `on_use`).
- **`buffs.py`** — `BUFF_DEFS`: timed player buffs that grant effects for a while (Momentum, Haste, Invulnerable). Applied with `Player.add_buff()`.
- **`perks.py`** — `PERK_DEFS` for in-run perks (lists of effects with `max_stacks`), the level curve `xp_to_next_level()`, and `roll_level_choices()`, which builds the level-up cards from perks and abilities. Perks live on `Player.perks` and are lost on death.
- **`abilities.py`** — `ABILITY_DEFS`: up to `ABILITY_SLOTS` (4) abilities per run, lost on death, learned and leveled (max 5) through level-up cards. An *active* ability is cast with its slot's key (Q/E/R/F) toward the mouse and then goes on cooldown. A *passive* one either auto-casts whenever its cooldown is ready (it has an `effect` and a `cooldown`) or works continuously through an `attachment`. An ability holds one effect id plus params; the `on_cast` hook does the work and sets `event.cancelled` when there is no target, so no cooldown is spent. Params grow through `per_level` and `milestones`, and damage params are multiples of sword damage. Ability damage never fires `on_hit`, which stays sword-only. The `cooldown` stat (e.g. the Arcane Focus perk) scales every cooldown. Owned abilities live in `Player.abilities` (`OwnedAbility`).
- **`attachments.py`** — `Orbiter` (orbiting blades) and `Aura`: objects that follow the player for continuous passives. They live in `Player.attachments` and are rebuilt whenever the ability levels.
- **`levelup_ui.py`** / **`ability_ui.py`** — The level-up card overlay (perk and ability cards), and the HUD ability bar left of the hotbar (key, cooldown, level pips, hover tooltip).
- **`consumables.py`** — `CONSUMABLE_DEFS` for potions and bombs. Their effects run through the `on_use` hook when used from the 3-slot hotbar (`Player.hotbar`, keys 1–3).
- **`items.py`** — Item templates, rarity/enchantment/curse/set systems, Equipment container, SwordUpgrades (persistent). Add new items by adding to `ITEM_TEMPLATES`.
- **`combat.py`** — `SwordAttack` arc-based melee hit detection and rendering.
- **`biomes.py`** — Concentric ring biomes (`BIOME_RINGS`: plains → forest → cave → graveyard → lava → Frozen Wastes → Shadow Realm → The Abyss) and environmental hazards (cell-based procedural, cached per cell). A `BiomeDef` also carries the rules that make the outer areas harder by design: `elite_bonus`, `extra_affixes`, `enemy_speed_mult`, `vision_radius` (darkness) and a `storm`. A `HazardDef` sets its own `chance` and `radius`, and can be `slippery` (ice: the player slides, see `Player.slippery` / `ICE_TRACTION`) or `pull` the player toward its center.
- **`weather.py`** — `StormDef` and the `Weather` tracker for the player's biome: blizzards (smaller vision, slower player, snow overlay) and eruptions (telegraphed `Eruption` blasts from `areas.py` around the player).
- **`lighting.py`** — `draw_darkness`: only a soft circle around the player stays visible. `GameView._update_vision` eases the radius toward the biome's or storm's value plus the player's `vision` stat.
- **`landmarks.py`** — `LANDMARK_DEFS` (Shrine, Vault, Monster Den, Fountain, Blood Altar, Forge, Cursed Chest) and `LandmarkMap`: at most one landmark per `LANDMARK_CELL_SIZE` cell, placed from a random per-run seed and cached so `used` sticks. A landmark triggers when the player steps onto it (again only after leaving). Its `activate(game, lm)` handler, plus `on_cleared` for wave landmarks, work through GameView's public API: `notify`, `gain_xp`, `drop_loot`, `drop_unique`, `start_wave`, `open_forge`. Also holds the forge rules (rarity raise, enchantment reroll).
- **`forge_ui.py`** — The forge overlay (pauses the game like the swap prompt).
- **`constants.py`** — All tuning numbers, slot definitions, colors, paths.
- **`persistence.py`** — JSON save/load for sword upgrades only (survives death).

### Key design patterns

**Data-driven registries**: Enemies, items, rarities, enchantments, curses, sets, landmarks, biomes, and sword stats are all defined as dataclass entries in dict registries. Extending the game means adding entries, not writing new classes.


**Effects**: Enchantments, set tiers, curses, sword skills, unique items, buffs, perks, consumables and abilities each carry effects, never hardcoded fields. `Player.active_effects()` gathers them from equipment (unique item effects, enchantments, curses, set tiers), sword skills, active buffs, perks and owned abilities. `Player` fires the hooks from `modify_hit_damage` (before_hit, which may change `event.damage`), `on_hit`, `take_damage` (on_damaged), `on_kill`, `update` (on_tick), `use_hotbar` (on_use), `cast_ability` / auto-cast (on_cast, with a `CastEvent`) and `start_attack` (on_swing: a `SwingEvent` whose `arc` / `damage` hooks may change, e.g. Whirlwind). `modify_hit_damage` returns the `HitEvent`, whose `crit` flag a crit hook sets. To add a new bonus, write a hook in `effects.py` and reference it from a registry entry. Don't add `if enchantment == ...` checks. Per-player state for a hook goes in `player.effect_state`.

**World output**: enemies return new world objects from `update()`. Player effects hand theirs to `Player.emit()` (explosions, ground patches, beams, raised allies). `GameView._add_world_object()` routes both. `Explosion` and `GroundPatch` have `hurts_player`/`hurts_enemies` flags, and an `Explosion` can apply a `status` to the enemies it hits. A `Projectile` with `hostile=False` is a player shot: it hits enemies (shields block it from the front) and can pierce, apply a status or explode. Allies (`Enemy.make_ally`) live in `GameView.allies`: they chase the nearest hostile and expire after their lifetime.

**Loot**: build normal loot pools with `droppable_template_ids()`, which excludes swords and unique items. Uniques (`ItemTemplate.unique`) only drop through `GameView.drop_unique()` when a den, cursed chest, portal or boss is cleared. `boss_only` uniques never drop randomly: the boss that names them (`EnemyTemplate.boss_unique`) drops them as Mythic. `GameView.drop_loot()` scatters random items with a rarity bonus and curse chance (vaults, altars, wave rewards). A curse with `lift_after_kills` counts kills through `Equipment.register_kill()`; when it lifts, the item keeps its boosted stats. Declining a swap with X salvages the item for XP. When every slot an item fits is full and `best_comparison` rates it a `DOWNGRADE` (worse in something, better in nothing), pickup salvages it without asking (`AUTO_SALVAGE_DOWNGRADES`, `GameView._should_auto_salvage`). An item rarer than any item it could replace always gets the prompt instead. Pickup also salvages an item of lower rarity than the item in every slot it fits, whatever its stats (`AUTO_SALVAGE_LOWER_RARITY`); uniques are exempt from that rule.

**Slots**: an equipment slot can accept another slot's item type through `SLOT_ACCEPTS` (`ring2` holds rings). Use `Equipment.slots_for(item)` / `free_slot_for(item)` rather than `equipment.get(item.slot)`, since `item.slot` is the item type, not necessarily the slot it's equipped in.

**Stat composition**: `Player.stat(name, base)` = (base + `Equipment.total_stat(name)` + additive effects) × multiplicative effects. `total_stat` sums item stats from non-sword slots only. The sword's base damage, range and arc come from `SwordUpgrades.stat_value()`.

**Enemy spawning**: `choose_template` weights each template by `spawn_weight` (base + per_difficulty × difficulty), multiplied by the biome's `enemy_weights`. A `biome_exclusive` enemy (a biome's signature enemy) spawns only in biomes that list it. A template with spawn weight (0, 0), like the treasure goblin or a boss, never spawns naturally.

**Kill vs. removal**: `enemy.killed` (dead with health ≤ 0) is the only case that grants XP, drops and split children. An enemy removed with health left (an escaped goblin or an exploded Bomb Beetle) gives no reward, but still counts toward den and portal waves.

**Difficulty scaling**: `difficulty_at(x, y)` returns `distance / DIFFICULTY_SCALE_DISTANCE` (1000) up to `DIFFICULTY_SOFTEN_START` (8000, the end of the lava), then grows only `DIFFICULTY_SOFTEN_FACTOR` (0.35) per 1000 px, so the outer areas get harder through their rules rather than raw numbers (10.1 at the world edge). This scales enemy HP/damage/XP at spawn time and item rarity rolls. Each rarity tier unlocks around its `RarityDef.appears_at` difficulty (rare in the cave, epic in the graveyard, legendary in the lava), while common and uncommon thin out with distance. So near the start almost everything is common or uncommon. Mythic (above legendary) additionally has a hard `min_difficulty` of 8: `roll_rarity(difficulty, bonus)` applies reward bonuses to the weights but checks that gate against the location's real difficulty, so Mythic only drops past the lava. Forges and lifted curses stop at `MAX_UPGRADED_RARITY` (legendary).

**Item stats**: `Item.stat` = base × `stat_multiplier` + growth × `growth_multiplier` × (level − 1), both from the rarity. Growth rises much faster than the base (legendary 4.6× vs 2.2×), so leveling a rare find from level 1 soon overtakes a well-leveled common one.

**XP and levels**: always grant XP through `GameView.gain_xp()`. It adds spendable `player.xp` and also advances the in-run level (`Player.add_level_xp`), so spending XP never loses levels. Level XP is divided by the distance XP multiplier, so level-up pacing is the same at any distance. Tune it with `LEVEL_BASE_XP` / `LEVEL_XP_GROWTH`. Each level-up queues a pick-1-of-3 card overlay (`level_choices`: perks and abilities), which pauses the game and opens once no other overlay is up. While an ability slot is free, at least one card is an ability.

**Upgrades**: items (during the run) and sword stats (only after death) are leveled with spendable XP, one level at a time or `BULK_UPGRADE_LEVELS` (10) at once (the second button, or SHIFT+ENTER). A bulk upgrade only happens if the XP covers all of its levels; `Item.upgrade_cost(levels)` / `SwordUpgrades.stat_upgrade_cost(name, levels)` give the total.

**Persistence**: Only `SwordUpgrades` survive death (saved to `save.json`). All equipment is lost on death. The sword can only be upgraded after death: `GameView._on_death` hands the run's unspent `player.xp` to `DeathView`, whose "Upgrade Sword" option opens `SwordUpgradeView` (each purchase is saved right away). XP still unspent when the player leaves the death screen is lost, so spending XP on items during a run competes with the sword. `save.json` is gitignored (`*.json`). Delete it to reset progress. `load_sword()` migrates the old single-level save format, and `SwordUpgrades.from_dict` turns the old `skills` list into rank 1 of each skill.

**Sword skills**: `SWORD_SKILL_DEFS` in `items.py` is a small persistent tree. Each skill has an effect id, per-rank params (`rank_params`, so the max rank is its length), a cost that multiplies per rank, and an optional parent (`requires`) that must be at least rank 1. `SwordUpgrades.skill_ranks` holds the ranks. `sword_ui.py` draws the menu (`SwordUpgradeView` shows it after death); `menu_entries()` lists each child right after its parent.

### World events system

World events (blood moon, treasure goblin, portal) are managed by timers and state on `GameView`. Each has spawn chance per tick, cooldown timers, and cleanup logic. They integrate with the existing spawn/death/pickup systems.

**Biome bosses**: each `BiomeDef` names a `boss` template and a `boss_distance`. `GameView._update_bosses` spawns it once per run, ahead of the player, when the player is in that biome and at least that far out. Only one boss is alive at a time (`active_boss`, with a top-of-screen bar from `boss_ui.py`). Boss templates set `boss=True`, which means they never despawn and ignore knockback, and use the `boss` behavior. That behavior cycles through telegraphed `attacks` (slam, radial, volley, summon, charge) from `behavior_params` and attacks faster below `enrage_at` health. Slams show their blast area while telegraphing. Summoned minions come out of `Enemy.update` like other world objects and are added after the enemy loop (`pending_spawns`). A killed boss drops a guaranteed unique plus two items (`_boss_defeated`). Enemies with `on_hit_buff` (e.g. Frost Wolves: Chilled) put a debuff on the player when they or their shots hit (`GameView._enemy_hit_player`), and a template's `pack_size` spawns it in packs.

### Sprite system

Sprites live in `assets/sprites/` and load through `sprites.get_sprite()` (cached; `flipped=True` gives the mirrored texture). Everything falls back to colored circles if sprites are missing. Draw sprites with `pixelated=True` so the pixel art stays crisp.

File names follow these conventions:
- Enemies: `<sprite_name>.png`, set per `EnemyTemplate`. Drawn facing right; `Enemy.draw` mirrors the sprite while the enemy faces left.
- Player: `player.png`.
- Equipment on the player: `equip_<equipment slot>.png` (`ring` and `ring2` are separate, one per hand). Each overlay uses the same 32×32 grid as `player.png` and is drawn in the same rect. The cloak is drawn behind the body and everything else in front (`_EQUIP_BEHIND` / `_EQUIP_FRONT` in `player.py`).
- Items (drops and UI icons): `item_<item slot type>.png`, shared by every item of that type, uniques included.
- Consumables: `ConsumableDef.sprite_name`.
- Abilities: `ability_<ability id>.png` (24×24 icons for the ability bar).
- Sword swing: `sword_blade.png`, drawn tip-up. `SwordAttack.draw` rotates it to the swing's leading edge and scales it uniformly so its length equals the reach (keep it pixelated; arcade rotates textures clockwise).
- Landmarks: `landmark_<landmark id>.png`, drawn by `Landmark.draw` (greyed once used).

## Planning docs

`IDEAS.md` is the feature backlog. `ideas.md` holds the original design brief: the sword persists, everything else is lost on death, and the controls are WASD plus mouse to attack (the sword now auto-attacks the nearest enemy instead).

## Design principles

Keep new code modular and extendible at all times