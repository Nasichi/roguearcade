"""Game-wide constants."""

# Window
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
SCREEN_TITLE = "Roguearcade"

# World
WORLD_SIZE = 8000  # half-extent: world goes from -WORLD_SIZE to +WORLD_SIZE
TILE_SIZE = 64

# Player
PLAYER_SPEED = 300  # pixels per second
PLAYER_RADIUS = 16
PLAYER_MAX_HEALTH = 100
PLAYER_COLOR = (50, 180, 80)  # green

# Sword defaults
SWORD_BASE_DAMAGE = 10
SWORD_BASE_RANGE = 100
SWORD_BASE_ARC = 90  # degrees
SWORD_SWING_DURATION = 0.25  # seconds

# Enemy
ENEMY_SPAWN_RADIUS_MIN = 400
ENEMY_SPAWN_RADIUS_MAX = 700
MAX_ENEMIES = 40
ENEMY_DESPAWN_DISTANCE = 1200

# Difficulty scaling: per 1000 pixels from spawn
DIFFICULTY_SCALE_DISTANCE = 1000
DIFFICULTY_HP_SCALE = 1.3
DIFFICULTY_DMG_SCALE = 1.15
DIFFICULTY_XP_SCALE = 1.2

# Item drop chance (0-1)
ITEM_DROP_CHANCE = 0.0075  # ~0.75% (reduced by 20x from 15%)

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
    SLOT_SWORD, SLOT_HELMET, SLOT_ARMOR, SLOT_LEGS,
    SLOT_BELT, SLOT_CLOAK, SLOT_SHOULDERPADS, SLOT_FEET,
    SLOT_RING, SLOT_NECKLACE,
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
