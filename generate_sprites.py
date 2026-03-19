"""Generate simple pixel-art sprites for Roguearcade.

Run once to create all PNGs in assets/sprites/.
"""

from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path("assets/sprites")
OUT.mkdir(parents=True, exist_ok=True)


def save(img: Image.Image, name: str) -> None:
    img.save(OUT / f"{name}.png")
    print(f"  {name}.png ({img.size[0]}x{img.size[1]})")


# ── Player (32×32) ───────────────────────────────────────────────────
def make_player():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    green = (50, 180, 80)
    dark = (30, 120, 50)
    skin = (220, 180, 140)

    # Legs
    d.rectangle([10, 24, 13, 31], fill=dark)
    d.rectangle([18, 24, 21, 31], fill=dark)
    # Body
    d.rectangle([10, 12, 21, 24], fill=green)
    # Belt
    d.rectangle([9, 20, 22, 22], fill=(100, 70, 30))
    # Arms
    d.rectangle([6, 13, 9, 22], fill=green)
    d.rectangle([22, 13, 25, 22], fill=green)
    # Head
    d.ellipse([11, 2, 20, 11], fill=skin)
    # Eyes
    d.point([13, 6], fill=(40, 40, 40))
    d.point([18, 6], fill=(40, 40, 40))

    save(img, "player")


# ── Slime (32×32) ────────────────────────────────────────────────────
def make_slime():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    body = (80, 200, 80)
    dark = (50, 150, 50)

    # Body blob
    d.ellipse([4, 10, 28, 30], fill=body)
    d.ellipse([6, 8, 26, 26], fill=body)
    # Darker bottom
    d.ellipse([5, 20, 27, 31], fill=dark)
    # Eyes
    d.ellipse([9, 13, 14, 18], fill=(255, 255, 255))
    d.ellipse([18, 13, 23, 18], fill=(255, 255, 255))
    d.ellipse([10, 14, 13, 17], fill=(20, 20, 20))
    d.ellipse([19, 14, 22, 17], fill=(20, 20, 20))
    # Mouth
    d.arc([12, 18, 20, 24], 0, 180, fill=(30, 100, 30), width=1)

    save(img, "slime")


# ── Skeleton (32×32) ─────────────────────────────────────────────────
def make_skeleton():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bone = (200, 200, 190)
    dark = (140, 140, 130)

    # Legs
    d.rectangle([11, 24, 13, 31], fill=bone)
    d.rectangle([18, 24, 20, 31], fill=bone)
    # Ribcage
    d.rectangle([11, 13, 20, 24], fill=dark)
    # Ribs
    for ry in [15, 18, 21]:
        d.rectangle([11, ry, 20, ry + 1], fill=bone)
    # Spine
    d.rectangle([15, 13, 16, 24], fill=bone)
    # Arms
    d.rectangle([7, 14, 10, 22], fill=bone)
    d.rectangle([21, 14, 24, 22], fill=bone)
    # Skull
    d.ellipse([10, 1, 21, 13], fill=bone)
    # Eye sockets
    d.rectangle([12, 5, 14, 8], fill=(40, 40, 40))
    d.rectangle([17, 5, 19, 8], fill=(40, 40, 40))
    # Nose
    d.point([15, 9], fill=(40, 40, 40))
    d.point([16, 9], fill=(40, 40, 40))

    save(img, "skeleton")


# ── Bat (32×32) ──────────────────────────────────────────────────────
def make_bat():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    purple = (160, 80, 180)
    dark_p = (120, 50, 140)

    # Body (small center)
    d.ellipse([12, 12, 20, 22], fill=purple)
    # Left wing
    d.polygon([(12, 14), (0, 6), (2, 18), (12, 20)], fill=purple)
    d.polygon([(0, 6), (4, 4), (8, 8), (2, 12)], fill=dark_p)
    # Right wing
    d.polygon([(20, 14), (31, 6), (29, 18), (20, 20)], fill=purple)
    d.polygon([(31, 6), (27, 4), (23, 8), (29, 12)], fill=dark_p)
    # Eyes
    d.ellipse([13, 14, 15, 17], fill=(255, 50, 50))
    d.ellipse([17, 14, 19, 17], fill=(255, 50, 50))
    # Ears
    d.polygon([(12, 12), (10, 6), (14, 12)], fill=dark_p)
    d.polygon([(20, 12), (22, 6), (18, 12)], fill=dark_p)
    # Fangs
    d.point([14, 21], fill=(255, 255, 255))
    d.point([18, 21], fill=(255, 255, 255))

    save(img, "bat")


# ── Archer (32×32) ───────────────────────────────────────────────────
def make_archer():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bone = (200, 160, 140)
    dark = (150, 120, 100)
    bow_c = (140, 90, 40)

    # Legs
    d.rectangle([11, 24, 13, 31], fill=bone)
    d.rectangle([18, 24, 20, 31], fill=bone)
    # Body
    d.rectangle([11, 13, 20, 24], fill=dark)
    d.rectangle([15, 13, 16, 24], fill=bone)
    # Arms
    d.rectangle([7, 14, 10, 22], fill=bone)
    d.rectangle([21, 14, 24, 20], fill=bone)
    # Skull
    d.ellipse([10, 1, 21, 13], fill=bone)
    # Hood/hat
    d.polygon([(10, 5), (16, 0), (21, 5)], fill=(100, 60, 30))
    # Eyes
    d.rectangle([12, 5, 14, 8], fill=(40, 40, 40))
    d.rectangle([17, 5, 19, 8], fill=(40, 40, 40))
    # Bow (right side)
    d.arc([22, 8, 30, 26], -90, 90, fill=bow_c, width=2)
    # Arrow
    d.line([(24, 17), (31, 17)], fill=(200, 200, 180), width=1)
    # Arrowhead
    d.polygon([(31, 15), (31, 19), (33, 17)], fill=(180, 180, 180))

    save(img, "archer")


# ── Item sprites (24×24) ─────────────────────────────────────────────

def make_item_sword():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Blade (diagonal)
    d.line([(6, 18), (18, 4)], fill=(200, 200, 220), width=3)
    # Hilt
    d.rectangle([5, 17, 9, 19], fill=(140, 100, 40))
    # Guard
    d.rectangle([3, 16, 11, 17], fill=(160, 140, 60))
    # Pommel
    d.ellipse([5, 19, 9, 23], fill=(160, 140, 60))
    # Blade shine
    d.line([(8, 16), (17, 5)], fill=(240, 240, 255), width=1)
    save(img, "item_sword")


def make_item_helmet():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    metal = (100, 100, 220)
    dark = (70, 70, 170)
    # Dome
    d.ellipse([4, 2, 20, 16], fill=metal)
    # Brim
    d.rectangle([2, 14, 22, 18], fill=dark)
    # Face opening
    d.rectangle([8, 12, 16, 18], fill=(30, 30, 40))
    # Nose guard
    d.rectangle([11, 10, 13, 18], fill=dark)
    # Crest
    d.rectangle([10, 0, 14, 4], fill=(200, 60, 60))
    save(img, "item_helmet")


def make_item_armor():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    metal = (180, 140, 60)
    dark = (130, 100, 40)
    # Body
    d.rectangle([5, 4, 19, 20], fill=metal)
    # Collar
    d.rectangle([5, 3, 19, 6], fill=dark)
    # Center line
    d.rectangle([11, 4, 13, 20], fill=dark)
    # Shoulder straps
    d.rectangle([3, 3, 6, 8], fill=dark)
    d.rectangle([18, 3, 21, 8], fill=dark)
    # Belt
    d.rectangle([5, 18, 19, 20], fill=(100, 70, 30))
    d.rectangle([10, 17, 14, 21], fill=(160, 140, 50))
    save(img, "item_armor")


def make_item_legs():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    metal = (60, 160, 160)
    dark = (40, 120, 120)
    # Left leg
    d.rectangle([4, 2, 10, 22], fill=metal)
    d.rectangle([4, 10, 10, 12], fill=dark)
    # Right leg
    d.rectangle([14, 2, 20, 22], fill=metal)
    d.rectangle([14, 10, 20, 12], fill=dark)
    # Waist
    d.rectangle([4, 2, 20, 5], fill=dark)
    # Knee guards
    d.ellipse([5, 12, 9, 16], fill=dark)
    d.ellipse([15, 12, 19, 16], fill=dark)
    save(img, "item_legs")


def make_item_belt():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    leather = (140, 90, 40)
    buckle = (220, 200, 60)
    # Belt band
    d.rectangle([2, 9, 22, 15], fill=leather)
    d.rectangle([2, 10, 22, 14], fill=(160, 110, 50))
    # Buckle
    d.rectangle([9, 8, 15, 16], fill=buckle)
    d.rectangle([10, 9, 14, 15], fill=(40, 30, 10))
    d.rectangle([11, 10, 13, 14], fill=buckle)
    # Pouch
    d.rectangle([17, 13, 22, 20], fill=leather)
    d.rectangle([17, 13, 22, 14], fill=(100, 60, 20))
    save(img, "item_belt")


def make_item_cloak():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cloak = (80, 40, 120)
    light = (110, 60, 160)
    # Main cloak body (flowing shape)
    d.polygon([(6, 2), (18, 2), (22, 22), (2, 22)], fill=cloak)
    # Lighter inner fold
    d.polygon([(10, 4), (16, 4), (18, 22), (8, 22)], fill=light)
    # Collar/clasp
    d.rectangle([8, 2, 16, 5], fill=(200, 170, 50))
    # Gem on clasp
    d.ellipse([10, 2, 14, 5], fill=(60, 200, 60))
    # Bottom fringe
    for fx in range(3, 22, 3):
        d.polygon([(fx, 21), (fx + 2, 21), (fx + 1, 23)], fill=cloak)
    save(img, "item_cloak")


def make_item_shoulderpads():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    metal = (150, 150, 170)
    dark = (100, 100, 120)
    # Left shoulder pad
    d.ellipse([0, 4, 10, 16], fill=metal)
    d.ellipse([1, 6, 9, 14], fill=dark)
    d.ellipse([2, 7, 8, 13], fill=metal)
    # Right shoulder pad
    d.ellipse([14, 4, 24, 16], fill=metal)
    d.ellipse([15, 6, 23, 14], fill=dark)
    d.ellipse([16, 7, 22, 13], fill=metal)
    # Spikes
    d.polygon([(4, 4), (5, 0), (6, 4)], fill=(180, 180, 200))
    d.polygon([(18, 4), (19, 0), (20, 4)], fill=(180, 180, 200))
    # Connector strap
    d.rectangle([8, 8, 16, 12], fill=(120, 80, 40))
    save(img, "item_shoulderpads")


def make_item_feet():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    leather = (120, 80, 40)
    sole = (60, 40, 20)
    # Left boot
    d.rectangle([1, 4, 9, 18], fill=leather)
    d.rectangle([1, 18, 12, 22], fill=sole)
    d.rectangle([1, 16, 11, 19], fill=leather)
    d.rectangle([1, 4, 9, 6], fill=(100, 60, 30))  # cuff
    # Right boot
    d.rectangle([14, 4, 22, 18], fill=leather)
    d.rectangle([12, 18, 23, 22], fill=sole)
    d.rectangle([13, 16, 23, 19], fill=leather)
    d.rectangle([14, 4, 22, 6], fill=(100, 60, 30))  # cuff
    # Buckles
    d.rectangle([3, 10, 7, 12], fill=(200, 180, 60))
    d.rectangle([16, 10, 20, 12], fill=(200, 180, 60))
    save(img, "item_feet")


def make_item_ring():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    gold = (220, 200, 60)
    dark_g = (180, 160, 30)
    # Ring band
    d.ellipse([4, 6, 20, 20], fill=gold)
    d.ellipse([6, 8, 18, 18], fill=(0, 0, 0, 0))
    # Inner shadow
    d.arc([5, 7, 19, 19], 180, 360, fill=dark_g, width=1)
    # Gem setting
    d.ellipse([8, 2, 16, 10], fill=gold)
    # Gem
    d.ellipse([9, 3, 15, 9], fill=(60, 100, 220))
    # Gem shine
    d.point([11, 5], fill=(180, 200, 255))
    save(img, "item_ring")


def make_item_necklace():
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    chain = (200, 180, 60)
    # Chain arc
    d.arc([4, 2, 20, 18], 0, 180, fill=chain, width=2)
    # Chain sides
    d.line([(4, 10), (4, 4)], fill=chain, width=2)
    d.line([(20, 10), (20, 4)], fill=chain, width=2)
    # Pendant
    d.polygon([(8, 16), (16, 16), (12, 23)], fill=(180, 40, 40))
    # Pendant outline
    d.polygon([(8, 16), (16, 16), (12, 23)], outline=(220, 60, 60))
    # Gem in pendant
    d.ellipse([10, 16, 14, 20], fill=(220, 60, 80))
    # Shine
    d.point([11, 17], fill=(255, 180, 180))
    save(img, "item_necklace")


# ── Landmark sprites (32×32) ────────────────────────────────────────

def make_landmark_shrine():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    stone = (60, 200, 200)
    dark = (40, 150, 150)
    # Base pedestal
    d.rectangle([6, 22, 26, 28], fill=dark)
    d.rectangle([8, 20, 24, 22], fill=stone)
    # Pillar
    d.rectangle([13, 6, 19, 20], fill=stone)
    # Cross top
    d.rectangle([9, 4, 23, 8], fill=stone)
    d.rectangle([14, 0, 18, 10], fill=stone)
    # Glow
    d.ellipse([10, 10, 22, 22], fill=(60, 220, 220, 60))
    save(img, "landmark_shrine")


def make_landmark_vault():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    gold = (220, 200, 60)
    wood = (140, 90, 40)
    dark = (100, 60, 20)
    # Chest body
    d.rectangle([4, 14, 28, 28], fill=wood)
    # Chest lid
    d.rectangle([4, 10, 28, 16], fill=(160, 110, 50))
    d.arc([4, 4, 28, 18], 180, 360, fill=dark, width=2)
    # Metal bands
    d.rectangle([4, 14, 28, 16], fill=dark)
    d.rectangle([4, 22, 28, 24], fill=dark)
    # Lock
    d.rectangle([13, 16, 19, 22], fill=gold)
    d.rectangle([14, 17, 18, 21], fill=(40, 30, 10))
    # Sparkle
    d.point([8, 8], fill=(255, 255, 200))
    d.point([24, 6], fill=(255, 255, 200))
    save(img, "landmark_vault")


def make_landmark_den():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bone = (200, 60, 60)
    dark = (150, 40, 40)
    # Cave mouth shape
    d.ellipse([2, 8, 30, 30], fill=dark)
    d.ellipse([4, 10, 28, 28], fill=(40, 20, 20))
    # Skull decoration
    d.ellipse([10, 2, 22, 14], fill=bone)
    # Eye sockets
    d.rectangle([12, 6, 15, 10], fill=(40, 20, 20))
    d.rectangle([17, 6, 20, 10], fill=(40, 20, 20))
    # Teeth
    d.polygon([(12, 12), (13, 15), (14, 12)], fill=bone)
    d.polygon([(18, 12), (19, 15), (20, 12)], fill=bone)
    # Red glow from inside
    d.ellipse([10, 16, 22, 26], fill=(100, 20, 10, 80))
    save(img, "landmark_den")


if __name__ == "__main__":
    print("Generating sprites...")
    make_player()
    make_slime()
    make_skeleton()
    make_bat()
    make_archer()
    make_item_sword()
    make_item_helmet()
    make_item_armor()
    make_item_legs()
    make_item_belt()
    make_item_cloak()
    make_item_shoulderpads()
    make_item_feet()
    make_item_ring()
    make_item_necklace()
    make_landmark_shrine()
    make_landmark_vault()
    make_landmark_den()
    print("Done!")
