# Roguearcade

A 2d top-down view roguelike using python.

Built on this library
https://api.arcade.academy/en/stable/#


# Key ideas

Simple graphics and animations, should be fast and efficient. 

# The player

has health and can equip items. all items are lost upen death EXCEPT the sword. Can move with WASD and hit with the sword using the mousebuttons

# The enemies

Spawn randomly. Have health and stats like attack and armor. Also other enemies can shoot or have different attacks.

# The sword
The sword is the key item of the game, its kept even if the player died. can be improved with level.

# Other items
all other items (helmets, armor, legs etc.) are lost upon death. but can also be imrproved each run by killing enemies.

# Extending the game

This is just a rough first draft, the implementation should be modular and extendible, so different items, attacks and enemies can be added easily later on.


# Next steps v2

- items should not be overwritten when selecting them again
- graphic addons?