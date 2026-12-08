"""Time-based changes that happen while the app is closed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .pet import Pet, utcnow

HUNGER_PER_HOUR = 4.0
HAPPINESS_PER_HOUR = -3.0
ENERGY_PER_HOUR = -2.0

HEALTH_NEGLECT_HUNGER = 90
HEALTH_NEGLECT_HAPPINESS = 10
HEALTH_DECAY_PER_HOUR = 1.0

HEALTH_REGEN_HUNGER = 60
HEALTH_REGEN_HAPPINESS = 40
HEALTH_REGEN_PER_HOUR = 0.5

MAX_OFFLINE_HOURS = 24 * 7


@dataclass(frozen=True)
class SimulationResult:
    """A summary of what happened while the app was closed."""

    elapsed_hours: float
    clock_moved_back: bool
    messages: tuple[str, ...]


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def simulate(pet: Pet, now: datetime | None = None) -> SimulationResult:
    """Advance the pet by the time elapsed since ``last_updated``.

    The pet is mutated in place, ``last_updated`` is moved to ``now``, and a
    summary is returned. Passing ``now`` keeps the function deterministic.
    """
    now = _as_utc(now) if now is not None else utcnow()

    elapsed_hours = (now - pet.last_updated).total_seconds() / 3600.0
    clock_moved_back = elapsed_hours < 0
    if clock_moved_back:
        elapsed_hours = 0.0
    elapsed_hours = min(elapsed_hours, MAX_OFFLINE_HOURS)

    effect = pet.effect()
    pet.hunger += (
        HUNGER_PER_HOUR * effect.decay_mults.get("hunger", 1.0) * elapsed_hours
    )
    pet.happiness += (
        HAPPINESS_PER_HOUR * effect.decay_mults.get("happiness", 1.0) * elapsed_hours
    )
    pet.energy += (
        ENERGY_PER_HOUR * effect.decay_mults.get("energy", 1.0) * elapsed_hours
    )

    if (
        pet.hunger >= HEALTH_NEGLECT_HUNGER
        or pet.happiness <= HEALTH_NEGLECT_HAPPINESS
    ):
        pet.health -= HEALTH_DECAY_PER_HOUR * elapsed_hours
    elif (
        pet.hunger < HEALTH_REGEN_HUNGER
        and pet.happiness > HEALTH_REGEN_HAPPINESS
    ):
        pet.health += HEALTH_REGEN_PER_HOUR * elapsed_hours

    pet.clamp()
    pet.last_updated = now

    messages: list[str] = []
    if clock_moved_back:
        messages.append("The clock moved backwards; no time passed.")
    elif elapsed_hours > 0:
        messages.append(f"You were away for {elapsed_hours:.1f} hours.")
        if pet.health < 30:
            messages.append(f"{pet.name} looks unwell. Please care for them.")

    return SimulationResult(
        elapsed_hours=elapsed_hours,
        clock_moved_back=clock_moved_back,
        messages=tuple(messages),
    )
