"""Item comparison – what equipping an item would do to the player.

Compares the player's derived stats (``Player.stat_snapshot``) with the item
equipped vs. without it, so set bonuses, curses, rarity and level are all
accounted for.  Non-numeric effects (enchantments, unique powers, curses) are
listed as gained / lost; curses are tracked separately as drawbacks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    from roguearcade.items import Item
    from roguearcade.player import Player


# Stats shown in comparisons and the character sheet: (key, label); higher is better
DISPLAY_STATS: List[Tuple[str, str]] = [
    ("max_health", "Max HP"),
    ("armor", "Armor"),
    ("speed", "Speed"),
    ("damage", "Damage"),
    ("range", "Range"),
    ("arc", "Arc"),
    ("pickup_radius", "Pickup"),
]

_EPSILON = 0.05  # smaller differences count as no change

UPGRADE = "upgrade"
DOWNGRADE = "downgrade"
MIXED = "mixed"
SAME = "same"

VERDICT_COLORS = {
    UPGRADE: (90, 230, 110),
    DOWNGRADE: (235, 80, 80),
    MIXED: (240, 200, 70),
    SAME: (160, 160, 160),
}

VERDICT_LABELS = {
    UPGRADE: "UPGRADE",
    DOWNGRADE: "DOWNGRADE",
    MIXED: "MIXED",
    SAME: "NO CHANGE",
}


@dataclass
class ItemComparison:
    slot: str
    current: Optional["Item"]
    new: "Item"
    before: Dict[str, float]
    after: Dict[str, float]
    gained: List[str] = field(default_factory=list)  # benefits only the new item has
    lost: List[str] = field(default_factory=list)  # benefits only the current item has
    drawbacks_added: List[str] = field(default_factory=list)  # curses the new item brings
    drawbacks_removed: List[str] = field(default_factory=list)  # curses it would replace

    def delta(self, stat: str) -> float:
        d = self.after[stat] - self.before[stat]
        return 0.0 if abs(d) < _EPSILON else d

    @property
    def changed_stats(self) -> List[Tuple[str, str]]:
        return [(key, label) for key, label in DISPLAY_STATS if self.delta(key) != 0]

    @property
    def verdict(self) -> str:
        better = (any(self.delta(k) > 0 for k, _ in DISPLAY_STATS)
                  or bool(self.gained) or bool(self.drawbacks_removed))
        worse = (any(self.delta(k) < 0 for k, _ in DISPLAY_STATS)
                 or bool(self.lost) or bool(self.drawbacks_added))
        if better and worse:
            return MIXED
        if better:
            return UPGRADE
        if worse:
            return DOWNGRADE
        return SAME

    def summary(self) -> str:
        """Short text like '+10 Max HP, -2 Armor'."""
        parts = [f"{self.delta(k):+.0f} {label}" for k, label in self.changed_stats]
        return ", ".join(parts) if parts else "no stat changes"


def compare_item(player: "Player", item: "Item", slot: str) -> ItemComparison:
    """Compare equipping *item* into *slot* against what is there now."""
    equipment = player.equipment
    current = equipment.slots.get(slot)
    before = player.stat_snapshot()
    equipment.slots[slot] = item
    try:
        after = player.stat_snapshot()
    finally:
        equipment.slots[slot] = current
    new_good, cur_good = item.benefit_lines(), current.benefit_lines() if current else []
    new_bad, cur_bad = item.drawback_lines(), current.drawback_lines() if current else []
    return ItemComparison(
        slot=slot, current=current, new=item, before=before, after=after,
        gained=[line for line in new_good if line not in cur_good],
        lost=[line for line in cur_good if line not in new_good],
        drawbacks_added=[line for line in new_bad if line not in cur_bad],
        drawbacks_removed=[line for line in cur_bad if line not in new_bad],
    )


_VERDICT_RANK = {UPGRADE: 0, MIXED: 1, SAME: 2, DOWNGRADE: 3}


def best_comparison(player: "Player", item: "Item") -> ItemComparison:
    """Comparison against the slot where *item* would do best (free slots first)."""
    free = player.equipment.free_slot_for(item)
    if free is not None:
        return compare_item(player, item, free)
    options = [compare_item(player, item, s) for s in player.equipment.slots_for(item)]
    return min(options, key=lambda c: _VERDICT_RANK[c.verdict])
