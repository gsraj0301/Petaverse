"""The player actions and their balancing rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from . import content, economy, progression
from .minigame import _reset_daily
from .pet import Pet, utcnow

FEED_HUNGER = -25
FEED_HAPPINESS = 5
FEED_XP = 20

PLAY_HUNGER = 10
PLAY_HAPPINESS = 20
PLAY_ENERGY = -15
MIN_PLAY_ENERGY = 30
PLAY_XP = 10

SLEEP_ENERGY = 40
SLEEP_XP = 20

REST_HEALTH = 10
REST_ENERGY = 5
REST_HUNGER = 2
REST_MAX_HUNGER = 90
REST_XP = 20

SICK_HAPPINESS_FACTOR = 0.5
SICK_PLAY_EXTRA_COST = 5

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
    refused = _refuse_if_asleep(pet, now)
    if refused:
        return refused
    hungry_enough = pet.hunger >= 40

    effect = pet.effect()
    pet.hunger += FEED_HUNGER + effect.action_mods.get("feed.hunger", 0)
    happiness = FEED_HAPPINESS + effect.action_mods.get("feed.happiness", 0)
    happiness = _apply_shy(pet, effect.flags, happiness)
    if pet.sick:
        happiness = int(happiness * SICK_HAPPINESS_FACTOR)
    pet.happiness += happiness

    pet.clamp()
    pet.touch(now)
    _award_care_xp(pet, FEED_XP, now)
    if hungry_enough:
        economy.award_coins(pet, content.CARE_COIN)
    _award_care_bond(pet, now)
    return ActionResult(True, f"You feed {pet.name}. They look content.")


def play(pet: Pet, now: datetime | None = None) -> ActionResult:
    """Play with the pet: raises happiness, costs energy, raises hunger."""
    if pet.sick:
        return ActionResult(False, f"{pet.name} is too sick to play.")
    if pet.energy < MIN_PLAY_ENERGY:
        return ActionResult(False, f"{pet.name} is too tired to play.")
    refused = _refuse_if_asleep(pet, now)
    if refused:
        return refused

    effect = pet.effect()
    pet.hunger += PLAY_HUNGER + effect.action_mods.get("play.hunger", 0)
    happiness = PLAY_HAPPINESS + effect.action_mods.get("play.happiness", 0)
    happiness = _apply_shy(pet, effect.flags, happiness)
    if pet.sick:
        happiness = int(happiness * SICK_HAPPINESS_FACTOR)
    pet.happiness += happiness
    energy_delta = PLAY_ENERGY + effect.action_mods.get("play.energy", 0)
    if pet.sick:
        energy_delta -= SICK_PLAY_EXTRA_COST
    pet.energy += energy_delta

    pet.clamp()
    pet.touch(now)
    _award_care_xp(pet, PLAY_XP, now)
    return ActionResult(True, f"You play with {pet.name}. Whee!")


def _sleep_is_active(pet, now=None) -> bool:
    """Return whether the pet is currently asleep at ``now``."""
    now = _as_utc(now) if now is not None else utcnow()
    until = _parse_iso((pet.sleep or {}).get("until"))
    return until is not None and now < until


def is_asleep(pet: Pet, now: datetime | None = None) -> bool:
    """Return whether the pet is currently inside a timed sleep."""
    return _sleep_is_active(pet, now)


def sleep_remaining_minutes(pet: Pet, now: datetime | None = None) -> int:
    """Return whole minutes left in the current sleep, or ``0`` if awake."""
    now = _as_utc(now) if now is not None else utcnow()
    until = _parse_iso((pet.sleep or {}).get("until"))
    if until is None or now >= until:
        return 0
    return max(0, int((until - now).total_seconds() // 60))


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


def _refuse_if_asleep(pet: Pet, now: datetime | None = None):
    """Return a refusal result if the pet is asleep, else ``None``."""
    if _sleep_is_active(pet, now):
        return ActionResult(False, f"{pet.name} is asleep and cannot do that right now.")
    return None


def _award_care_xp(pet: Pet, amount: int, now: datetime | None = None) -> int:
    """Award care XP, capped per UTC day so care actions cannot be farmed."""
    now = _as_utc(now) if now is not None else utcnow()
    daily = _reset_daily(pet, now)
    earned = int(daily.get("care_xp", 0))
    remaining = max(0, content.CARE_XP_DAILY_CAP - earned)
    award = min(max(0, int(amount)), remaining)
    if award:
        progression.award_xp(pet, award)
        daily["care_xp"] = earned + award
        pet.daily = daily
    return award


def _award_care_bond(pet: Pet, now: datetime | None = None) -> int:
    """Award +2 bond for a successful care action, capped at +6 per UTC day."""
    now = _as_utc(now) if now is not None else utcnow()
    _reset_daily(pet, now)
    daily = pet.daily or {}
    care_bond = int(daily.get("care_bond", 0))
    cap = content.CARE_BOND_DAILY_CAP
    if care_bond >= cap:
        return 0
    award = min(2, cap - care_bond)
    pet.bond = min(content.MAX_STAT, int(pet.bond) + award)
    daily["care_bond"] = care_bond + award
    pet.daily = daily
    return award


def _as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _sleep_window(pet):
    started = _parse_iso((pet.sleep or {}).get("started"))
    until = _parse_iso((pet.sleep or {}).get("until"))
    return started, until


def sleep(pet: Pet, now: datetime | None = None) -> ActionResult:
    """Start a timed sleep: energy recovers linearly toward full by ``sleeping_until``."""
    now = _as_utc(now) if now is not None else utcnow()
    if _sleep_is_active(pet, now):
        return ActionResult(False, f"{pet.name} is already asleep.")
    if pet.energy >= 100:
        return ActionResult(False, f"{pet.name} is wide awake already.")

    duration_min = min(
        content.SLEEP_MAX_MINUTES,
        content.SLEEP_CURVE_K * (100 - int(pet.energy)) ** 2,
    )
    if economy.owns(pet, "cosy_bed"):
        duration_min *= 0.8
    duration_min = max(1, round(duration_min))
    until = now + timedelta(minutes=duration_min)

    pet.sleep = {
        "until": until.isoformat(),
        "started": now.isoformat(),
        "start_energy": int(pet.energy),
        "start_hunger": int(pet.hunger),
    }
    pet.clamp()
    pet.touch(now)
    _award_care_xp(pet, SLEEP_XP, now)
    low_energy = int(pet.energy) < 60
    if low_energy:
        economy.award_coins(pet, content.CARE_COIN)
    _award_care_bond(pet, now)
    until_str = until.strftime("%H:%M")
    return ActionResult(
        True,
        f"{pet.name} falls asleep and will wake around {until_str} "
        f"({duration_min} minutes).",
    )


def wake(pet: Pet, now: datetime | None = None) -> ActionResult:
    """Wake the pet early (or complete a finished sleep)."""
    now = _as_utc(now) if now is not None else utcnow()
    started, until = _sleep_window(pet)
    if until is None or started is None:
        return ActionResult(False, f"{pet.name} is not asleep.")

    if now >= until:
        # Sleep finished on its own: full recovery.
        pet.energy = 100
        hours = (until - started).total_seconds() / 3600.0
        pet.hunger = int(pet.sleep["start_hunger"]) + int(
            content.SLEEP_HUNGER_RATE * content.HUNGER_PER_HOUR * hours
        )
        pet.sleep = {
            "until": None, "started": None, "start_energy": None, "start_hunger": None
        }
        pet.clamp()
        pet.touch(now)
        pet.add_journal(
            "sleep", f"{pet.name} slept through and woke up rested.", now
        )
        return ActionResult(True, f"{pet.name} slept through and is fully rested.")

    # Early wake: 60% of the full gain for the elapsed fraction.
    full_gain = 100 - int(pet.sleep["start_energy"])
    elapsed_hours = (now - started).total_seconds() / 3600.0
    total_hours = (until - started).total_seconds() / 3600.0
    fraction = elapsed_hours / total_hours if total_hours else 0.0
    gained = round(full_gain * fraction * content.SLEEP_EARLY_WAKE_FACTOR)
    pet.energy = min(100, int(pet.sleep["start_energy"]) + gained)
    pet.hunger = int(pet.sleep["start_hunger"]) + int(
        content.SLEEP_HUNGER_RATE * content.HUNGER_PER_HOUR * elapsed_hours
    )
    pet.happiness += content.SLEEP_EARLY_WAKE_HAPPINESS
    pet.sleep = {
        "until": None, "started": None, "start_energy": None, "start_hunger": None
    }
    pet.clamp()
    pet.touch(now)
    pet.add_journal("wake", f"{pet.name} woke up grumpy.", now)
    return ActionResult(
        True,
        f"{pet.name} woke up early and is grumpy (happiness "
        f"{content.SLEEP_EARLY_WAKE_HAPPINESS:+d}).",
    )


def refresh_sleep(pet: Pet, now: datetime | None = None) -> ActionResult | None:
    """Advance any in-progress sleep to ``now`` (absolute recompute, idempotent).

    Returns a result message when sleep completes, otherwise ``None``. Called
    each CLI loop iteration so wall-clock sleep progresses in session.
    """
    now = _as_utc(now) if now is not None else utcnow()
    started, until = _sleep_window(pet)
    if until is None or started is None:
        return None
    if now <= started:
        return None

    total_hours = (until - started).total_seconds() / 3600.0
    elapsed_hours = (now - started).total_seconds() / 3600.0
    fraction = min(1.0, elapsed_hours / total_hours) if total_hours else 1.0

    start_energy = int(pet.sleep["start_energy"])
    start_hunger = int(pet.sleep["start_hunger"])
    pet.energy = round(start_energy + (100 - start_energy) * fraction)
    pet.hunger = start_hunger + int(
        content.SLEEP_HUNGER_RATE * content.HUNGER_PER_HOUR * elapsed_hours
    )

    if now >= until:
        pet.energy = 100
        pet.sleep = {
            "until": None, "started": None, "start_energy": None, "start_hunger": None
        }
        pet.clamp()
        pet.touch(now)
        pet.add_journal(
            "sleep", f"{pet.name} slept through and woke up rested.", now
        )
        return ActionResult(True, f"{pet.name} slept through and is fully rested.")

    pet.clamp()
    return None


def rest(pet: Pet, now: datetime | None = None) -> ActionResult:
    """Let the pet rest: restores health and energy at a small hunger cost."""
    if pet.hunger > REST_MAX_HUNGER:
        return ActionResult(False, f"{pet.name} is too hungry to rest.")
    refused = _refuse_if_asleep(pet, now)
    if refused:
        return refused
    needs_care = pet.health < 100 or pet.sick

    effect = pet.effect()
    pet.health += REST_HEALTH + effect.action_mods.get("rest.health", 0)
    pet.energy += REST_ENERGY + effect.action_mods.get("rest.energy", 0)
    pet.hunger += REST_HUNGER

    pet.clamp()
    pet.touch(now)
    _award_care_xp(pet, REST_XP, now)
    if needs_care:
        economy.award_coins(pet, content.CARE_COIN)
    _award_care_bond(pet, now)
    return ActionResult(True, f"{pet.name} rests and feels better.")
