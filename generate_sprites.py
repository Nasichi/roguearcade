"""Generate the pixel-art sprites for Roguearcade.

Run once to create all PNGs in assets/sprites/.

Characters, enemies and items are drawn as a grid of palette keys on a
``Canvas`` (shapes, stamped rows, symmetric half rows).  ``Canvas.render``
then colors each key, shades every region (light from the top left), adds a
dark outline and, for characters, a drop shadow.  So a sprite only has to
describe its shapes and colors; the shading and outline stay consistent.
"""

import math
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path("assets/sprites")
OUT.mkdir(parents=True, exist_ok=True)

OUTLINE = (28, 22, 38)
_SHADOW_TINT = (40, 24, 70)
_LIGHT_TINT = (255, 246, 222)


def save(img: Image.Image, name: str) -> None:
    img.save(OUT / f"{name}.png")
    print(f"  {name}.png ({img.size[0]}x{img.size[1]})")


def _mix(color, target, t):
    return tuple(round(c + (g - c) * t) for c, g in zip(color, target))


def _code(k: str) -> int:
    """Pixel value for a key: '_' erases (0 = transparent)."""
    return 0 if k == "_" else ord(k)


class Canvas:
    """A grid of one-character palette keys (0 = transparent).

    Every drawing method takes a key; the key '_' erases instead.
    """

    def __init__(self, w: int = 32, h: int = 32) -> None:
        self.w, self.h = w, h
        self.img = Image.new("L", (w, h), 0)
        self.draw = ImageDraw.Draw(self.img)

    # Shapes (PIL boxes are inclusive: (x0, y0, x1, y1))
    def rect(self, box, k):
        self.draw.rectangle(box, fill=_code(k))

    def rrect(self, box, radius, k):
        self.draw.rounded_rectangle(box, radius=radius, fill=_code(k))

    def ellipse(self, box, k):
        self.draw.ellipse(box, fill=_code(k))

    def poly(self, pts, k):
        self.draw.polygon(pts, fill=_code(k))

    def line(self, pts, k, width=1):
        self.draw.line(pts, fill=_code(k), width=width)

    def arc(self, box, start, end, k, width=1):
        self.draw.arc(box, start, end, fill=_code(k), width=width)

    def px(self, points, k):
        for p in points:
            self.img.putpixel(p, _code(k))

    def stamp(self, x, y, rows):
        """Paint rows of keys at (x, y). '.' leaves a pixel alone, '_' erases it."""
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch == ".":
                    continue
                self.img.putpixel((x + dx, y + dy), _code(ch))

    def sym(self, y, rows):
        """Stamp left-half rows (right-aligned to the center) mirrored onto both halves."""
        half = self.w // 2
        full = []
        for row in rows:
            assert len(row) <= half, row
            row = row.rjust(half, ".")
            full.append(row + row[::-1])
        self.stamp(0, y, full)

    def render(self, palette, flat="", outline=OUTLINE, shadow=0, shade=True):
        """Color, shade and outline the keys.

        ``flat`` keys skip shading (eyes, gems, glows).  ``shadow`` is the
        width of the drop shadow ellipse under the sprite (0 = none).
        """
        keys = self.img.load()
        w, h = self.w, self.h
        out = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        def differs(x, y, k):
            return not (0 <= x < w and 0 <= y < h) or keys[x, y] != k

        for y in range(h):
            for x in range(w):
                k = keys[x, y]
                if not k:
                    continue
                color = palette[chr(k)]
                rgb, alpha = color[:3], (color[3] if len(color) == 4 else 255)
                if shade and chr(k) not in flat:
                    if differs(x + 1, y, k) or differs(x, y + 1, k):
                        rgb = _mix(rgb, _SHADOW_TINT, 0.38)
                    elif differs(x - 1, y, k) or differs(x, y - 1, k):
                        rgb = _mix(rgb, _LIGHT_TINT, 0.32)
                out.putpixel((x, y), (*rgb, alpha))
        if outline is not None:
            out = _outline(out, outline)
        if shadow:
            base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            cx = w / 2
            ImageDraw.Draw(base).ellipse(
                [cx - shadow / 2, h - 5, cx + shadow / 2 - 1, h - 1], fill=(0, 0, 0, 75)
            )
            base.alpha_composite(out)
            out = base
        return out


# ── Player (32×32) ───────────────────────────────────────────────────
# Equipment overlays (equip_<slot>.png) are drawn on the same 32×32 grid,
# so their rows line up with the body parts below.

PLAYER_PALETTE = {
    "H": (122, 74, 44),     # hair
    "S": (238, 190, 150),   # skin
    "A": (238, 190, 150),   # hands
    "E": (40, 30, 46),      # eyes
    "T": (62, 154, 92),     # tunic
    "U": (62, 154, 92),     # sleeves
    "B": (112, 72, 42),     # belt
    "b": (236, 196, 84),    # buckle
    "P": (86, 78, 116),     # trousers
    "K": (104, 64, 40),     # boots
}


def make_player():
    c = Canvas()
    c.sym(1, [
        "HHHHH",              # 1
        "HHHHHHH",            # 2
        "HHHHHHHH",           # 3
        "HHHHHHHH",           # 4
        "HHHSHHSS",           # 5 fringe
        "HSSSSSSS",           # 6
        "HSSSESSS",           # 7 eyes
        "HSSSESSS",           # 8
        "HSSSSSSS",           # 9
        "SSSSSSS",            # 10
        "SSSSSS",             # 11
        "SS",                 # 12 neck
        "TTTTTTT",            # 13 shoulders
        "UUTTTTTT",           # 14
        "UUU.TTTTT",          # 15
        "UUU.TTTTT",          # 16
        "UUU.TTTTT",          # 17
        "AAA.TTTTT",          # 18 hands
        "AAA.BBBbb",          # 19 belt
        "TTTTT",              # 20
        "TTTTT",              # 21
        "PPPP.",              # 22
        "PPPP.",              # 23
        "PPPP.",              # 24
        "KKKK.",              # 25
        "KKKKK.",             # 26
        "KKKKK.",             # 27
    ])
    save(c.render(PLAYER_PALETTE, flat="Eb", shadow=18), "player")


EQUIP_PALETTE = {
    "M": (176, 186, 204),   # steel
    "N": (122, 130, 156),   # dark steel
    "G": (236, 190, 70),    # gold trim
    "R": (206, 54, 64),     # plume / red cloth
    "J": (90, 200, 255),    # gem
    "C": (104, 58, 150),    # cloak
    "L": (132, 84, 46),     # leather
    "l": (96, 60, 34),      # dark leather
    "K": (44, 36, 52),      # dark gap
}


def make_equip_overlays():
    """One overlay per equipment slot, aligned with player.png."""
    def overlay(name, rows_at, flat="JK", outline=OUTLINE):
        c = Canvas()
        for y, rows in rows_at:
            c.sym(y, rows)
        save(c.render(EQUIP_PALETTE, flat=flat, outline=outline), f"equip_{name}")

    overlay("helmet", [(0, [
        "R",                  # 0 plume
        "MMMMR",              # 1
        "MMMMMMMM",           # 2
        "MMMMMMMMM",          # 3
        "MMMMMMMMM",          # 4
        "GGGGGGGGG",          # 5 brim
        "NN......N",          # 6 cheek guards + nasal
        "NN......N",          # 7
        "NN.......",          # 8
        "N........",          # 9
    ])])
    overlay("armor", [(13, [
        "MMMMMMM",            # 13
        "MMMMMM",             # 14
        "MMMMG",              # 15
        "MMMMM",              # 16
        "NNNNN",              # 17
        "MMMMM",              # 18
    ])])
    overlay("shoulderpads", [(11, [
        "N.......",           # 11 spike
        "NMMN.....",          # 12
        "MMMMMN....",         # 13
        "MMMMMN....",         # 14
        "NNNN......",         # 15
    ])])
    # Drawn behind the body: only the edges past the silhouette show
    overlay("cloak", [(12, [
        "CCCC",               # 12
        "CCCCCCCC",           # 13
        "CCCCCCCCC",          # 14
        "CCCCCCCCCC",         # 15
        "CCCCCCCCCCC",        # 16
        "CCCCCCCCCCC",        # 17
        "CCCCCCCCCCC",        # 18
        "CCCCCCCCCCCC",       # 19
        "CCCCCCCCCCCC",       # 20
        "CCCCCCCCCCCC",       # 21
        "CCCCCCCCCCCC",       # 22
        "CCCCCCCCCCCC",       # 23
        "CCCCCCCCCCCC",       # 24
        "CC.CCCC.CCCC",       # 25 tattered hem
        "C...CC...CCC",       # 26
    ])])
    overlay("belt", [(18, [
        "GG",                 # 18 buckle
        "llLLLGK",            # 19
        "llLLLGG",            # 20
        "ll",                 # 21 pouch
    ])])
    overlay("legs", [(21, [
        "MMMMM",              # 21
        "MMMM.",              # 22
        "NNNN.",              # 23 knee
        "MMMM.",              # 24
    ])])
    overlay("feet", [(24, [
        "NNNNN.",             # 24
        "MMMMM.",             # 25
        "MMMMMM.",            # 26
        "NNNNNN.",            # 27 sole
    ])])
    overlay("necklace", [(13, [
        "G..",                # 13
        "G...",               # 14
        "GG",                 # 15
        "J",                  # 16 pendant
        "J",                  # 17
    ])], outline=None)
    # Rings sit on one hand each: ring = screen right, ring2 = screen left
    for name, x in (("ring", 22), ("ring2", 7)):
        c = Canvas()
        c.stamp(x, 19, ["GJG"])
        save(c.render(EQUIP_PALETTE, flat="GJ", outline=None), f"equip_{name}")


# ── Slimes (32×32) ───────────────────────────────────────────────────

SLIME_PALETTE = {
    "G": (92, 206, 96),     # body
    "L": (214, 255, 200),   # shine
    "W": (250, 252, 246),   # eye white
    "K": (26, 40, 30),      # pupil / mouth
}


def make_slime():
    c = Canvas()
    c.sym(10, [
        "GG",                 # 10
        "GGG",                # 11
        "GGGGG",              # 12
        "GGGGGGG",            # 13
        "GGGGGGGG",           # 14
        "GGGGGGGGG",          # 15
        "GGGGWWWGGGG",        # 16 eyes
        "GGGGWKWGGGG",        # 17
        "GGGGWKWGGGG",        # 18
        "GGGGGGGGGGG",        # 19
        "GGGGGGGGGKGG",       # 20 mouth
        "GGGGGGGGGGKK",       # 21
        "GGGGGGGGGGGG",       # 22
        "GGGGGGGGGGGG",       # 23
        "GGGGGGGGGGG",        # 24
        "GGGGGGGGGG",         # 25
        "GGGGGGGG",           # 26
    ])
    c.px([(12, 13), (13, 13), (10, 14), (11, 14), (9, 15), (8, 18)], "L")
    save(c.render(SLIME_PALETTE, flat="LWK", shadow=24), "slime")


def make_big_slime():
    pal = dict(SLIME_PALETTE, G=(66, 172, 72), g=(46, 132, 56))
    c = Canvas()
    c.sym(3, [
        "GGG",                # 3
        "GGGGG",              # 4
        "GGGGGGGG",           # 5
        "GGGGGGGGGG",         # 6
        "GGGGGGGGGGGG",       # 7
        "GGGGGGGGGGGGG",      # 8
        "GGGGKKGGGGGGGG",     # 9 angry brows
        "GGGGGGKKGGGGGGG",    # 10
        "GGGGWWWWKGGGGGG",    # 11
        "GGGGWWWKKGGGGGG",    # 12
        "GGGGWWWKKGGGGGG",    # 13
        "GGGGGWWWGGGGGGG",    # 14
        "GGGGGGGGGGGGGGG",    # 15
        "GGGGGGGGGGKKKKK",    # 16 mouth
        "GGGGGGGGGKKWKWK",    # 17 teeth
        "GGGGGGGGGGKKKKK",    # 18
        "GGGGGGGGGGGGGGG",    # 19
        "GGGGGGGGGGGGGGG",    # 20
        "GGGGGGGGGGGGGGG",    # 21
        "GGGGGGGGGGGGGGG",    # 22
        "GGGGGGGGGGGGGGG",    # 23
        "GGGGGGGGGGGGGGG",    # 24
        "GGGGGGGGGGGGGG",     # 25
        "GGGGGGGGGGGG",       # 26
        "GGGGGGGGG",          # 27
    ])
    # Small slimes waiting inside
    c.ellipse((6, 19, 12, 24), "g")
    c.ellipse((19, 21, 24, 25), "g")
    c.px([(11, 6), (12, 6), (9, 7), (10, 7), (7, 8), (6, 10), (4, 13)], "L")
    save(c.render(pal, flat="LWK", shadow=30), "big_slime")


# ── Skeletons (32×32) ────────────────────────────────────────────────

SKELETON_PALETTE = {
    "W": (224, 220, 200),   # bone
    "A": (224, 220, 200),   # arm bones
    "D": (58, 50, 62),      # sockets / gaps
    "r": (255, 92, 70),     # ember eyes
    "C": (64, 98, 62),      # hood cloth
    "Y": (150, 96, 50),     # bow
    "s": (236, 232, 214),   # bow string
    "M": (132, 142, 170),   # steel
    "N": (88, 96, 128),     # dark steel
    "Q": (74, 96, 164),     # shield
    "G": (236, 190, 70),    # gold
}


def _skeleton(c: Canvas) -> None:
    c.sym(1, [
        "WWWWWW",             # 1
        "WWWWWWW",            # 2
        "WWWWWWWW",           # 3
        "WWWWWWWW",           # 4
        "WWDDDWWW",           # 5 sockets
        "WWDrDWWW",           # 6
        "WWWDWWWW",           # 7
        "WWWWWWD",            # 8 nose
        "WDWDWW",             # 9 teeth
        "WWWWW",              # 10
        "W",                  # 11 neck
        "AAWWWWWW",           # 12 collarbones
        "AA.WDDDDW",          # 13 ribs
        "AA.WWWWWW",          # 14
        "AA.WDDDDW",          # 15
        "AA..WWWWW",          # 16
        "AA...WDDDW",         # 17
        "AA....WWWW",         # 18
        "AA......WW",         # 19
        "A.A...WWWW",         # 20 fingers, pelvis
        "WWWWW",              # 21
        "WW..",               # 22 femurs
        "WW..",               # 23
        "WWWW.",              # 24 knees
        "WW..",               # 25
        "WW..",               # 26
        "WWW..",              # 27 feet
    ])


def make_skeleton():
    c = Canvas()
    _skeleton(c)
    save(c.render(SKELETON_PALETTE, flat="Dr", shadow=16), "skeleton")


def make_archer():
    c = Canvas()
    _skeleton(c)
    # Hood and mantle
    c.sym(0, [
        "C",                  # 0 peak
        "CCCC",               # 1
        "CCCCCCC",            # 2
        "CCCCCCCCC",          # 3
        "CC.......",          # 4
        "CC.......",          # 5
        "CC.......",          # 6
        "CC.......",          # 7
        "CC.......",          # 8
        "CCC......",          # 9
        "CCCC.....",          # 10
        "CCCCCCCCC",          # 11 mantle
        "CCCCCCCCCC",         # 12
    ])
    # Bow held in the right hand (the sprite flips to face its target)
    c.line([(25, 3), (25, 27)], "s")
    c.arc((19, 3, 30, 27), -78, 78, "Y", width=2)
    save(c.render(SKELETON_PALETTE, flat="Drs", shadow=18), "archer")


def make_skeleton_guard():
    c = Canvas()
    _skeleton(c)
    # Helmet
    c.sym(0, [
        "MMMM",               # 0
        "MMMMMMM",            # 1
        "MMMMMMMMM",          # 2
        "MMMMMMMMM",          # 3
        "NNNNNNNNN",          # 4 rim
        "NN......N",          # 5 cheek guards + nasal
        "NN......N",          # 6
        "N........",          # 7
    ])
    # Breastplate over the ribs
    c.sym(12, ["MMMMMM", "MMMMM", "MMMMM", "NNNNN", "MMMM"])
    # Tower shield on the facing side
    c.rrect((18, 9, 29, 27), 3, "Q")
    c.rect((18, 9, 29, 10), "G")
    c.rect((23, 12, 24, 24), "G")
    c.rect((20, 16, 27, 17), "G")
    save(c.render(SKELETON_PALETTE, flat="Dr", shadow=20), "skeleton_guard")


# ── Bat (32×32) ──────────────────────────────────────────────────────

def make_bat():
    pal = {
        "B": (132, 76, 160),    # body
        "M": (96, 52, 128),     # wing membrane
        "m": (62, 30, 86),      # wing bones
        "E": (255, 70, 70),     # eyes
        "F": (250, 250, 240),   # fangs
    }
    c = Canvas()
    c.sym(3, [
        "B...",               # 3 ears
        "BB..",               # 4
        "BBBB",               # 5
        "M.........BBBB",     # 6
        "MM.......BBBBB",     # 7
        "MmM....BBBEBB",      # 8
        "MMmMM..BBBBBB",      # 9
        "MMMmMMMBBBBBB",      # 10
        "MMMMmMMBBBBFB",      # 11
        "MMMMMmMBBBBBB",      # 12
        "MmMMMMmBBBBBB",      # 13
        "MMmMMMMmBBBBB",      # 14
        "MMM.MmMMBBBBB",      # 15 scalloped edge
        "MM...MMM.BBBB",      # 16
        "M.....MM...BB",      # 17
    ])
    save(c.render(pal, flat="EFm", shadow=12), "bat")


# ── Boar (32×32, side view facing right) ─────────────────────────────

def make_boar():
    pal = {
        "F": (146, 94, 62),     # fur
        "H": (146, 94, 62),     # head
        "M": (82, 50, 36),      # bristles
        "L": (104, 66, 44),     # near legs
        "l": (78, 48, 34),      # far legs
        "N": (222, 150, 138),   # snout
        "n": (90, 40, 40),      # nostrils
        "T": (250, 244, 222),   # tusks
        "E": (255, 70, 40),     # eye
        "R": (104, 62, 42),     # ear
    }
    c = Canvas()
    c.rect((9, 21, 11, 27), "l")
    c.rect((22, 21, 24, 27), "l")
    for bx in range(5, 22, 3):
        c.poly([(bx, 13), (bx + 2, 6 + (bx % 2)), (bx + 4, 13)], "M")
    c.ellipse((3, 9, 25, 25), "F")
    c.rect((5, 21, 7, 27), "L")
    c.rect((18, 21, 20, 27), "L")
    c.line([(3, 13), (1, 11)], "M")
    c.ellipse((18, 10, 29, 23), "H")
    c.poly([(20, 11), (21, 5), (24, 10)], "R")
    c.ellipse((25, 15, 30, 21), "N")
    c.px([(27, 17), (29, 17)], "n")
    c.px([(24, 20), (24, 21), (25, 22), (26, 22), (26, 21)], "T")
    c.px([(23, 14), (24, 14)], "E")
    save(c.render(pal, flat="EnT", shadow=26), "boar")


# ── Bomb Beetle (32×32, top-down facing up) ──────────────────────────

def make_bomb_beetle():
    pal = {
        "S": (222, 92, 42),     # shell
        "D": (110, 36, 22),     # seam
        "Y": (255, 214, 64),    # warning spots
        "H": (72, 40, 36),      # head
        "L": (58, 34, 30),      # legs
        "E": (255, 250, 230),   # eyes
        "F": (170, 130, 80),    # fuse
        "P": (255, 240, 130),   # spark
        "p": (255, 150, 50),    # spark glow
    }
    c = Canvas()
    for a, b in (((11, 13), (4, 10)), ((11, 18), (3, 18)), ((11, 22), (5, 27))):
        c.line([a, b], "L", width=2)
        c.line([(31 - a[0], a[1]), (31 - b[0], b[1])], "L", width=2)
    c.ellipse((7, 9, 24, 28), "S")
    c.rect((15, 10, 16, 27), "D")
    c.sym(13, [
        "YY.....",            # 13
        "YYY....",            # 14
        "YY.....",            # 15
    ])
    c.sym(20, ["YYY...", "YYY...", ".Y...."])
    c.ellipse((11, 3, 20, 11), "H")
    c.line([(12, 4), (9, 0)], "L")
    c.line([(19, 4), (22, 0)], "L")
    c.px([(13, 6), (18, 6)], "E")
    # Fuse out of the back, lit
    c.line([(16, 27), (18, 29)], "F")
    c.px([(19, 30)], "P")
    c.px([(20, 30), (19, 29)], "p")
    save(c.render(pal, flat="DYEPp", shadow=18), "bomb_beetle")


# ── Wraith (32×32, translucent) ──────────────────────────────────────

def make_wraith():
    pal = {
        "R": (150, 170, 226, 215),   # robe
        "A": (122, 140, 204, 215),   # sleeves
        "c": (206, 226, 255, 230),   # claws
        "K": (18, 16, 36, 240),      # hood darkness
        "E": (160, 255, 255),        # eyes
    }
    c = Canvas()
    c.sym(1, [
        "RRRRR",              # 1
        "RRRRRRR",            # 2
        "RRRRRRRR",           # 3
        "RRRRKKKKK",          # 4
        "RRRKKKKKK",          # 5
        "RRKKKKKKK",          # 6
        "RRKKEEKKK",          # 7 eyes
        "RRKKEEKKK",          # 8
        "RRKKKKKKK",          # 9
        "RRRKKKKKK",          # 10
        "RRRRRKKKKK",         # 11
        "RRRRRRRKKK",         # 12
        "RRRRRRRRRRR",        # 13
        "AARRRRRRRRRRR",      # 14 sleeves reach out
        "AAAA.RRRRRRRRRR",    # 15
        "AAA..RRRRRRRRRR",    # 16
        "cc...RRRRRRRRRR",    # 17 claws
        "c.c..RRRRRRRRRR",    # 18
        "....RRRRRRRRRRR",    # 19
        "....RRRRRRRRRRR",    # 20
        "...RRRRRRRRRRRR",    # 21
        "...RRRRRRRRRRRR",    # 22
        "...RRR.RRRRRRRR",    # 23 tattered hem
        "..RRR..RRR.RRRR",    # 24
        "..RR....RR..RRR",    # 25
        "..R......R...RR",    # 26
        "..............R",    # 27
    ])
    save(c.render(pal, flat="EK", shadow=14), "wraith")


# ── Magma Elemental (32×32) ──────────────────────────────────────────

def make_magma_elemental():
    pal = {
        "H": (92, 58, 50),      # head
        "S": (92, 58, 50),      # shoulder boulders
        "B": (78, 48, 44),      # body
        "A": (92, 58, 50),      # arms
        "F": (104, 66, 56),     # fists
        "G": (78, 48, 44),      # legs
        "L": (255, 118, 26),    # lava
        "C": (255, 226, 120),   # molten core
        "E": (255, 236, 110),   # eyes
    }
    c = Canvas()
    c.sym(2, [
        "HHHH",               # 2
        "HHHHH",              # 3
        "HHHHHH",             # 4
        "SSSS..HHEEHH",       # 5 eyes
        "SSSSSS.HHHHHH",      # 6
        "SSSSSSSSHHHHHH",     # 7
        "SSSSSSSSBBBBBB",     # 8
        "SSSSSSSBBBBBBB",     # 9
        "SSSSSSBBBBBBBB",     # 10
        "SSSSSBBBBBBBBB",     # 11
        "AAA.BBBBBBBBBB",     # 12
        "AAAA.BBBBBBBBBB",    # 13
        "AAAA.BBBBBBBBBB",    # 14
        "AAAA..BBBBBBBBB",    # 15
        "AAAA..BBBBBBBBB",    # 16
        "AAAA..BBBBBBBBB",    # 17
        "FFFFF..BBBBBBBB",    # 18 fists
        "FFFFF..BBBBBBBB",    # 19
        "FFFFF..BBBBBBBB",    # 20
        "FFF....BBBBBBBB",    # 21
        "GGGG...",            # 22 legs
        "GGGG...",            # 23
        "GGGGG...",           # 24
        "GGGGG...",           # 25
        "GGGGGG...",          # 26
        "GGGGGG...",          # 27
    ])
    # Lava cracks and the molten core
    c.line([(11, 9), (13, 13), (12, 17), (14, 20)], "L")
    c.line([(20, 9), (18, 12), (20, 16), (19, 20)], "L")
    c.line([(4, 7), (7, 9)], "L")
    c.line([(26, 6), (25, 9)], "L")
    c.px([(3, 14), (4, 15), (28, 13), (27, 15), (11, 25), (20, 24)], "L")
    c.ellipse((13, 12, 18, 17), "L")
    c.ellipse((14, 13, 17, 16), "C")
    save(c.render(pal, flat="LCE", shadow=26), "magma_elemental")


# ── Treasure Goblin (32×32) ──────────────────────────────────────────

def make_treasure_goblin():
    pal = {
        "S": (190, 150, 90),    # sack
        "T": (122, 84, 44),     # sack tie
        "C": (255, 214, 60),    # coins
        "G": (124, 186, 72),    # skin
        "Y": (255, 236, 90),    # eyes
        "K": (30, 26, 30),      # pupils / mouth
        "t": (250, 248, 230),   # teeth
        "V": (136, 60, 132),    # vest
        "P": (96, 70, 50),      # trousers
        "F": (70, 50, 40),      # feet
    }
    c = Canvas()
    # Loot sack on its back, bulging over the head
    c.ellipse((13, 2, 30, 20), "S")
    c.rect((17, 3, 20, 5), "T")
    c.ellipse((15, 0, 21, 3), "S")
    c.px([(16, 0), (18, 0), (20, 1), (15, 1), (19, 2)], "C")
    c.sym(9, [
        "GG.....GGGGG",       # 9 ears
        "GGG...GGGGGG",       # 10
        "GGGGGGGGGGG",        # 11
        "GGGGYYGGGG",         # 12 eyes
        "GGGYKGGGG",          # 13
        "GGGGGGGG",           # 14
        "GGKtKKK",            # 15 grin
        "GGGGGG",             # 16
        "VVVVVV",             # 17 vest
        "GG.VVVVVV",          # 18 arms
        "GG.VVVVVV",          # 19
        "GG.VVVVVC",          # 20 coin pouch
        "PPPPP",              # 21
        "PP..",               # 22
        "PP..",               # 23
        "PP..",               # 24
        "FFF..",              # 25
    ])
    c.px([(15, 14), (16, 14)], "G")
    save(c.render(pal, flat="YKtC", shadow=16), "treasure_goblin")


# ── Biome bosses (48×48) ─────────────────────────────────────────────

def make_slime_king():
    pal = dict(SLIME_PALETTE, G=(84, 196, 88), g=(52, 140, 60), Y=(240, 196, 70),
               R=(210, 50, 60), t=(250, 250, 240))
    c = Canvas(48, 48)
    c.ellipse((3, 13, 44, 44), "G")
    c.ellipse((10, 30, 20, 39), "g")
    c.ellipse((28, 32, 37, 40), "g")
    # Crown
    c.rect((14, 8, 33, 13), "Y")
    c.sym(3, ["Y....", "YY...", "YYY..", "YYYY.", "YYYYY"])
    c.px([(23, 10), (24, 10)], "R")
    c.px([(16, 10), (31, 10)], "R")
    # Angry face
    c.sym(18, [
        "KKK.......",        # 18 brows
        "..KK......",        # 19
        ".WWWW.....",        # 20
        ".WWKK.....",        # 21
        ".WWKK.....",        # 22
        "..WW......",        # 23
    ])
    c.rect((16, 27, 31, 30), "K")
    c.px([(18, 27), (21, 27), (24, 27), (27, 27), (29, 27)], "t")
    c.px([(9, 18), (8, 19), (8, 20), (7, 22), (10, 17)], "L")
    save(c.render(pal, flat="LWKtRY", shadow=40), "slime_king")


def make_alpha_boar():
    pal = {
        "F": (120, 76, 50), "H": (120, 76, 50), "M": (60, 36, 28), "m": (230, 230, 220),
        "L": (86, 54, 36), "l": (64, 40, 28), "N": (214, 140, 128), "n": (80, 36, 36),
        "T": (252, 246, 226), "E": (255, 60, 30), "S": (200, 150, 130),
    }
    c = Canvas(48, 48)
    c.rect((13, 34, 16, 43), "l")
    c.rect((32, 34, 35, 43), "l")
    for bx in range(6, 34, 4):
        c.poly([(bx, 17), (bx + 3, 6 + (bx % 3)), (bx + 6, 17)], "M")
    c.line([(10, 14), (30, 10)], "m")  # grey streak in the mane
    c.ellipse((3, 13, 38, 40), "F")
    c.rect((7, 34, 10, 43), "L")
    c.rect((26, 34, 29, 43), "L")
    c.line([(3, 18), (1, 14)], "M", width=2)
    c.ellipse((27, 13, 44, 36), "H")
    c.poly([(29, 15), (31, 5), (36, 13)], "M")
    c.ellipse((38, 22, 46, 31), "N")
    c.px([(41, 25), (44, 25)], "n")
    c.poly([(37, 31), (35, 37), (38, 42), (39, 36), (40, 31)], "T")
    c.px([(34, 19), (35, 19), (34, 20)], "E")
    c.line([(30, 23), (34, 28)], "S")  # scar
    save(c.render(pal, flat="EnTmS", shadow=40), "alpha_boar")


def make_brood_mother():
    pal = {
        "S": (170, 50, 36), "s": (120, 30, 24), "H": (60, 30, 30), "L": (50, 28, 26),
        "Y": (255, 214, 90), "E": (255, 240, 120), "M": (230, 220, 190),
    }
    c = Canvas(48, 48)
    for a, b in (((16, 16), (5, 9)), ((15, 22), (2, 22)), ((16, 29), (4, 36)), ((18, 35), (8, 44))):
        c.line([a, b], "L", width=2)
        c.line([(47 - a[0], a[1]), (47 - b[0], b[1])], "L", width=2)
    c.ellipse((9, 16, 38, 46), "S")
    c.rect((23, 18, 24, 45), "s")
    for box in ((13, 24, 19, 30), (28, 24, 34, 30), (15, 33, 21, 39), (26, 33, 32, 39)):
        c.ellipse(box, "Y")
    c.ellipse((14, 8, 33, 20), "S")
    c.ellipse((17, 2, 30, 12), "H")
    c.poly([(18, 3), (14, 0), (16, 5)], "M")
    c.poly([(29, 3), (33, 0), (31, 5)], "M")
    c.px([(20, 6), (21, 6), (26, 6), (27, 6)], "E")
    save(c.render(pal, flat="EYs", shadow=40), "brood_mother")


def make_bone_lord():
    pal = dict(SKELETON_PALETTE, V=(90, 40, 120), v=(150, 90, 200), Y=(240, 196, 70),
               P=(170, 100, 255))
    c = Canvas(48, 48)
    # Cape behind
    c.poly([(12, 14), (35, 14), (41, 45), (6, 45)], "V")
    c.poly([(16, 16), (31, 16), (33, 44), (14, 44)], "v")
    c.sym(4, [
        "WWWWWW",            # 4 skull
        "WWWWWWWW",          # 5
        "WWWWWWWWW",         # 6
        "WWWDDDWWW",         # 7
        "WWWDrDWWW",         # 8
        "WWWWDWWWW",         # 9
        "WWWWWWWD",          # 10
        "WDWDWDW",           # 11
        "WWWWW",             # 12
        "W",                 # 13 neck
        "AAWWWWWWW",         # 14 shoulders
        "AA.WDDDDW",         # 15
        "AA.WWWWWW",         # 16
        "AA.WDDDDW",         # 17
        "AA..WWWWW",         # 18
        "AA...WDDW",         # 19
        "AA...WWWW",         # 20
        "AA.....WW",         # 21
        "AA...WWWW",         # 22
        ".....WWWW",         # 23
        "......WW.",         # 24
        "......WW.",         # 25
        ".....WWWW",         # 26
        "......WW.",         # 27
        "......WW.",         # 28
        ".....WWW.",         # 29
    ], )
    # Crown
    c.rect((17, 2, 30, 4), "Y")
    c.px([(17, 0), (17, 1), (21, 0), (21, 1), (26, 0), (26, 1), (30, 0), (30, 1)], "Y")
    # Staff in the right hand with a glowing gem
    c.rect((40, 6, 41, 40), "M")
    c.ellipse((37, 2, 44, 9), "P")
    save(c.render(pal, flat="DrP", shadow=36), "bone_lord")


def make_magma_titan():
    pal = {
        "R": (80, 50, 44), "B": (68, 42, 38), "A": (84, 54, 46), "F": (96, 60, 50),
        "H": (60, 40, 36), "L": (255, 118, 26), "C": (255, 226, 120), "E": (255, 236, 110),
    }
    c = Canvas(48, 48)
    c.rect((13, 36, 20, 46), "B")
    c.rect((27, 36, 34, 46), "B")
    c.poly([(8, 16), (16, 8), (31, 8), (39, 16), (37, 37), (10, 37)], "B")
    c.ellipse((1, 13, 13, 27), "A")
    c.ellipse((34, 13, 46, 27), "A")
    c.rect((2, 24, 9, 36), "A")
    c.rect((38, 24, 45, 36), "A")
    c.ellipse((0, 34, 11, 44), "F")
    c.ellipse((36, 34, 47, 44), "F")
    c.ellipse((16, 1, 31, 14), "H")
    c.poly([(16, 5), (10, 0), (15, 2)], "R")
    c.poly([(31, 5), (37, 0), (32, 2)], "R")
    c.px([(19, 7), (20, 7), (27, 7), (28, 7)], "E")
    c.line([(14, 14), (19, 22), (16, 30), (20, 35)], "L", width=2)
    c.line([(33, 14), (29, 20), (32, 27), (28, 35)], "L", width=2)
    c.line([(4, 17), (8, 22)], "L")
    c.line([(43, 17), (39, 22)], "L")
    c.px([(4, 38), (6, 40), (41, 38), (43, 40), (16, 42), (30, 42)], "L")
    c.ellipse((19, 17, 28, 26), "L")
    c.ellipse((21, 19, 26, 24), "C")
    save(c.render(pal, flat="LCE", shadow=42), "magma_titan")


# ── Outer areas: enemies (32×32) ─────────────────────────────────────

def make_frost_wolf():
    pal = {"F": (200, 220, 240), "H": (200, 220, 240), "D": (130, 160, 200), "L": (150, 175, 210),
           "E": (90, 220, 255), "N": (40, 40, 60), "T": (240, 248, 255)}
    c = Canvas()
    c.rect((8, 21, 10, 27), "L")
    c.rect((20, 21, 22, 27), "L")
    c.poly([(3, 14), (0, 9), (2, 8), (6, 13)], "D")   # tail
    c.ellipse((3, 11, 24, 24), "F")
    c.poly([(6, 12), (10, 8), (14, 12), (18, 8), (22, 12)], "D")  # frosty ruff
    c.rect((12, 21, 14, 27), "L")
    c.rect((24, 20, 26, 27), "L")
    c.ellipse((19, 9, 29, 19), "H")
    c.poly([(21, 10), (22, 4), (25, 9)], "D")
    c.poly([(25, 13), (31, 15), (31, 17), (25, 18)], "T")
    c.px([(30, 15)], "N")
    c.px([(24, 12), (25, 12)], "E")
    save(c.render(pal, flat="ENT", shadow=24), "frost_wolf")


def make_ice_golem():
    pal = {"B": (150, 200, 235), "S": (190, 230, 255), "A": (140, 190, 230), "K": (40, 70, 120),
           "E": (120, 255, 255)}
    c = Canvas()
    c.sym(2, [
        "BBBB",                # 2 head
        "BBBBB",               # 3
        "BKEEB",               # 4
        "BBBBB",               # 5
        "S....BBBB",           # 6 shoulder crystals
        "SS..BBBBBB",          # 7
        "SSSBBBBBBBB",         # 8
        "SSSBBBBBBBB",         # 9
        "AAA.BBBBBBB",         # 10
        "AAA.BBKBBBB",         # 11
        "AAA.BBBKBBB",         # 12
        "AAA.BBBBBBB",         # 13
        "AAA.BBBBBBB",         # 14
        "AAA..BBBBBB",         # 15
        "AAAA.BBBBBB",         # 16
        "AAAA.BBBBB.",         # 17
        ".....BBB...",         # 18
        ".....BBB...",         # 19
        "....BBBB...",         # 20
        "....BBBB...",         # 21
        "...BBBBB...",         # 22
    ])
    c.line([(12, 12), (15, 16)], "K")
    save(c.render(pal, flat="EK", shadow=22), "ice_golem")


def make_shade():
    pal = {"R": (60, 40, 90, 220), "K": (10, 6, 20, 245), "E": (220, 120, 255), "A": (50, 30, 80, 220)}
    c = Canvas()
    c.sym(2, [
        "RRRR", "RRRRRR", "RRRKKKK", "RRKKKKK", "RKKEEKK", "RKKEEKK", "RKKKKKK", "RRKKKKK",
        "RRRRKKK", "RRRRRRRR", "ARRRRRRRR", "AA.RRRRRRR", "AA.RRRRRRR", "A...RRRRRRR",
        "....RRRRRRR", "...RRRRRRRR", "...RRR.RRRR", "..RRR...RRR", "..RR....RRR", "..R......RR",
        ".........R.",
    ])
    save(c.render(pal, flat="EK", shadow=12), "shade")


def make_void_caster():
    pal = {"R": (110, 50, 160), "r": (150, 90, 210), "K": (20, 12, 30), "E": (255, 200, 255),
           "O": (200, 120, 255), "o": (250, 220, 255), "S": (200, 180, 220)}
    c = Canvas()
    c.sym(6, [
        "RRRR", "RRRRRR", "RRKKKK", "RKKEKK", "RKKKKK", "RRRKKK", "RRRRRRRR", "SSRRRRRRR",
        "SS.RRrRRR", "...RRrRRR", "...RRrRRRR", "..RRRrRRRR", "..RRRrRRRR", "..RRRRRRRRR",
        ".RRRRRRRRRR", ".RRRRRRRRRR", ".RRRRRRRRRR",
    ])
    c.ellipse((11, 0, 20, 7), "O")
    c.ellipse((13, 2, 18, 5), "o")
    save(c.render(pal, flat="EKOo", shadow=20), "void_caster")


def make_abyssal_horror():
    pal = {"B": (110, 24, 56), "b": (70, 12, 36), "M": (20, 4, 10), "T": (240, 236, 220),
           "E": (255, 220, 60), "t": (150, 40, 80)}
    c = Canvas()
    for a, b in (((8, 20), (2, 28)), ((12, 24), (8, 30)), ((23, 24), (27, 30)), ((20, 22), (29, 27))):
        c.line([a, b], "t", width=2)
    c.ellipse((3, 3, 28, 26), "B")
    c.ellipse((6, 10, 25, 24), "M")
    c.sym(10, ["T.T.T.", "......", "......", "......", "......", ".T.T.T"])
    c.px([(9, 6), (14, 4), (21, 6), (17, 5), (25, 9), (5, 9)], "E")
    save(c.render(pal, flat="MTE", shadow=24), "abyssal_horror")


def make_soul_reaper():
    pal = dict(SKELETON_PALETTE, C=(40, 150, 130), c=(80, 220, 180), I=(170, 180, 200),
               G=(80, 255, 200))
    c = Canvas()
    _skeleton(c)
    c.sym(0, [
        "CCCCC", "CCCCCCC", "CCCCCCCC", "CCCCCCCCC", "CC.......", "CC.......", "CC.......",
        "CC.......", "CCC......", "CCCC.....", "CCCCC....", "CCCCCCCCC", "CCCCCCCCCC",
    ])
    c.px([(12, 6), (19, 6)], "G")
    c.line([(27, 2), (27, 29)], "I", width=2)  # scythe, blade arcing over the hood
    c.poly([(28, 1), (19, 0), (12, 3), (20, 2), (28, 4)], "I")
    save(c.render(pal, flat="DrG", shadow=18), "soul_reaper")


# ── Outer areas: bosses (48×48) ───────────────────────────────────────

def make_frost_wyrm():
    pal = {"B": (130, 190, 235), "S": (200, 235, 255), "W": (90, 140, 200), "H": (240, 250, 255),
           "E": (60, 255, 255), "K": (20, 40, 70), "T": (250, 250, 255)}
    c = Canvas(48, 48)
    c.poly([(2, 12), (16, 22), (14, 34), (4, 28)], "W")        # wings
    c.poly([(45, 12), (31, 22), (33, 34), (43, 28)], "W")
    c.ellipse((12, 20, 35, 46), "B")
    c.ellipse((17, 28, 30, 44), "S")
    c.ellipse((13, 4, 34, 24), "B")
    c.poly([(15, 8), (9, 0), (18, 5)], "H")
    c.poly([(32, 8), (38, 0), (29, 5)], "H")
    c.ellipse((17, 14, 30, 25), "S")
    c.px([(18, 11), (19, 11), (28, 11), (29, 11), (18, 12), (29, 12)], "E")
    c.rect((20, 21, 27, 22), "K")
    c.px([(21, 21), (23, 21), (25, 21)], "T")
    for x, y in ((24, 20), (19, 25), (29, 25)):
        c.px([(x, y)], "H")
    save(c.render(pal, flat="EKT", shadow=38), "frost_wyrm")


def make_umbral_king():
    pal = {"R": (60, 30, 100, 230), "r": (90, 50, 140, 230), "K": (8, 4, 16, 250),
           "E": (230, 150, 255), "Y": (200, 170, 255), "O": (170, 90, 240)}
    c = Canvas(48, 48)
    c.poly([(10, 14), (37, 14), (46, 46), (1, 46)], "R")
    c.poly([(16, 16), (31, 16), (36, 44), (11, 44)], "r")
    c.ellipse((13, 4, 34, 24), "R")
    c.ellipse((16, 8, 31, 22), "K")
    c.px([(19, 13), (20, 13), (27, 13), (28, 13), (19, 14), (28, 14)], "E")
    c.rect((15, 2, 32, 4), "Y")
    c.px([(15, 0), (15, 1), (20, 0), (20, 1), (27, 0), (27, 1), (32, 0), (32, 1)], "Y")
    c.ellipse((20, 27, 27, 34), "O")
    save(c.render(pal, flat="KEO", shadow=40), "umbral_king")


def make_the_devourer():
    pal = {"B": (120, 20, 60), "b": (80, 10, 40), "M": (15, 2, 8), "T": (245, 240, 225),
           "E": (255, 220, 60), "t": (160, 40, 90), "G": (255, 80, 110)}
    c = Canvas(48, 48)
    for i in range(8):
        a = i * math.pi / 4 + 0.3
        c.line([(24 + math.cos(a) * 16, 24 + math.sin(a) * 16),
                (24 + math.cos(a) * 23, 24 + math.sin(a) * 23)], "t", width=3)
    c.ellipse((4, 4, 43, 43), "B")
    c.ellipse((11, 11, 36, 36), "M")
    for i in range(12):
        a = i * math.pi / 6
        c.px([(round(23.5 + math.cos(a) * 11), round(23.5 + math.sin(a) * 11))], "T")
    c.ellipse((20, 20, 27, 27), "G")
    for x, y in ((12, 7), (22, 5), (33, 7), (39, 15), (7, 15), (40, 30), (6, 31)):
        c.px([(x, y), (x + 1, y)], "E")
    save(c.render(pal, flat="MTEG", shadow=40), "the_devourer")


# Shared sword palette (swing sprite + inventory icon)
SWORD_PALETTE = {
    "O": (28, 28, 40),      # outline
    "L": (238, 244, 252),   # steel highlight
    "M": (192, 202, 218),   # steel
    "F": (150, 164, 190),   # fuller (groove)
    "D": (124, 134, 158),   # steel shadow
    "G": (244, 204, 84),    # gold
    "h": (255, 238, 160),   # gold highlight
    "g": (170, 118, 40),    # gold shadow
    "W": (126, 82, 46),     # leather
    "w": (86, 54, 30),      # leather shadow
    "R": (214, 44, 70),     # gem
    "r": (255, 160, 170),   # gem highlight
}


def _from_rows(rows, palette):
    """Build an image from equal-length strings; '.' is transparent."""
    img = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        assert len(row) == len(rows[0]), row
        for x, ch in enumerate(row):
            if ch != ".":
                img.putpixel((x, y), (*palette[ch], 255))
    return img


def _outline(img, color):
    """Add a 1px outline around all opaque pixels (4-neighbourhood)."""
    out = img.copy()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            if img.getpixel((x, y))[3]:
                continue
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h and img.getpixel((nx, ny))[3]:
                    out.putpixel((x, y), (*color, 255))
                    break
    return out


# ── Sword swing sprite (15×58, tip up; drawn rotated and scaled to reach) ──
def make_sword_blade():
    rows = [
        # Tip
        ".......O.......",
        "......OLO......",
        ".....OLMDO.....",
        ".....OLMDO.....",
        # Blade (fuller starts a little below the tip)
        *["....OLMMMDO...."] * 4,
        *["....OLMFMDO...."] * 30,
        *["....OLMMMDO...."] * 3,
        # Crossguard with gem
        ".OOOOOOOOOOOOO.",
        "OhGGGGGhGGGGGgO",
        "OGgggggRgggggGO",
        ".OOOOOOOOOOOOO.",
        # Wrapped grip
        *[".....OWwWO.....", ".....OwWwO....."] * 4,
        # Pommel
        ".....OOOOO.....",
        "....OGhGGgO....",
        "....OGRrRgO....",
        "....OgGGggO....",
        ".....OOOOO.....",
    ]
    save(_from_rows(rows, SWORD_PALETTE), "sword_blade")


# ── Item sprites (24×24) ─────────────────────────────────────────────

def make_item_sword():
    """Inventory icon: the swing sword, diagonal (tip top-right)."""
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    P = SWORD_PALETTE

    def px(x, y, key):
        img.putpixel((x, y), (*P[key], 255))

    # Blade: three "/" diagonals (x + y = 22, 23, 24) = highlight, steel, shadow
    for x in range(9, 22):
        for diag, key in ((22, "L"), (23, "M"), (24, "D")):
            y = diag - x
            if 0 <= y < 24 and not (diag == 22 and x == 21) and not (diag == 24 and x == 9):
                px(x, y, key)
    px(22, 1, "L")  # tip
    # Crossguard: "\" line through the blade base, gem in the middle
    for x, y, k in ((5, 12, "g"), (6, 13, "G"), (7, 14, "h"), (8, 15, "R"),
                    (9, 16, "G"), (10, 17, "G"), (11, 18, "g")):
        px(x, y, k)
    # Grip (continues the blade line) and pommel
    for x, y, k in ((7, 16, "W"), (6, 17, "w"), (5, 18, "W"),
                    (3, 19, "h"), (4, 19, "G"), (3, 20, "G"), (4, 20, "g")):
        px(x, y, k)
    save(_outline(img, P["O"]), "item_sword")



ITEM_PALETTE = {
    "M": (184, 194, 212),   # steel
    "N": (124, 132, 160),   # dark steel
    "G": (240, 196, 72),    # gold
    "g": (176, 122, 42),    # dark gold
    "R": (212, 56, 66),     # red
    "L": (140, 90, 50),     # leather
    "l": (100, 62, 36),     # dark leather
    "C": (110, 62, 160),    # cloth
    "c": (70, 36, 108),     # cloth lining
    "J": (80, 190, 255),    # gem
    "j": (220, 250, 255),   # gem shine
    "K": (30, 26, 40),      # dark gap
}


def _item(c: Canvas, name: str, flat: str = "Jj") -> None:
    save(c.render(ITEM_PALETTE, flat=flat), name)


def make_item_helmet():
    c = Canvas(24, 24)
    c.sym(1, [
        "RR",                 # 1 plume
        "RRR",                # 2
        "RR",                 # 3
        "MMMMMG",             # 4
        "MMMMMMG",            # 5
        "MMMMMMMG",           # 6
        "MMMMMMMMG",          # 7
        "MMMMMMMMG",          # 8
        "MMMMMMMMG",          # 9
        "MKKKKKKKK",          # 10 visor slit
        "MMMMMMMMG",          # 11
        "MMMKMMKMG",          # 12 breathing holes
        "MMMMMMMMG",          # 13
        "MMMKMMKMG",          # 14
        "MMMMMMMMG",          # 15
        "MMMMMMMG",           # 16
        "GGGGGGGGG",          # 17 rim
    ])
    _item(c, "item_helmet", flat="K")


def make_item_armor():
    c = Canvas(24, 24)
    c.sym(2, [
        "MMM...",             # 2 shoulders, neck opening
        "MMMMMG..",           # 3
        "MMMMMMMGGG",         # 4
        "MMMMMMMMMMG",        # 5
        "MMMMMMMMMG",         # 6
        "MMMMMMMMG",          # 7
        "MMMMMMMMG",          # 8
        "NNNNNNNNG",          # 9 plate edge
        "MMMMMMMMG",          # 10
        "MMMMMMMMG",          # 11
        "NNNNNNNNG",          # 12
        "MMMMMMMMG",          # 13
        "GGGGGGGGG",          # 14 waist trim
        "LLLLLLLL",           # 15 tassets
        "LLL.LLLL",           # 16
        "LLL.LLLL",           # 17
        "lll.llll",           # 18
    ])
    _item(c, "item_armor")


def make_item_legs():
    c = Canvas(24, 24)
    c.sym(2, [
        "lllllllll",          # 2 waistband
        "MMMMMMMMM",          # 3
        "MMMMMMMMM",          # 4
        "MMMMMMM..",          # 5
        "MMMMMMM..",          # 6
        "MMMMMMM..",          # 7
        "MMMMMMM..",          # 8
        "NNNNNNN..",          # 9
        "NGGGGGN..",          # 10 knee cops
        "NGJJGN...",          # 11
        "NGGGGGN..",          # 12
        "NNNNNNN..",          # 13
        "MMMMMMM..",          # 14
        "MMMMMMM..",          # 15
        "MMMMMMM..",          # 16
        "MMMMMMM..",          # 17
        "MMMMMMM..",          # 18
        "NNNNNNN..",          # 19
    ])
    _item(c, "item_legs")


def make_item_belt():
    c = Canvas(24, 24)
    c.ellipse((1, 5, 22, 19), "L")
    c.ellipse((4, 8, 19, 15), "l")
    c.ellipse((5, 8, 18, 13), "_")
    c.px([(4, 13), (7, 16), (16, 16), (19, 13)], "G")
    c.sym(14, [
        "GGGG",               # 14 buckle
        "GKKK",               # 15
        "GKGG",               # 16 prong
        "GKKK",               # 17
        "GGGG",               # 18
    ])
    _item(c, "item_belt", flat="GK")


def make_item_cloak():
    c = Canvas(24, 24)
    c.sym(1, [
        "CCC",                # 1 hood
        "CCCCC",              # 2
        "CCCCCC",             # 3
        "CCCcccc",            # 4
        "CCCccc",             # 5
        "CCCCGJ",             # 6 clasp
        "CCCCCC",             # 7
        "CCCCCCC",            # 8
        "CCCCCCCc",           # 9
        "CCCCCCCc",           # 10
        "CCCCCCCCc",          # 11
        "CCCCCCCCc",          # 12
        "CCCCCCCCcc",         # 13
        "CCCCCCCCcc",         # 14
        "CCCCCCCCCcc",        # 15
        "CCCCCCCCCcc",        # 16
        "CCCCCCCCCcc",        # 17
        "CCCCCCCCCCcc",       # 18
        "CCCCCCCCCCcc",       # 19
        "GG.GGG.GGGcc",       # 20 gold hem
        "G...G...G.cc",       # 21
    ])
    _item(c, "item_cloak")


def make_item_shoulderpads():
    c = Canvas(24, 24)
    c.sym(3, [
        "......G....",        # 3 spike
        "....MMMM...",        # 4
        "..MMMMMMM..",        # 5
        ".MMMMMMMMM.",        # 6
        "MMMMMMMMMM.",        # 7
        "GGGGGGGGGG.",        # 8
        "NNNNNNNNN..",        # 9
        "NNNNNNNN...",        # 10
        "GGGGGGG....",        # 11
        "MMMMMM.....",        # 12
        "MMMM.......",        # 13
        "GG.........",        # 14
    ])
    _item(c, "item_shoulderpads")


def make_item_feet():
    c = Canvas(24, 24)
    c.sym(3, [
        "..llllll.",          # 3 cuff
        "..llllll.",          # 4
        "...LLLLL.",          # 5
        "...LLLLL.",          # 6
        "...LLLLL.",          # 7
        "...LLLLL.",          # 8
        "...GGGGG.",          # 9 buckle strap
        "...LLLLL.",          # 10
        "...LLLLL.",          # 11
        "..LLLLLL.",          # 12
        "LLLLLLLL.",          # 13
        "LLLLLLLL.",          # 14
        "LLLLLLLL.",          # 15
        "LLLLLLLL.",          # 16
        "KKKKKKKK.",          # 17 sole
    ])
    _item(c, "item_feet", flat="K")


def make_item_ring():
    c = Canvas(24, 24)
    c.ellipse((3, 8, 20, 21), "G")
    c.ellipse((6, 11, 17, 18), "_")
    c.sym(2, [
        "JJ",                 # 2 gem
        "JJJJ",               # 3
        "JJJJ",               # 4
        "JJJ",                # 5
        "gGG",                # 6 setting
        "gGG",                # 7
    ])
    c.px([(10, 3), (11, 3), (10, 4)], "j")
    _item(c, "item_ring")


def make_item_necklace():
    c = Canvas(24, 24)
    # Chain of alternating links, hanging to the pendant
    links = [(4, 2), (4, 4), (5, 6), (6, 8), (7, 10), (9, 12), (10, 13)]
    for i, (x, y) in enumerate(links):
        k = "G" if i % 2 == 0 else "g"
        c.px([(x, y), (x, y + 1), (23 - x, y), (23 - x, y + 1)], k)
    c.sym(13, [
        "GG",                 # 13 bail
        "RRR",                # 14 pendant
        "RRRRR",              # 15
        "RRRRR",              # 16
        "RRRR",               # 17
        "RRR",                # 18
        "RR",                 # 19
        "R",                  # 20
    ])
    c.px([(10, 15), (10, 16)], "j")
    _item(c, "item_necklace", flat="Ggj")


# ── Landmark sprites (32×32) ────────────────────────────────────────

LANDMARK_PALETTE = {
    "S": (150, 150, 162),   # stone
    "s": (110, 110, 124),   # dark stone
    "C": (110, 240, 240),   # crystal
    "W": (90, 170, 255),    # water
    "w": (200, 235, 255),   # water shine
    "L": (140, 90, 50),     # wood
    "G": (236, 190, 70),    # gold
    "K": (30, 24, 36),      # darkness
    "R": (200, 30, 50),     # blood / red eyes
    "Y": (255, 226, 90),    # candle flame
    "P": (230, 226, 206),   # bone
    "O": (255, 140, 40),    # forge fire
    "o": (255, 220, 110),   # fire core
    "I": (86, 90, 108),     # iron
    "V": (96, 50, 130),     # cursed wood
    "v": (190, 110, 255),   # curse glow
}


def _landmark(c: Canvas, name: str, flat: str = "") -> None:
    save(c.render(LANDMARK_PALETTE, flat=flat, shadow=26), f"landmark_{name}")


def make_landmark_shrine():
    c = Canvas()
    c.rect((6, 24, 25, 27), "s")
    c.rect((9, 21, 22, 24), "S")
    c.rect((12, 9, 19, 21), "S")
    c.rect((10, 7, 21, 9), "s")
    c.poly([(15, 0), (19, 4), (16, 8), (15, 8), (12, 4)], "C")
    c.px([(14, 2), (14, 3)], "w")
    c.line([(14, 12), (14, 18)], "s")
    _landmark(c, "shrine", flat="Cw")


def make_landmark_vault():
    c = Canvas()
    c.rrect((4, 9, 27, 16), 3, "L")
    c.rect((4, 15, 27, 27), "L")
    c.rect((4, 15, 27, 16), "G")
    c.rect((4, 25, 27, 26), "G")
    c.rect((9, 9, 10, 27), "G")
    c.rect((21, 9, 22, 27), "G")
    c.rect((13, 14, 18, 20), "G")
    c.rect((15, 16, 16, 18), "K")
    c.px([(6, 5), (25, 3), (27, 7)], "Y")
    _landmark(c, "vault", flat="KY")


def make_landmark_den():
    c = Canvas()
    c.ellipse((2, 8, 29, 29), "s")
    c.ellipse((7, 13, 24, 29), "K")
    c.rect((7, 24, 24, 29), "K")
    c.px([(12, 20), (13, 20), (18, 20), (19, 20)], "R")
    c.ellipse((10, 1, 21, 11), "P")
    c.rect((13, 9, 18, 12), "P")
    c.rect((12, 4, 14, 6), "K")
    c.rect((17, 4, 19, 6), "K")
    c.px([(14, 11), (16, 11)], "K")
    _landmark(c, "den", flat="KR")


def make_landmark_fountain():
    c = Canvas()
    c.ellipse((2, 17, 29, 28), "S")
    c.ellipse((5, 18, 26, 25), "W")
    c.rect((13, 8, 18, 20), "S")
    c.ellipse((9, 5, 22, 11), "S")
    c.ellipse((11, 6, 20, 9), "W")
    c.line([(15, 1), (15, 5)], "w")
    c.line([(12, 3), (9, 12)], "W")
    c.line([(19, 3), (22, 12)], "W")
    c.px([(8, 21), (21, 20), (24, 22)], "w")
    _landmark(c, "fountain", flat="Ww")


def make_landmark_altar():
    c = Canvas()
    c.rect((4, 22, 27, 27), "s")
    c.rect((6, 13, 25, 22), "S")
    c.rect((3, 10, 28, 13), "S")
    c.ellipse((10, 9, 21, 12), "R")
    c.line([(13, 13), (13, 18)], "R")
    for x in (4, 26):
        c.rect((x, 5, x + 1, 9), "P")
        c.px([(x, 3), (x + 1, 4), (x, 4)], "Y")
    _landmark(c, "altar", flat="RY")


def make_landmark_forge():
    c = Canvas()
    c.rrect((3, 3, 28, 20), 3, "s")
    c.ellipse((8, 6, 23, 17), "K")
    c.ellipse((10, 9, 21, 17), "O")
    c.ellipse((13, 12, 18, 17), "o")
    c.rect((6, 19, 25, 21), "I")
    c.poly([(5, 21), (26, 21), (22, 24), (9, 24)], "I")
    c.rect((12, 24, 19, 27), "I")
    c.rect((9, 27, 22, 28), "I")
    _landmark(c, "forge", flat="Oo")


def make_landmark_cursed_chest():
    c = Canvas()
    c.rrect((4, 9, 27, 16), 3, "V")
    c.rect((4, 15, 27, 27), "V")
    c.rect((4, 15, 27, 16), "I")
    c.line([(4, 18), (27, 26)], "I", width=2)
    c.line([(27, 18), (4, 26)], "I", width=2)
    c.ellipse((12, 16, 19, 23), "K")
    c.ellipse((14, 18, 17, 21), "v")
    c.px([(8, 4), (22, 2), (26, 6), (5, 7)], "v")
    _landmark(c, "cursed_chest", flat="Kv")


# ── Ability icons (24×24) ────────────────────────────────────────────

ABILITY_PALETTE = {
    "W": (240, 244, 252),   # white
    "C": (120, 220, 255),   # cyan
    "B": (60, 130, 220),    # blue
    "O": (255, 140, 40),    # orange
    "Y": (255, 226, 90),    # yellow
    "R": (220, 60, 50),     # red
    "r": (150, 30, 30),     # dark red
    "S": (190, 200, 216),   # steel
    "N": (120, 128, 150),   # dark steel
    "G": (236, 190, 70),    # gold
    "L": (140, 90, 50),     # leather / wood
    "E": (150, 110, 70),    # earth
    "K": (36, 30, 44),      # dark
    "P": (230, 226, 206),   # bone
    "V": (110, 110, 130),   # cloud
}


def _ability_icon(c: Canvas, name: str, flat: str = "") -> None:
    save(c.render(ABILITY_PALETTE, flat=flat), f"ability_{name}")


def make_ability_icons():
    # Dash: two chevrons with speed lines
    c = Canvas(24, 24)
    for x0 in (5, 12):
        c.poly([(x0, 4), (x0 + 4, 4), (x0 + 10, 12), (x0 + 4, 20), (x0, 20), (x0 + 6, 12)], "C")
    c.line([(1, 8), (4, 8)], "W")
    c.line([(1, 16), (4, 16)], "W")
    _ability_icon(c, "dash", flat="W")

    # Fireball: flaming ball with a tail
    c = Canvas(24, 24)
    c.poly([(2, 20), (9, 9), (13, 15)], "R")
    c.poly([(4, 13), (10, 8), (11, 13)], "O")
    c.ellipse((8, 3, 21, 16), "O")
    c.ellipse((11, 6, 18, 13), "Y")
    c.px([(13, 8)], "W")
    _ability_icon(c, "fireball", flat="YW")

    # Ground Slam: fist over cracked ground
    c = Canvas(24, 24)
    c.rect((1, 17, 22, 21), "E")
    c.line([(11, 17), (8, 21)], "K")
    c.line([(13, 17), (16, 21)], "K")
    c.rrect((6, 3, 17, 13), 2, "G")
    c.rect((7, 12, 16, 15), "G")
    c.line([(9, 4), (9, 8)], "L")
    c.line([(12, 4), (12, 8)], "L")
    c.line([(15, 4), (15, 8)], "L")
    _ability_icon(c, "ground_slam", flat="KL")

    # Frost Nova: snowflake
    c = Canvas(24, 24)
    for a, b in (((11, 1), (11, 22)), ((2, 6), (20, 17)), ((2, 17), (20, 6))):
        c.line([a, b], "C", width=2)
    c.ellipse((8, 8, 14, 14), "W")
    for x, y in ((11, 4), (11, 19), (5, 8), (17, 8), (5, 15), (17, 15)):
        c.px([(x - 1, y), (x + 1, y)], "C")
    _ability_icon(c, "frost_nova", flat="C")

    # Chain Lightning: zigzag bolt
    c = Canvas(24, 24)
    c.poly([(14, 1), (5, 13), (11, 13), (8, 22), (19, 9), (12, 9), (17, 1)], "Y")
    c.line([(13, 3), (9, 10)], "W")
    _ability_icon(c, "chain_lightning", flat="W")

    # Bone Army: skull
    c = Canvas(24, 24)
    c.ellipse((4, 2, 19, 16), "P")
    c.rect((7, 14, 16, 19), "P")
    c.ellipse((6, 7, 10, 11), "K")
    c.ellipse((13, 7, 17, 11), "K")
    c.px([(11, 12), (12, 12), (11, 13)], "K")
    c.px([(9, 17), (11, 17), (13, 17)], "K")
    _ability_icon(c, "bone_army", flat="K")

    # War Cry: war horn with sound waves
    c = Canvas(24, 24)
    c.poly([(2, 15), (12, 9), (15, 5), (16, 16), (12, 14), (2, 18)], "L")
    c.rect((14, 4, 16, 17), "G")
    c.arc((15, 4, 23, 17), -60, 60, "R", width=2)
    _ability_icon(c, "war_cry", flat="R")

    # Orbiting Blades: three blades around a ring
    c = Canvas(24, 24)
    c.arc((3, 3, 20, 20), 0, 360, "N")
    for pts in (
        [(11, 0), (14, 4), (11, 8), (8, 4)],
        [(1, 15), (6, 13), (7, 18), (2, 20)],
        [(21, 15), (16, 13), (15, 18), (20, 20)],
    ):
        c.poly(pts, "S")
    _ability_icon(c, "orbiting_blades", flat="N")

    # Immolation: flame
    c = Canvas(24, 24)
    c.poly([(11, 1), (18, 10), (19, 16), (15, 22), (7, 22), (3, 16), (5, 9), (8, 12)], "R")
    c.poly([(12, 7), (16, 14), (14, 21), (8, 21), (7, 15), (10, 13)], "O")
    c.poly([(11, 13), (13, 17), (12, 21), (9, 21), (9, 17)], "Y")
    _ability_icon(c, "immolation", flat="Y")

    # Thunderstrike: storm cloud with a bolt
    c = Canvas(24, 24)
    c.poly([(12, 9), (7, 17), (11, 17), (9, 23), (16, 13), (12, 13), (15, 9)], "Y")
    c.ellipse((2, 4, 12, 12), "V")
    c.ellipse((8, 1, 19, 11), "V")
    c.rect((4, 7, 20, 11), "V")
    _ability_icon(c, "thunderstrike")


# ── Consumable sprites (24×24) ───────────────────────────────────────

def _make_potion(name, liquid, glow):
    pal = {
        "W": (206, 226, 240, 200),   # glass
        "K": (156, 104, 60),         # cork
        "L": liquid,
        "l": glow,                   # liquid surface
        "H": (255, 255, 255),        # glint
    }
    c = Canvas(24, 24)
    c.rect((10, 1, 13, 3), "K")
    c.rect((9, 4, 14, 8), "W")
    c.ellipse((3, 7, 20, 22), "W")
    c.ellipse((5, 10, 18, 21), "L")
    c.rect((6, 11, 17, 11), "l")
    c.px([(6, 9), (5, 10), (10, 5)], "H")
    save(c.render(pal, flat="lH"), name)


def make_potion_health():
    _make_potion("potion_health", (214, 40, 58), (255, 128, 136))


def make_potion_haste():
    _make_potion("potion_haste", (50, 170, 250), (170, 226, 255))


def make_potion_aegis():
    _make_potion("potion_aegis", (240, 192, 50), (255, 240, 160))


def make_bomb():
    pal = {
        "B": (64, 64, 80),      # iron
        "C": (120, 120, 136),   # cap
        "F": (170, 130, 80),    # fuse
        "H": (170, 176, 196),   # shine
        "Y": (255, 244, 140),   # spark
        "O": (255, 160, 50),    # spark glow
    }
    c = Canvas(24, 24)
    c.ellipse((2, 6, 19, 22), "B")
    c.rect((12, 4, 16, 7), "C")
    c.line([(15, 3), (17, 1)], "F")
    c.px([(6, 9), (7, 9), (5, 10), (5, 11)], "H")
    c.px([(19, 1)], "Y")
    c.px([(18, 0), (20, 1), (19, 2)], "O")
    save(c.render(pal, flat="HYOF"), "bomb")


if __name__ == "__main__":
    print("Generating sprites...")
    make_player()
    make_equip_overlays()
    make_slime()
    make_skeleton()
    make_bat()
    make_archer()
    make_big_slime()
    make_boar()
    make_bomb_beetle()
    make_skeleton_guard()
    make_wraith()
    make_magma_elemental()
    make_treasure_goblin()
    make_slime_king()
    make_alpha_boar()
    make_brood_mother()
    make_bone_lord()
    make_magma_titan()
    make_frost_wolf()
    make_ice_golem()
    make_shade()
    make_void_caster()
    make_abyssal_horror()
    make_soul_reaper()
    make_frost_wyrm()
    make_umbral_king()
    make_the_devourer()
    make_sword_blade()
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
    make_landmark_fountain()
    make_landmark_altar()
    make_landmark_forge()
    make_landmark_cursed_chest()
    make_potion_health()
    make_potion_haste()
    make_potion_aegis()
    make_bomb()
    make_ability_icons()
    print("Done!")
