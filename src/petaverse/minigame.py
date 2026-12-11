"""The "pick the activity" mini-game: pure logic, no CLI.

All randomness comes from an injected ``random.Random`` and all time from an
injected ``now``. The pet is mutated in place and a :class:`RoundResult` is
returned.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from . import content, economy, progression
from .pet import Pet, utcnow


def _as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


OUTCOME_DELTAS = {
    "loved": {"coins": 8, "happiness": 6, "xp": 3, "bond": 3},
    "liked": {"coins": 4, "happiness": 4, "xp": 3, "bond": 1},
    "meh": {"coins": 1, "happiness": 2, "xp": 2, "bond": 0},
    "disliked": {"coins": 0, "happiness": -2, "xp": 1, "bond": -1},
}

OUTCOME_BY_POSITION = {0: "loved", 1: "liked", 2: "meh", 3: "meh", 4: "disliked", 5: "disliked"}

NATURE_POSITIVE = {"loved", "liked"}
NATURE_NEGATIVE = {"disliked"}


@dataclass(frozen=True)
class RoundResult:
    """Outcome of a single mini-game round."""

    success: bool
    message: str
    activity: str | None = None
    outcome: str | None = None
    coins: int = 0
    xp: int = 0
    bond: int = 0
    hunger_delta: int = 0
    happiness_delta: int = 0
    energy_delta: int = 0
    half_payout: bool = False


def _sleeping_until(pet):
    until = (pet.sleep or {}).get("until")
    if not until:
        return None
    try:
        return _as_utc(datetime.fromisoformat(str(until)))
    except ValueError:
        return None


def _reset_daily(pet, now):
    today = now.date().isoformat()
    daily = pet.daily or {}
    if not isinstance(daily, dict):
        daily = {}
    if daily.get("date") != today:
        daily = {"date": today, "rounds": 0, "care_bond": 0, "care_xp": 0}
    daily.setdefault("care_xp", 0)
    pet.daily = daily
    return daily


def _notebook_entry(pet, activity):
    notebook = pet.notebook or {}
    if not isinstance(notebook, dict):
        notebook = {}
    counts = notebook.get("counts", {})
    if not isinstance(counts, dict):
        counts = {}
    entry = counts.get(activity, {})
    if not isinstance(entry, dict):
        entry = {}
    return notebook, counts, entry


def _record_nature_result(pet, activity, outcome):
    """Record a nature-driven (non state-bent) result for notebook counting.

    Shy pets exclude their ambiguous quirk activity entirely.
    """
    if pet.primary == "shy" and activity == content.shy_ambiguous_activity(pet.name):
        return
    notebook, counts, entry = _notebook_entry(pet, activity)
    positive = int(entry.get("positive", 0))
    negative = int(entry.get("negative", 0))
    if outcome in NATURE_POSITIVE:
        positive += 1
    elif outcome in NATURE_NEGATIVE:
        negative += 1
    counts[activity] = {"positive": positive, "negative": negative}
    notebook["counts"] = counts
    pet.notebook = notebook


def _is_confirmed(pet, activity):
    notebook, counts, entry = _notebook_entry(pet, activity)
    if not isinstance(entry, dict):
        return False
    return int(entry.get("positive", 0)) >= 2


def rank_activities(pet):
    """Public alias for :func:`content.rank_activities` (state-bent ranking)."""
    return content.rank_activities(pet)


def nature_rank(pet):
    """Public alias for :func:`content.nature_rank` (nature-only ranking)."""
    return content.nature_rank(pet)


def offer(pet, rng):
    """Offer ``ROUND_OFFER_SIZE`` distinct activities drawn from the pool."""
    return list(rng.sample(content.ACTIVITIES, content.ROUND_OFFER_SIZE))


def hint_for(pet, rng):
    """Return a hint line based on the bond band, or ``None`` when none is due."""
    bond = int(getattr(pet, "bond", 0))
    if bond >= 60:
        return None
    top = nature_rank(pet)[0]
    if bond <= content.BOND_HINT_EXPLICIT_MAX:
        variants = (
            f"{pet.name} really loves {top}.",
            f"{pet.name} is happiest when doing {top}.",
        )
    else:
        variants = (
            f"{pet.name} seems to enjoy {top} these days.",
            f"{pet.name} might like {top}.",
        )
    return rng.choice(variants)


def can_play(pet, now=None):
    """Return ``(allowed, message)`` for the mini-game gates."""
    now = _as_utc(now) if now is not None else utcnow()
    if pet.sick:
        return False, f"{pet.name} is too sick to play right now."
    if int(pet.energy) < content.MINIGAME_MIN_ENERGY:
        return False, (
            f"{pet.name} is too tired to play (needs {content.MINIGAME_MIN_ENERGY} energy)."
        )
    until = _sleeping_until(pet)
    if until is not None and now < until:
        return False, f"{pet.name} is asleep and cannot play right now."
    return True, ""


def resolve(pet, activity, rng, now=None):
    """Play one round of the mini-game.

    Returns a :class:`RoundResult`. Gates are enforced before anything mutates.
    """
    now = _as_utc(now) if now is not None else utcnow()

    # --- Daily counters (UTC date) ---------------------------------------
    # Reset daily counter on date change, even if gates fail.
    daily = _reset_daily(pet, now)

    # --- Gates -----------------------------------------------------------
    allowed, reason = can_play(pet, now)
    if not allowed:
        return RoundResult(False, reason)

    activity = str(activity)
    if activity not in content.ACTIVITIES:
        return RoundResult(False, f"{activity} isn't a valid activity.")

    rounds_today = int(daily.get("rounds", 0))
    half_payout = rounds_today >= content.HALF_PAYOUT_AFTER_ROUND

    # --- Outcome (state-bent ranking) ------------------------------------
    ranking = rank_activities(pet)
    position = ranking.index(activity)
    outcome = OUTCOME_BY_POSITION[position]

    # Nature-driven outcome for notebook (no state bending).
    nature_position = nature_rank(pet).index(activity)
    nature_outcome = OUTCOME_BY_POSITION[nature_position]

    # --- Base deltas -----------------------------------------------------
    deltas = OUTCOME_DELTAS[outcome]
    coins = int(deltas["coins"])
    xp = int(deltas["xp"])
    bond_delta = int(deltas["bond"])
    happiness_delta = int(deltas["happiness"])
    hunger_delta = 2  # every round adds a little hunger
    energy_delta = -content.MINIGAME_ENERGY_COST

    # --- Toy bonus (+25% coins on the toy's activity, if owned) ---------
    toy_activity = None
    for item_id, item in content.ITEMS.items():
        if item.get("kind") == "permanent" and item.get("activity") == activity:
            toy_activity = item_id
            break
    toy_bonus = False
    if toy_activity and economy.owns(pet, toy_activity):
        coins = int(coins * (1 + content.TOY_COIN_BONUS))
        toy_bonus = True

    # --- Half payout from round 9 onward --------------------------------
    if half_payout:
        coins = coins // 2
        xp = xp // 2

    # --- Apply stats -----------------------------------------------------
    pet.energy = max(0, min(content.MAX_STAT, int(pet.energy) + energy_delta))
    pet.happiness = max(0, min(content.MAX_STAT, int(pet.happiness) + happiness_delta))
    pet.hunger = max(0, min(content.MAX_STAT, int(pet.hunger) + hunger_delta))
    pet.bond = max(0, min(content.MAX_STAT, int(pet.bond) + bond_delta))
    pet.clamp()

    # --- Coins / XP ------------------------------------------------------
    economy.award_coins(pet, coins)
    progression.award_xp(pet, xp)

    # --- Notebook (nature-driven only) -----------------------------------
    _record_nature_result(pet, activity, nature_outcome)

    # --- Daily round counter ---------------------------------------------
    daily["rounds"] = rounds_today + 1
    pet.daily = daily

    # --- Journal ---------------------------------------------------------
    pet.add_journal(
        "minigame",
        f"Played {activity}: {outcome} ({coins} coins).",
        now,
    )

    bonus_text = " (toy bonus)" if toy_bonus else ""
    half_text = " (half payout)" if half_payout else ""
    message = (
        f"{pet.name} played {activity} and {outcome}. "
        f"{coins} coins{bonus_text}{half_text}, {xp} xp."
    )
    return RoundResult(
        success=True,
        message=message,
        activity=activity,
        outcome=outcome,
        coins=coins,
        xp=xp,
        bond=bond_delta,
        hunger_delta=hunger_delta,
        happiness_delta=happiness_delta,
        energy_delta=energy_delta,
        half_payout=half_payout,
    )
