#!/usr/bin/env python3
"""Roguearcade – entry point."""

import arcade

from roguearcade.constants import SCREEN_HEIGHT, SCREEN_TITLE, SCREEN_WIDTH
from roguearcade.views import MenuView


def main() -> None:
    window = arcade.Window(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, resizable=False)
    window.center_window()
    menu = MenuView()
    window.show_view(menu)
    arcade.run()


if __name__ == "__main__":
    main()
