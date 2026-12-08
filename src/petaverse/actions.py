"""The player actions and their balancing rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .pet import Pet

FEED_HUNGER = -25
FEED_HAPPINESS = 5

PLAY_HUNGER = 10
PLAY_HAPPINESS = 20
PLAY_ENERGY = -15
MIN_PLAY_ENERGY = 15

SLEEP_ENERGY = 40

SHY_WARMUP = 3
SHY_PENALTY = 5


@dataclass(frozen=True)
class ActionResult:
    """The outcome of an action, for presentation and testing."""

    success: bool
    message: str
    event: str | None = None


def _apply_shy(pet: Pet, flags: frozenset[str], delta: int) -> int:
    """Reduce happiness gains while a shy pet is still warming up."""
    if "slow_warmup" in flags and pet.interactions < SHY_WARMUP:
        return delta - SHY_PENALTY
    return delta


def feed(pet: Pet, now: datetime | None = None) -> ActionResult:
    """Feed the pet: reduces hunger and gives a little happiness."""
    if pet.hunger <= 0:
        return ActionResult(False, f"{pet.name} is already full.")

    effect = pet.effect()
    pet.hunger += FEED_HUNGER + effect.action_mods.get("feed.hunger", 0)
    happiness = FEED_HAPPINESS + effect.action_mods.get("feed.happiness", 0)
    pet.happiness += _apply_shy(pet, effect.flags, happiness)

    pet.clamp()
    pet.touch(now)
    return ActionResult(True, f"You feed {pet.name}. They look content.")


def play(pet: Pet, now: datetime | None = None) -> ActionResult:
    """Play with the pet: raises happiness, costs energy, raises hunger."""
    if pet.energy < MIN_PLAY_ENERGY:
        return ActionResult(False, f"{pet.name} is too tired to play.")

    effect = pet.effect()
    pet.hunger += PLAY_HUNGER + effect.action_mods.get("play.hunger", 0)
    happiness = PLAY_HAPPINESS + effect.action_mods.get("play.happiness", 0)
    pet.happiness += _apply_shy(pet, effect.flags, happiness)
    pet.energy += PLAY_ENERGY + effect.action_mods.get("play.energy", 0)

    pet.clamp()
    pet.touch(now)
    return ActionResult(True, f"You play with {pet.name}. Whee!")


def sleep(pet: Pet, now: datetime | None = None) -> ActionResult:
    """Let the pet sleep: restores energy."""
    if pet.energy >= 100:
        return ActionResult(False, f"{pet.name} is wide awake already.")

    effect = pet.effect()
    pet.energy += SLEEP_ENERGY + effect.action_mods.get("sleep.energy", 0)

    pet.clamp()
    pet.touch(now)
    return ActionResult(True, f"{pet.name} curls up and sleeps.")
