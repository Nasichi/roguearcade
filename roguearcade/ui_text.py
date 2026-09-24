"""Cached text drawing: a drop-in replacement for ``arcade.draw_text``.

``arcade.draw_text`` lays the string out again on every call, which is the
single most expensive thing the HUD does each frame.  ``draw_text`` here keeps
one ``arcade.Text`` per distinct string and style and only moves it, so a label
is laid out again only when its text (or style) changes.
"""

from __future__ import annotations

from collections import OrderedDict
from typing import Any, Tuple

import arcade

_MAX_CACHED = 512  # least recently drawn labels are dropped past this
_cache: "OrderedDict[Tuple[Any, ...], arcade.Text]" = OrderedDict()


def draw_text(text: Any, x: float, y: float, color=arcade.color.WHITE,
              font_size: float = 12, **style: Any) -> None:
    """Draw *text* at (x, y); takes the same arguments as ``arcade.draw_text``."""
    key = (str(text), tuple(color), font_size, tuple(sorted(style.items())))
    label = _cache.get(key)
    if label is None:
        label = arcade.Text(str(text), x, y, color, font_size, **style)
        _cache[key] = label
        if len(_cache) > _MAX_CACHED:
            _cache.popitem(last=False)
    else:
        _cache.move_to_end(key)
        if label.x != x or label.y != y:
            label.position = (x, y)
    label.draw()
