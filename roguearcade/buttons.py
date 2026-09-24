"""Clickable UI buttons (immediate mode).

Drawing code registers every clickable rectangle together with an *action*
(a tuple such as ``("swap", "equip")``) while it draws the frame.  A mouse
click is matched against the regions of the last drawn frame, so what you see
is exactly what you can click.  The view that owns the :class:`ClickMap`
decides what each action does.

Overlays call :meth:`ClickMap.add_modal` before their own buttons so clicks
outside those buttons don't reach the HUD underneath.
"""

from __future__ import annotations

from typing import Any, List, Optional, Tuple

import arcade

from roguearcade.constants import SCREEN_HEIGHT, SCREEN_WIDTH
from roguearcade.ui_text import draw_text

Action = Tuple[Any, ...]
NOOP: Action = ("noop",)

# Button palette
_FILL = (38, 38, 60, 235)
_FILL_HOVER = (62, 62, 100, 245)
_FILL_DISABLED = (28, 28, 38, 220)
_EDGE = (95, 95, 135)
_EDGE_HOVER = (255, 215, 90)
_TEXT = (230, 230, 240)
_TEXT_DISABLED = (100, 100, 115)


class ClickMap:
    """Clickable screen regions registered while drawing the current frame."""

    def __init__(self) -> None:
        self._regions: List[Tuple[float, float, float, float, Action]] = []
        self.mouse_x: float = -1.0
        self.mouse_y: float = -1.0

    def clear(self) -> None:
        """Call at the start of each draw."""
        self._regions = []

    def add(self, left: float, right: float, bottom: float, top: float,
            action: Action) -> None:
        self._regions.append((left, right, bottom, top, action))

    def add_modal(self) -> None:
        """Swallow clicks on everything registered so far (e.g. the HUD)."""
        self.add(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, NOOP)

    def hovered(self, left: float, right: float, bottom: float, top: float) -> bool:
        return left <= self.mouse_x <= right and bottom <= self.mouse_y <= top

    def hit(self, x: float, y: float) -> Optional[Action]:
        """Action under (x, y); the most recently drawn region wins."""
        for left, right, bottom, top, action in reversed(self._regions):
            if left <= x <= right and bottom <= y <= top:
                return action
        return None


def draw_button(
    clicks: ClickMap, left: float, right: float, bottom: float, top: float,
    label: str, action: Action, *, enabled: bool = True, size: float = 14,
    accent: Optional[Tuple[int, int, int]] = None,
) -> None:
    """Draw a button with hover highlight and register it (if enabled).

    *accent* colors the border and text, e.g. green for a confirm button.
    """
    hover = enabled and clicks.hovered(left, right, bottom, top)
    if not enabled:
        fill, edge, text = _FILL_DISABLED, _FILL_DISABLED[:3], _TEXT_DISABLED
    else:
        fill = _FILL_HOVER if hover else _FILL
        edge = _EDGE_HOVER if hover else (accent or _EDGE)
        text = accent or _TEXT
    arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, fill)
    arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, edge, 2)
    draw_text(label, (left + right) / 2, (bottom + top) / 2, text, size,
                     anchor_x="center", anchor_y="center")
    if enabled:
        clicks.add(left, right, bottom, top, action)


def draw_hover_frame(clicks: ClickMap, left: float, right: float, bottom: float,
                     top: float, action: Action, border: float = 1) -> bool:
    """Register a clickable area drawn by the caller (a list row, a card).

    Draws a highlight outline while hovered and returns whether it is hovered.
    """
    hover = clicks.hovered(left, right, bottom, top)
    if hover:
        arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, _EDGE_HOVER, border)
    clicks.add(left, right, bottom, top, action)
    return hover
