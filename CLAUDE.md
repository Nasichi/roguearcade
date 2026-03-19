# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Game

use the conda environemnt called roguearcade to run the game, NOT venv

There is no build step, test suite, or linter configured.

## Regenerating Sprites

```bash
.venv/bin/python generate_sprites.py
```

Outputs PNG files to `assets/sprites/`.

## Architecture

Roguearcade is a top-down roguelike action game built with the Python `arcade` library. The world is infinite (clamped to ±8000), centered on the origin, with difficulty scaling by distance.

### Core loop

`run.py` → creates `arcade.Window` → shows `MenuView` → on start shows `GameView` → on death shows `DeathView`.

`GameView` owns the update/draw loop. All game state lives on this class: player, enemies, items, world events, UI overlays. The update loop runs in this order: movement → hazards → regen → landmarks → world events → spawn → enemy AI → combat → projectiles → death cleanup → item pickup → death check → camera.

### Module responsibilities

- **`views.py`** — All three views (Menu, Game, Death) plus overlay UIs (upgrade menu, swap prompt, merchant). Contains game loop, input handling, item drop/pickup logic, world event orchestration. This is the largest file.
- **`player.py`** — Player entity: position, stats (derived from equipment), movement, attack initiation, damage, drawing with equipment overlay.
- **`enemies.py`** — Enemy templates (data-driven registry), Enemy class, Projectile class, spawner, difficulty scaling. Add new enemies by adding to `ENEMY_TEMPLATES`.
- **`items.py`** — Item templates, rarity/enchantment/curse/set systems, Equipment container, SwordUpgrades (persistent). Add new items by adding to `ITEM_TEMPLATES`.
- **`combat.py`** — `SwordAttack` arc-based melee hit detection and rendering.
- **`biomes.py`** — Concentric ring biomes, environmental hazards (cell-based procedural), landmarks (shrine/vault/den).
- **`constants.py`** — All tuning numbers, slot definitions, colors, paths.
- **`persistence.py`** — JSON save/load for sword upgrades only (survives death).

### Key design patterns

**Data-driven registries**: Enemies, items, rarities, enchantments, curses, sets, landmarks, biomes, and sword stats are all defined as dataclass entries in dict registries. Extending the game means adding entries, not writing new classes.


**Stat composition**: Player stats are computed from base values + equipment `total_stat()` + set bonuses + curse penalties + speed multipliers. The `Equipment` class aggregates across all slots.

**Difficulty scaling**: `difficulty_at(x, y)` returns `distance / 1000`. This scales enemy HP/damage/XP at spawn time and item rarity rolls.

**Persistence**: Only `SwordUpgrades` survive death (saved to `save.json`). All equipment is lost on death. XP resets each run.

### World events system

World events (blood moon, treasure goblin, merchant, portal) are managed by timers and state on `GameView`. Each has spawn chance per tick, cooldown timers, and cleanup logic. They integrate with the existing spawn/death/pickup systems.

### Sprite system

Sprites live in `assets/sprites/`. Textures are lazy-loaded and cached at the module level (`_texture_cache` dicts). Everything falls back to colored circles if sprites are missing.

## Design principles

Keep new code modular and extendible at all times