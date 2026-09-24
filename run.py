#!/usr/bin/env python3
"""Roguearcade – entry point."""

import pyglet

# pyglet checks for an OpenGL error after every GL call by default, which costs
# a large share of each frame.  Must be set before arcade loads the GL bindings.
pyglet.options.debug_gl = False

import arcade  # noqa: E402

from roguearcade.constants import SCREEN_HEIGHT, SCREEN_TITLE, SCREEN_WIDTH, TARGET_FPS
from roguearcade.views import MenuView


def main() -> None:
    window = arcade.Window(
        SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, resizable=False,
        update_rate=1 / TARGET_FPS, draw_rate=1 / TARGET_FPS,
    )
    window.center_window()
    menu = MenuView()
    window.show_view(menu)
    arcade.run()


if __name__ == "__main__":
    main()
