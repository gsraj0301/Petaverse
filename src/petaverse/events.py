"""Random events and species-specific behaviour hooks."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import content
from . import progression
from .pet import Pet


@dataclass(frozen=True)
class Event:
    """A small random happening with optional stat deltas."""

    key: str
    message: str
    deltas: dict[str, int] = field(default_factory=dict)
    weight: int = 10
    boost_hooks: frozenset[str] = frozenset()
    boost_flags: frozenset[str] = frozenset()
    min_stats: dict[str, int] = field(default_factory=dict)
    max_stats: dict[str, int] = field(default_factory=dict)

    def eligible(self, pet: Pet) -> bool:
        """Return whether this event makes sense for the pet's current state."""
        for stat, minimum in self.min_stats.items():
            if getattr(pet, stat) < minimum:
                return False
        for stat, maximum in self.max_stats.items():
            if getattr(pet, stat) > maximum:
                return False
        return True


EVENTS: tuple[Event, ...] = (
    Event("idle_look", "{name} looks around the room.", weight=10),
    Event("stretch", "{name} stretches contentedly.", weight=8),
    Event(
        "happy_sound",
        "{name} makes a happy little sound.",
        deltas={"happiness": 2},
        weight=7,
    ),
    Event(
        "yawn",
        "{name} yawns and blinks slowly.",
        deltas={"energy": 1},
        weight=6,
    ),
    Event(
        "sniff",
        "{name} sniffs the air curiously.",
        weight=6,
        boost_flags=frozenset({"explorer"}),
    ),
    Event(
        "discovery",
        "{name} discovers a shiny trinket and is delighted.",
        deltas={"happiness": 3},
        weight=4,
        boost_flags=frozenset({"explorer"}),
    ),
    Event(
        "trouble",
        "{name} nudges something off a shelf and looks innocent.",
        deltas={"happiness": 1},
        weight=3,
        boost_flags=frozenset({"troublemaker"}),
    ),
    Event(
        "snack_dream",
        "{name} dreams about snacks.",
        deltas={"hunger": 2},
        weight=4,
        boost_flags=frozenset({"food_excitement"}),
    ),
    Event(
        "nuzzle",
        "{name} nuzzles up against you.",
        deltas={"happiness": 3},
        weight=5,
        boost_flags=frozenset({"seeks_attention"}),
    ),
    Event(
        "aloof",
        "{name} ignores you and grooms instead.",
        deltas={"happiness": -1},
        weight=4,
        boost_hooks=frozenset({"aloof"}),
    ),
    Event(
        "greeting",
        "{name} rushes over to greet you.",
        deltas={"happiness": 4},
        weight=4,
        boost_hooks=frozenset({"return_greeting"}),
    ),
    Event(
        "mimic",
        "{name} repeats a word you said earlier.",
        deltas={"happiness": 2},
        weight=4,
        boost_hooks=frozenset({"mimic"}),
    ),
    Event(
        "trick",
        "A tiny illusion shimmers around {name}.",
        deltas={"happiness": 2},
        weight=4,
        boost_hooks=frozenset({"trick"}),
    ),
    Event(
        "sunbeam_nap",
        "{name} finds a warm patch of sunlight and dozes.",
        deltas={"energy": 2, "happiness": 1},
        weight=5,
        max_stats={"energy": 60},
    ),
    Event(
        "cricket_chase",
        "{name} pounces at an imaginary cricket.",
        deltas={"happiness": 2, "energy": -1},
        weight=4,
        boost_flags=frozenset({"asks_play", "loves_activity"}),
        min_stats={"energy": 30},
    ),
    Event(
        "toy_toss",
        "{name} tosses a favourite toy into the air.",
        deltas={"happiness": 2, "energy": -1},
        weight=4,
        boost_flags=frozenset({"loves_activity"}),
        min_stats={"energy": 30},
    ),
    Event(
        "door_watch",
        "{name} watches the door with quiet, hopeful attention.",
        deltas={"happiness": 1},
        weight=4,
        boost_hooks=frozenset({"return_greeting"}),
    ),
    Event(
        "tail_wag",
        "{name} wags their tail in a happy little rhythm.",
        deltas={"happiness": 2},
        weight=4,
        boost_flags=frozenset({"greets_on_return"}),
    ),
    Event(
        "quiet_company",
        "{name} settles quietly beside you.",
        deltas={"happiness": 1},
        weight=5,
        max_stats={"energy": 50},
    ),
    Event(
        "stare_contest",
        "{name} holds a staring contest with you and wins.",
        deltas={"happiness": 1},
        weight=3,
        boost_hooks=frozenset({"aloof"}),
    ),
    Event(
        "knead_blanket",
        "{name} kneads a blanket into a perfect little nest.",
        deltas={"energy": 1, "happiness": 1},
        weight=3,
        boost_hooks=frozenset({"aloof"}),
    ),
    Event(
        "mimic_sound",
        "{name} copies the sound of your keyboard.",
        deltas={"happiness": 2},
        weight=3,
        boost_hooks=frozenset({"mimic"}),
    ),
    Event(
        "sing_song",
        "{name} whistles a little tune to themself.",
        deltas={"happiness": 2},
        weight=3,
        boost_hooks=frozenset({"chatty_events"}),
    ),
    Event(
        "shadow_trick",
        "{name} makes their shadow flicker and bow.",
        deltas={"happiness": 2},
        weight=3,
        boost_hooks=frozenset({"mysterious_events"}),
    ),
    Event(
        "illusion_game",
        "{name} hides a toy behind a tiny illusion.",
        deltas={"happiness": 2, "energy": -1},
        weight=3,
        boost_hooks=frozenset({"trick"}),
        min_stats={"energy": 20},
    ),
    Event(
        "sock_theft",
        "{name} steals a sock and looks very pleased with themself.",
        deltas={"happiness": 2},
        weight=3,
        boost_flags=frozenset({"troublemaker"}),
    ),
    Event(
        "snack_beg",
        "{name} gives you the big-eyed snack stare.",
        deltas={"hunger": 1},
        weight=4,
        boost_flags=frozenset({"food_excitement"}),
        min_stats={"hunger": 40},
    ),
    Event(
        "happy_crumb",
        "{name} finds a forgotten crumb and is thrilled.",
        deltas={"hunger": -1, "happiness": 1},
        weight=3,
        boost_flags=frozenset({"food_excitement"}),
        min_stats={"hunger": 30},
    ),
    Event(
        "food_nap",
        "{name} naps contentedly with a full belly.",
        deltas={"energy": 2},
        weight=3,
        max_stats={"hunger": 20},
    ),
    Event(
        "play_bow",
        "{name} drops into a playful bow.",
        deltas={"happiness": 2},
        weight=4,
        boost_flags=frozenset({"asks_play"}),
        min_stats={"energy": 40},
    ),
    Event(
        "sleepy_blink",
        "{name} blinks slowly and leans against you.",
        deltas={"happiness": 1, "energy": 1},
        weight=4,
        boost_flags=frozenset({"sleeps_more"}),
        max_stats={"energy": 40},
    ),
    Event(
        "proud_pose",
        "{name} strikes a confident pose.",
        deltas={"happiness": 1},
        weight=3,
        boost_flags=frozenset({"confident"}),
    ),
    Event(
        "peek_out",
        "{name} peeks out from a safe hiding spot.",
        deltas={"happiness": 1},
        weight=3,
        boost_flags=frozenset({"slow_warmup"}),
        max_stats={"happiness": 50},
    ),
    Event(
        "deep_breath",
        "{name} takes a slow, steady breath.",
        deltas={"happiness": 1},
        weight=3,
        max_stats={"happiness": 40},
    ),
    Event(
        "health_rest",
        "{name} rests quietly until they feel steadier.",
        deltas={"health": 1},
        weight=3,
        max_stats={"health": 60},
    ),
    Event(
        "healthy_glow",
        "{name} looks bright-eyed and healthy.",
        weight=3,
        min_stats={"health": 80},
    ),
    Event(
        "hungry_ache",
        "{name} curls around a hungry little ache.",
        deltas={"happiness": -1},
        weight=3,
        min_stats={"hunger": 75},
    ),
)

HOOK_BOOST = 3
FLAG_BOOST = 3
EVENT_XP = 1


def weighted_events(pet: Pet) -> list[tuple[Event, int]]:
    """Return each event with its weight for this specific pet."""
    hooks = content.SPECIES[pet.species].hooks
    flags = pet.effect().flags
    weighted: list[tuple[Event, int]] = []
    for event in EVENTS:
        if not event.eligible(pet):
            continue
        weight = event.weight
        if event.boost_hooks & hooks:
            weight *= HOOK_BOOST
        if event.boost_flags & flags:
            weight *= FLAG_BOOST
        weighted.append((event, max(1, weight)))
    return weighted


def pick_event(pet: Pet, rng: random.Random) -> Event:
    """Pick a weighted random event using the injected RNG."""
    weighted = weighted_events(pet)
    events = [event for event, _ in weighted]
    weights = [weight for _, weight in weighted]
    return rng.choices(events, weights=weights, k=1)[0]


def apply_event(pet: Pet, event: Event) -> str:
    """Apply an event's stat deltas and return its formatted message."""
    for stat, delta in event.deltas.items():
        if stat in content.STATS:
            setattr(pet, stat, getattr(pet, stat) + delta)
    pet.clamp()
    progression.award_xp(pet, EVENT_XP)
    return event.message.format(name=pet.name)


def greeting_on_return(pet: Pet) -> str | None:
    """Return a species greeting after an absence, if the species has one."""
    if "return_greeting" not in content.SPECIES[pet.species].hooks:
        return None
    pet.happiness += 5
    pet.clamp()
    return f"{pet.name} bounds over, tail wagging, thrilled to see you again!"
