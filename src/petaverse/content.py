"""Static game content: the species and personality registries."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

SECONDARY_WEIGHT = 0.5
MAX_ACTION_MOD = 20
DECAY_MULT_MIN = 0.5
DECAY_MULT_MAX = 2.0

STATS = ("hunger", "happiness", "energy", "health")


class Species(str, Enum):
    CAT = "cat"
    DOG = "dog"
    PARROT = "parrot"
    KITSUNE = "kitsune"


class Personality(str, Enum):
    PLAYFUL = "playful"
    LAZY = "lazy"
    CURIOUS = "curious"
    AFFECTIONATE = "affectionate"
    MISCHIEVOUS = "mischievous"
    SHY = "shy"
    ENERGETIC = "energetic"
    FOODIE = "foodie"
    LOYAL = "loyal"
    BRAVE = "brave"


@dataclass(frozen=True)
class SpeciesProfile:
    key: str
    label: str
    faces: dict[str, str]
    movements: tuple[str, ...]
    hooks: frozenset[str]
    flavor: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class PersonalityProfile:
    key: str
    label: str
    tagline: str
    action_mods: dict[str, int]
    decay_mults: dict[str, float]
    flags: frozenset[str]


@dataclass(frozen=True)
class Effect:
    action_mods: dict[str, int]
    decay_mults: dict[str, float]
    flags: frozenset[str]


SPECIES: dict[str, SpeciesProfile] = {
    "cat": SpeciesProfile(
        key="cat",
        label="Cat",
        faces={
            "happy": "(=^.^=)",
            "hungry": "(=o.o=)",
            "sleepy": "(=-.-=) zZ",
            "bored": "(=._.=)",
            "sad": "(=T.T=)",
        },
        movements=("walks", "stretches", "curls up", "swishes its tail", "sleeps"),
        hooks=frozenset({"aloof", "curious_events"}),
        flavor={
            "adopt": ("The cat blinks at you slowly.",),
            "feed": ("The cat sniffs the food before eating.",),
            "idle": ("The cat stares at a spot on the wall.",),
        },
    ),
    "dog": SpeciesProfile(
        key="dog",
        label="Dog",
        faces={
            "happy": "\\_(^w^)_/",
            "hungry": "\\_(o.o)_/",
            "sleepy": "\\_(u.u)_/ zZ",
            "bored": "\\_(._.)_/",
            "sad": "\\_(T.T)_/",
        },
        movements=("runs", "jumps", "sits", "wags its tail"),
        hooks=frozenset({"return_greeting", "playful_events"}),
        flavor={
            "adopt": ("The dog wags its tail so hard it wobbles.",),
            "feed": ("The dog wolfs the food down happily.",),
            "idle": ("The dog brings you a well-chewed toy.",),
        },
    ),
    "parrot": SpeciesProfile(
        key="parrot",
        label="Parrot",
        faces={
            "happy": "(^v^)>",
            "hungry": "(o.o)>",
            "sleepy": "(u.u)> zZ",
            "bored": "(._.)>",
            "sad": "(T.T)>",
        },
        movements=("hops", "flutters", "flaps its wings", "tilts its head"),
        hooks=frozenset({"mimic", "chatty_events"}),
        flavor={
            "adopt": ("The parrot tilts its head at you.",),
            "feed": ("The parrot pecks at the food and chirps.",),
            "idle": ("The parrot practices a word under its breath.",),
        },
    ),
    "kitsune": SpeciesProfile(
        key="kitsune",
        label="Kitsune",
        faces={
            "happy": "(^_^)~",
            "hungry": "(o_o)~",
            "sleepy": "(u_u)~ zZ",
            "bored": "(._.)~",
            "sad": "(T_T)~",
        },
        movements=("walks gracefully", "jumps", "swishes its tails", "spins playfully"),
        hooks=frozenset({"trick", "mysterious_events"}),
        flavor={
            "adopt": ("The kitsune's tails shimmer, then settle.",),
            "feed": ("The kitsune accepts the food with a bow.",),
            "idle": ("A tiny illusion flickers at the edge of your vision.",),
        },
    ),
}


PASSIVE_FLAGS = frozenset(
    {
        "sleeps_more",
        "explorer",
        "loves_activity",
        "food_excitement",
        "confident",
        "greets_on_return",
    }
)


PERSONALITIES: dict[str, PersonalityProfile] = {
    "playful": PersonalityProfile(
        key="playful",
        label="Playful",
        tagline="Frequently asks to play.",
        action_mods={"play.happiness": 10},
        decay_mults={},
        flags=frozenset({"asks_play"}),
    ),
    "lazy": PersonalityProfile(
        key="lazy",
        label="Lazy",
        tagline="Sleeps more often.",
        action_mods={"sleep.energy": 15},
        decay_mults={"energy": 0.7},
        flags=frozenset({"sleeps_more"}),
    ),
    "curious": PersonalityProfile(
        key="curious",
        label="Curious",
        tagline="Explores and discovers random things.",
        action_mods={},
        decay_mults={},
        flags=frozenset({"explorer"}),
    ),
    "affectionate": PersonalityProfile(
        key="affectionate",
        label="Affectionate",
        tagline="Seeks attention and enjoys interaction.",
        action_mods={"feed.happiness": 5, "play.happiness": 5},
        decay_mults={},
        flags=frozenset({"seeks_attention"}),
    ),
    "mischievous": PersonalityProfile(
        key="mischievous",
        label="Mischievous",
        tagline="Occasionally creates trouble.",
        action_mods={},
        decay_mults={},
        flags=frozenset({"troublemaker"}),
    ),
    "shy": PersonalityProfile(
        key="shy",
        label="Shy",
        tagline="Takes time to respond to interactions.",
        action_mods={},
        decay_mults={},
        flags=frozenset({"slow_warmup"}),
    ),
    "energetic": PersonalityProfile(
        key="energetic",
        label="Energetic",
        tagline="Recovers quickly and loves activities.",
        action_mods={"play.energy": 5},
        decay_mults={"energy": 0.8},
        flags=frozenset({"loves_activity"}),
    ),
    "foodie": PersonalityProfile(
        key="foodie",
        label="Foodie",
        tagline="Gets excited about food.",
        action_mods={"feed.happiness": 5},
        decay_mults={"hunger": 1.5},
        flags=frozenset({"food_excitement"}),
    ),
    "loyal": PersonalityProfile(
        key="loyal",
        label="Loyal",
        tagline="Reacts positively when the owner returns.",
        action_mods={},
        decay_mults={},
        flags=frozenset({"greets_on_return"}),
    ),
    "brave": PersonalityProfile(
        key="brave",
        label="Brave",
        tagline="Responds confidently to unexpected events.",
        action_mods={},
        decay_mults={},
        flags=frozenset({"confident"}),
    ),
}


def compose(primary: str, secondary: str | None = None) -> Effect:
    """Combine two personalities into one set of modifiers.

    The primary trait applies at full strength. The secondary trait applies at
    ``SECONDARY_WEIGHT`` (50%) for stat effects, and contributes only passive
    flags. The result is clamped so stacked traits cannot break the game.
    """
    primary_profile = PERSONALITIES[primary]

    action_mods: dict[str, float] = {}
    decay_mults: dict[str, float] = {}
    flags = set(primary_profile.flags)

    for key, value in primary_profile.action_mods.items():
        action_mods[key] = action_mods.get(key, 0.0) + value
    for key, value in primary_profile.decay_mults.items():
        decay_mults[key] = decay_mults.get(key, 1.0) * value

    if secondary and secondary != primary:
        secondary_profile = PERSONALITIES[secondary]
        for key, value in secondary_profile.action_mods.items():
            action_mods[key] = action_mods.get(key, 0.0) + value * SECONDARY_WEIGHT
        for key, value in secondary_profile.decay_mults.items():
            softened = 1.0 + (value - 1.0) * SECONDARY_WEIGHT
            decay_mults[key] = decay_mults.get(key, 1.0) * softened
        flags |= secondary_profile.flags & PASSIVE_FLAGS

    final_mods = {
        key: max(-MAX_ACTION_MOD, min(MAX_ACTION_MOD, int(round(value))))
        for key, value in action_mods.items()
    }
    final_decay = {
        key: max(DECAY_MULT_MIN, min(DECAY_MULT_MAX, value))
        for key, value in decay_mults.items()
    }
    return Effect(
        action_mods=final_mods,
        decay_mults=final_decay,
        flags=frozenset(flags),
    )
