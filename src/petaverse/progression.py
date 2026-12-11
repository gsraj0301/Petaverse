"""Experience, level, and stage progression helpers."""

from __future__ import annotations

from . import content
from .content import level_for_xp, stage_for


def award_xp(pet, amount: int) -> int:
    amount = max(0, int(amount))
    if amount:
        old_level = pet.level
        pet.xp = max(0, pet.xp + amount)
        pet.clamp()
        new_level = pet.level
        if new_level > old_level:
            pet.coins = int(getattr(pet, "coins", 0)) + content.level_up_coins(
                old_level, new_level
            )
    return content.level_for_xp(pet.xp)
