"""The coin economy and item shop.

``economy`` imports only :mod:`content` (and uses the pet by duck typing), so it
can safely be used by :mod:`actions`, :mod:`minigame`, :mod:`story`, and the CLI
without creating an import cycle.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import content


@dataclass(frozen=True)
class EconomyResult:
    """Outcome of an economy operation, for presentation and testing."""

    success: bool
    message: str


def award_coins(pet, amount: int) -> int:
    """Add ``amount`` coins to the pet and return the new total."""
    amount = max(0, int(amount))
    pet.coins = max(0, int(getattr(pet, "coins", 0))) + amount
    return pet.coins


def can_afford(pet, item_id: str) -> bool:
    """Return whether the pet can afford ``item_id``."""
    if item_id not in content.ITEMS:
        return False
    return int(getattr(pet, "coins", 0)) >= content.item_price(item_id)


def owns(pet, item_id: str) -> bool:
    """Return whether the pet already owns ``item_id``."""
    return int(getattr(pet, "inventory", {}).get(item_id, 0)) > 0


def buy(pet, item_id: str) -> EconomyResult:
    """Buy ``item_id``: deduct coins and add it to the inventory."""
    if item_id not in content.ITEMS:
        return EconomyResult(False, "That item doesn't exist.")
    price = content.item_price(item_id)
    if not can_afford(pet, item_id):
        return EconomyResult(False, f"Not enough coins for {item_id} (need {price}).")
    pet.coins = int(getattr(pet, "coins", 0)) - price
    inventory = getattr(pet, "inventory", {})
    if not isinstance(inventory, dict):
        inventory = {}
    inventory[item_id] = int(inventory.get(item_id, 0)) + 1
    pet.inventory = inventory
    label = content.ITEMS[item_id].get("label", item_id)
    return EconomyResult(True, f"Bought {label} for {price} coins.")


def use_item(pet, item_id: str) -> EconomyResult:
    """Use a consumable item; permanent and cosmetic items are passive."""
    if item_id not in content.ITEMS:
        return EconomyResult(False, "That item doesn't exist.")
    inventory = getattr(pet, "inventory", {})
    if not isinstance(inventory, dict) or int(inventory.get(item_id, 0)) <= 0:
        return EconomyResult(False, f"You don't have any {item_id}.")
    item = content.ITEMS[item_id]
    kind = item.get("kind")
    if kind != "consumable":
        label = item.get("label", item_id)
        return EconomyResult(False, f"{label} is already yours and needs no using.")

    inventory[item_id] = int(inventory[item_id]) - 1
    if inventory[item_id] <= 0:
        del inventory[item_id]
    pet.inventory = inventory

    label = item.get("label", item_id)
    if item_id == "treat":
        return _use_treat(pet, label)
    if item_id == "tonic":
        return _use_tonic(pet, label)
    return EconomyResult(True, f"Used {label}.")


def _use_treat(pet, label: str) -> EconomyResult:
    pet.hunger = max(0, int(getattr(pet, "hunger", 0)) - 15)
    pet.happiness = min(content.MAX_STAT, int(getattr(pet, "happiness", 0)) + 5)
    bonus = 3 if _snack_is_liked(pet) else 1
    pet.bond = min(content.MAX_STAT, int(getattr(pet, "bond", 0)) + bonus)
    pet.clamp()
    return EconomyResult(
        True,
        f"{pet.name} enjoyed the {label}. "
        f"Bond {'skyrocketed' if bonus == 3 else 'grew'} (+{bonus}).",
    )


def _use_tonic(pet, label: str) -> EconomyResult:
    pet.health = min(content.MAX_STAT, int(getattr(pet, "health", 0)) + 20)
    pet.clamp()
    return EconomyResult(True, f"{pet.name} drank the {label} and feels steadier.")


def _snack_is_liked(pet) -> bool:
    """A treat matches a confirmed like when ``snack`` is confirmed loved/liked."""
    notebook = getattr(pet, "notebook", {}) or {}
    counts = notebook.get("counts", {}) if isinstance(notebook, dict) else {}
    entry = counts.get("snack", {}) if isinstance(counts, dict) else {}
    if not isinstance(entry, dict):
        return False
    return int(entry.get("positive", 0)) >= 2
