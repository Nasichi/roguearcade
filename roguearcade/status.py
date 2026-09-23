"""Status effects on enemies (burn, slow, freeze …).

A status has a remaining duration and a *potency* whose meaning depends on the
flags of its :class:`StatusDef` (damage per second, fraction of speed removed,
extra damage taken).  A status can combine several flags.

Add new statuses by adding entries to ``STATUS_DEFS``; apply them with
``Enemy.apply_status`` (usually through the ``apply_status`` effect).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass
class StatusDef:
    """Definition for an enemy status effect."""
    name: str
    color: Tuple[int, int, int]
    deals_damage: bool = False   # potency = damage per second
    slow: bool = False           # potency = fraction of speed removed (0-1)
    vulnerability: bool = False  # potency = extra fraction of damage taken
    immobilize: bool = False     # cannot move
    disarm: bool = False         # cannot attack
    stacks: bool = False         # re-applying adds potency instead of keeping the max


# Add new statuses here to extend the system
STATUS_DEFS: Dict[str, StatusDef] = {
    "burn": StatusDef("Burn", (255, 110, 30), deals_damage=True),
    "poison": StatusDef("Poison", (110, 210, 60), deals_damage=True, stacks=True),
    "slow": StatusDef("Slow", (120, 190, 255), slow=True),
    "freeze": StatusDef("Freeze", (170, 230, 255), immobilize=True, disarm=True),
    "stun": StatusDef("Stun", (255, 230, 90), immobilize=True, disarm=True),
    "vulnerable": StatusDef("Vulnerable", (200, 90, 220), vulnerability=True),
}


@dataclass
class ActiveStatus:
    """A status currently affecting an enemy."""
    status_id: str
    remaining: float
    potency: float

    @property
    def defn(self) -> StatusDef:
        return STATUS_DEFS[self.status_id]

    def reapply(self, duration: float, potency: float) -> None:
        self.remaining = max(self.remaining, duration)
        if self.defn.stacks:
            self.potency += potency
        else:
            self.potency = max(self.potency, potency)
