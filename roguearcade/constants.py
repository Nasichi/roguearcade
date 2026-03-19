"""Game-wide constants."""

# Window
SCREEN_WIDTH = 1680
SCREEN_HEIGHT = 1050
SCREEN_TITLE = "Roguearcade"

# World
WORLD_SIZE = 8000  # half-extent: world goes from -WORLD_SIZE to +WORLD_SIZE
TILE_SIZE = 64

# Player
PLAYER_SPEED = 300  # pixels per second
PLAYER_RADIUS = 32
PLAYER_MAX_HEALTH = 100
PLAYER_COLOR = (50, 180, 80)  # green

# Sword defaults
SWORD_BASE_DAMAGE = 10
SWORD_BASE_RANGE = 200
SWORD_BASE_ARC = 90  # degrees
SWORD_SWING_DURATION = 0.25  # seconds

# Enemy
ENEMY_SPAWN_RADIUS_MIN = 400
ENEMY_SPAWN_RADIUS_MAX = 700
MAX_ENEMIES = 100
ENEMY_DESPAWN_DISTANCE = 1200

# Difficulty scaling: per 1000 pixels from spawn
DIFFICULTY_SCALE_DISTANCE = 1000
DIFFICULTY_HP_SCALE = 2
DIFFICULTY_DMG_SCALE = 2
DIFFICULTY_XP_SCALE = 2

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
    SLOT_NECKLACE,
]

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
    SLOT_NECKLACE: (200, 60, 80),
}

# Sprite paths
SPRITE_DIR = "assets/sprites"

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

MERCHANT_SPAWN_CHANCE = 0.002  # per spawn cycle
MERCHANT_DURATION = 30.0  # disappears after 30 seconds
MERCHANT_ITEM_COUNT = 3  # number of items offered

PORTAL_SPAWN_CHANCE = 0.001  # per spawn cycle
PORTAL_WAVE_SIZE = 12  # number of enemies in portal challenge
PORTAL_RADIUS = 50  # visual / interaction radius
