"""Darkness: only a circle of light around the player stays visible.

``draw_darkness`` covers the view in near-black except for a soft-edged
circle of ``radius`` around the player.  The circle is one radial-alpha
texture (built once) scaled to the radius, plus four rectangles for the rest
of the view.
"""

from __future__ import annotations

import math
from typing import Optional

import arcade
from PIL import Image

DARKNESS_ALPHA = 245  # how dark the unlit area is (255 = black)
_SIZE = 256
_texture: Optional[arcade.Texture] = None


def _light_texture() -> arcade.Texture:
    """Transparent in the middle, fading to dark toward the edge of the square."""
    global _texture
    if _texture is None:
        img = Image.new("RGBA", (_SIZE, _SIZE))
        half = _SIZE / 2
        pixels = img.load()
        for y in range(_SIZE):
            for x in range(_SIZE):
                r = math.hypot(x + 0.5 - half, y + 0.5 - half) / half  # 0 center, 1 edge
                t = min(1.0, max(0.0, (r - 0.55) / 0.45))  # soft edge over the outer 45%
                pixels[x, y] = (0, 0, 0, int(DARKNESS_ALPHA * t * t * (3 - 2 * t)))
        _texture = arcade.Texture(img)
    return _texture


def draw_darkness(x: float, y: float, radius: float, view: tuple) -> None:
    """Darken the view (left, right, bottom, top) outside *radius* around (x, y)."""
    left, right, bottom, top = view
    color = (0, 0, 0, DARKNESS_ALPHA)
    lx, rx, by, ty = x - radius, x + radius, y - radius, y + radius
    arcade.draw_texture_rect(_light_texture(), arcade.XYWH(x, y, radius * 2, radius * 2))
    # Everything outside the light square
    if ty < top:
        arcade.draw_lrbt_rectangle_filled(left, right, ty, top, color)
    if by > bottom:
        arcade.draw_lrbt_rectangle_filled(left, right, bottom, by, color)
    if lx > left:
        arcade.draw_lrbt_rectangle_filled(left, lx, max(by, bottom), min(ty, top), color)
    if rx < right:
        arcade.draw_lrbt_rectangle_filled(rx, right, max(by, bottom), min(ty, top), color)
