"""Time-based changes that happen while the app is closed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from . import content
from .pet import Pet, utcnow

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


def _parse_iso(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _sleep_window(pet: Pet):
    started = _parse_iso((pet.sleep or {}).get("started"))
    until = _parse_iso((pet.sleep or {}).get("until"))
    return started, until


def _apply_awake(pet: Pet, hours: float, effect) -> None:
    """Apply normal awake decay for ``hours`` (extracted from simulate)."""
    pet.hunger += content.HUNGER_PER_HOUR * effect.decay_mults.get("hunger", 1.0) * hours
    pet.happiness += (
        HAPPINESS_PER_HOUR * effect.decay_mults.get("happiness", 1.0) * hours
    )
    pet.energy += ENERGY_PER_HOUR * effect.decay_mults.get("energy", 1.0) * hours

    if pet.hunger >= HEALTH_NEGLECT_HUNGER or pet.happiness <= HEALTH_NEGLECT_HAPPINESS:
        pet.health -= HEALTH_DECAY_PER_HOUR * hours
    elif pet.hunger < HEALTH_REGEN_HUNGER and pet.happiness > HEALTH_REGEN_HAPPINESS:
        pet.health += HEALTH_REGEN_PER_HOUR * hours


def simulate(pet: Pet, now: datetime | None = None) -> SimulationResult:
    """Advance the pet by the time elapsed since ``last_updated``.

    Elapsed time is split into awake segments (normal decay) and an asleep
    segment (half hunger, linear energy recovery toward full). The one-week
    offline cap applies to total elapsed time. A sleep that finished while the
    player was away completes fully and writes a recap.
    """
    now = _as_utc(now) if now is not None else utcnow()
    was_sick = pet.sick

    elapsed_hours = (now - pet.last_updated).total_seconds() / 3600.0
    clock_moved_back = elapsed_hours < 0
    if clock_moved_back:
        elapsed_hours = 0.0
    elapsed_hours = min(elapsed_hours, MAX_OFFLINE_HOURS)

    effect = pet.effect()

    # Partition [last_updated, now] around the sleep window [started, until].
    last = pet.last_updated
    started, until = _sleep_window(pet)
    segments: list[tuple[str, datetime, datetime]] = []
    if started is not None and until is not None and until > started and now > last:
        s_clip = max(started, last)
        u_clip = min(until, now)
        if s_clip < u_clip:
            if last < s_clip:
                segments.append(("awake", last, s_clip))
            segments.append(("asleep", s_clip, u_clip))
            if u_clip < now:
                segments.append(("awake", u_clip, now))
        else:
            segments.append(("awake", last, now))
    else:
        segments.append(("awake", last, now))

    for kind, a, b in segments:
        hours = (b - a).total_seconds() / 3600.0
        if hours <= 0:
            continue
        if kind == "awake":
            _apply_awake(pet, hours, effect)
        else:
            # Asleep: absolute recompute from sleep-start values (no double count).
            total_hours = (until - started).total_seconds() / 3600.0
            elapsed = (b - started).total_seconds() / 3600.0
            fraction = min(1.0, elapsed / total_hours) if total_hours else 1.0
            start_energy = int(pet.sleep["start_energy"])
            start_hunger = int(pet.sleep["start_hunger"])
            pet.energy = round(start_energy + (100 - start_energy) * fraction)
            pet.hunger = start_hunger + int(
                content.SLEEP_HUNGER_RATE * content.HUNGER_PER_HOUR * elapsed
            )
            # Happiness and health are unchanged while asleep.

    # Sleep completed while away -> full energy, cleared, recap.
    sleep_completed = started is not None and until is not None and now >= until
    if sleep_completed:
        pet.energy = 100
        pet.sleep = {
            "until": None, "started": None, "start_energy": None, "start_hunger": None
        }

    pet.clamp()
    pet.last_updated = now

    messages: list[str] = []
    if elapsed_hours > 0:
        pet.add_journal("away", f"Away for {elapsed_hours:.1f} hours.", now)
        messages.append(f"You were away for {elapsed_hours:.1f} hours.")
        if sleep_completed:
            messages.append(f"{pet.name} slept through and is fully rested.")
            pet.add_journal(
                "sleep",
                f"{pet.name} slept through and woke up rested.",
                now,
            )
        if pet.health < 30:
            messages.append(f"{pet.name} looks unwell. Please care for them.")
    if not was_sick and pet.sick:
        pet.add_journal("sick", f"{pet.name} fell ill while you were away.", now)
        messages.append(f"{pet.name} fell ill while you were away.")
    elif was_sick and not pet.sick:
        pet.add_journal("recovered", f"{pet.name} is feeling better.", now)
        messages.append(f"{pet.name} is feeling better.")

    if clock_moved_back:
        messages.append("The clock moved backwards; no time passed.")

    return SimulationResult(
        elapsed_hours=elapsed_hours,
        clock_moved_back=clock_moved_back,
        messages=tuple(messages),
    )
