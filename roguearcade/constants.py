"""Game-wide constants."""

# Window
SCREEN_WIDTH = 1680
SCREEN_HEIGHT = 1050
SCREEN_TITLE = "Roguearcade"
TARGET_FPS = 240  # update and draw rate cap

# World
WORLD_RADIUS = 14000  # the world is a disc around the origin (biomes are rings)
ICE_TRACTION = 2.5  # how fast velocity follows input on slippery ground (1/s)
ERUPTION_BASE_DAMAGE = 14  # eruption blast damage, scaled like enemy damage
VISION_OFF = 2500  # sight radius that counts as no darkness (larger than the screen)
VISION_EASE = 1.5  # how fast the sight radius follows biome changes (1/s)
TILE_SIZE = 64

# Player
PLAYER_SPEED = 300  # pixels per second
PLAYER_MAX_SPEED = 480  # cap on speed from items, sets, perks and buffs
PLAYER_RADIUS = 32
PLAYER_MAX_HEALTH = 100
PLAYER_COLOR = (50, 180, 80)  # green

# Sword defaults
SWORD_BASE_DAMAGE = 10
SWORD_BASE_RANGE = 200
SWORD_BASE_ARC = 90  # degrees
SWORD_SWING_DURATION = 0.25  # seconds

# Enemy
# Spawn just outside the visible screen (half-diagonal ~990 px) so enemies walk in
ENEMY_SPAWN_RADIUS_MIN = 1000
ENEMY_SPAWN_RADIUS_MAX = 1300
MAX_ENEMIES = 100
ENEMY_DESPAWN_DISTANCE = 1800  # keep well beyond the spawn ring

# Difficulty scaling: per 1000 pixels from spawn
DIFFICULTY_SCALE_DISTANCE = 1000
# Past the lava, difficulty grows slower: the outer areas are harder through their rules
DIFFICULTY_SOFTEN_START = 8000  # distance where softening starts
DIFFICULTY_SOFTEN_FACTOR = 0.35  # difficulty per 1000 px beyond that
DIFFICULTY_HP_SCALE = 2
DIFFICULTY_DMG_SCALE = 2
DIFFICULTY_XP_SCALE = 2

# Elite enemies (see affixes.py)
ELITE_BASE_CHANCE = 0.02  # chance at difficulty 0
ELITE_CHANCE_PER_DIFFICULTY = 0.01
ELITE_MAX_CHANCE = 0.12
ELITE_EXTRA_AFFIX_EVERY = 3.0  # one more affix per this much difficulty
ELITE_HEALTH_MULT = 2.5
ELITE_DAMAGE_MULT = 1.3
ELITE_XP_MULT = 4
ELITE_SIZE_MULT = 1.2
ELITE_SPLIT_SCALE = 0.4  # health/XP of copies spawned by the Splitting affix

# Loot
UNIQUE_COLOR = (255, 110, 60)  # name color for unique items
UNIQUE_DROP_CHANCE_DEN = 0.25  # extra unique drop when a den is cleared
UNIQUE_DROP_CHANCE_PORTAL = 0.5  # extra unique drop when a portal is cleared
# Item rarity rolls (see RARITY_DEFS in items.py)
RARITY_UNLOCK_WIDTH = 0.45  # how sharply a tier unlocks around its appears_at difficulty
RARITY_FADE = 0.12  # per-difficulty weight loss of uncommon items (common: double)
BULK_UPGRADE_LEVELS = 10  # levels bought by the bulk upgrade buttons (items, sword stats)
# Landmarks (see landmarks.py): at most one per cell, placed from a per-run seed
LANDMARK_CELL_SIZE = 1100
LANDMARK_CHANCE = 0.3  # chance a cell has a landmark
LANDMARK_MIN_DISTANCE = 600  # none this close to the spawn
FORGE_RARITY_COST = 150  # XP x (rarity rank + 1) x distance scaling
FORGE_REROLL_COST = 60  # XP x distance scaling
SALVAGE_BASE_XP = 15  # XP per level for salvaging an item (scaled by rarity + distance)
# Salvage picked-up items that are strictly worse than what fills every slot they fit
# (never ones rarer than an item they could replace)
AUTO_SALVAGE_DOWNGRADES = True
# Salvage picked-up items of lower rarity than what fills every slot they fit (not uniques)
AUTO_SALVAGE_LOWER_RARITY = True
PICKUP_RADIUS = 24  # base pickup reach beyond the player's radius

# In-run leveling (see perks.py): level N -> N+1 costs BASE * GROWTH^(N-1) level XP.
# Level XP is earned XP divided by the distance XP multiplier
# (DIFFICULTY_XP_SCALE ** difficulty), so pacing is the same at any distance.
LEVEL_BASE_XP = 100
LEVEL_XP_GROWTH = 1.3
PERK_CHOICES = 3  # cards offered per level-up
# Abilities (see abilities.py): slots are bound to keys in order
ABILITY_SLOTS = 4
ABILITY_KEY_LABELS = ("Q", "E", "R", "F")
ABILITY_CARD_CHANCE = 0.35  # chance each level-up card is an ability instead of a perk

# Consumables (see consumables.py)
CONSUMABLE_DROP_CHANCE = 0.08
CONSUMABLE_DROP_LIFETIME = 30.0  # seconds before a potion on the ground vanishes
HOTBAR_SLOTS = 3
HOTBAR_STACK = 5

# Item drop chance (0-1)
ITEM_DROP_CHANCE = 0.02  # ~0.75% (reduced by 20x from 15%)

# Equipment slots
SLOT_SWORD = "sword"
SLOT_HELMET = "helmet"
SLOT_ARMOR = "armor"
SLOT_LEGS = "legs"
SLOT_BELT = "belt"
SLOT_CLOAK = "cloak"
SLOT_SHOULDERPADS = "shoulderpads"
SLOT_FEET = "feet"
SLOT_RING = "ring"
SLOT_RING2 = "ring2"
SLOT_NECKLACE = "necklace"

EQUIPMENT_SLOTS = [
    SLOT_SWORD,
    SLOT_HELMET,
    SLOT_ARMOR,
    SLOT_LEGS,
    SLOT_BELT,
    SLOT_CLOAK,
    SLOT_SHOULDERPADS,
    SLOT_FEET,
    SLOT_RING,
    SLOT_RING2,
    SLOT_NECKLACE,
]

# Equipment slots that hold a different item type than their own name
# (equipment slot -> item slot it accepts).  Unlisted slots accept their own type.
SLOT_ACCEPTS = {
    SLOT_RING2: SLOT_RING,
}

# Display names for slots (default: capitalized slot id)
SLOT_LABELS = {
    SLOT_RING: "Ring 1",
    SLOT_RING2: "Ring 2",
}

# Colors for equipment
SLOT_COLORS = {
    SLOT_SWORD: (200, 200, 200),
    SLOT_HELMET: (100, 100, 220),
    SLOT_ARMOR: (180, 140, 60),
    SLOT_LEGS: (60, 160, 160),
    SLOT_BELT: (140, 90, 40),
    SLOT_CLOAK: (110, 60, 160),
    SLOT_SHOULDERPADS: (150, 150, 170),
    SLOT_FEET: (120, 80, 40),
    SLOT_RING: (220, 200, 60),
    SLOT_RING2: (220, 200, 60),
    SLOT_NECKLACE: (200, 60, 80),
}

# Sprite paths
SPRITE_DIR = "assets/sprites"
SOUND_DIR = "assets/sounds"
SFX_VOLUME = 0.5  # master volume for sound effects (0-1)
SOUND_MIN_INTERVAL = 0.04  # seconds before the same sound may play again

# Hazard damage tick rate (seconds between damage ticks)
HAZARD_DAMAGE_TICK = 0.5

# Save file
SAVE_FILE = "save.json"

# World events
BLOOD_MOON_INTERVAL = 300.0  # every 5 minutes
BLOOD_MOON_DURATION = 30.0  # lasts 30 seconds
BLOOD_MOON_XP_MULT = 2.0  # bonus XP multiplier during blood moon
BLOOD_MOON_SPEED_BOOST = 1.4  # enemies 40% faster during blood moon

TREASURE_GOBLIN_SPAWN_CHANCE = 0.003  # per spawn cycle
TREASURE_GOBLIN_LIFETIME = 15.0  # despawns after 15 seconds
TREASURE_GOBLIN_DROP_COUNT = 5  # number of items dropped on kill

PORTAL_SPAWN_CHANCE = 0.001  # per spawn cycle
PORTAL_WAVE_SIZE = 12  # number of enemies in portal challenge
PORTAL_RADIUS = 50  # visual / interaction radius
