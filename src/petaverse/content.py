"""Static game content: the species and personality registries."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

SECONDARY_WEIGHT = 0.5
MAX_ACTION_MOD = 20
DECAY_MULT_MIN = 0.5
DECAY_MULT_MAX = 2.0

MAX_STAT = 100

STATS = ("hunger", "happiness", "energy", "health")

ACTIVITIES = ("chase", "cuddle", "explore", "trick", "snack", "nap")

# --- Mini-game constants -------------------------------------------------
MINIGAME_ENERGY_COST = 12
MINIGAME_MIN_ENERGY = 30
HALF_PAYOUT_AFTER_ROUND = 8
ROUND_OFFER_SIZE = 3

# --- Sleep constants -----------------------------------------------------
SLEEP_MAX_MINUTES = 180
SLEEP_CURVE_K = 0.02
SLEEP_EARLY_WAKE_FACTOR = 0.6
SLEEP_EARLY_WAKE_HAPPINESS = -5
SLEEP_HUNGER_RATE = 0.5
HUNGER_PER_HOUR = 4.0

# --- Economy constants ---------------------------------------------------
LEVEL_UP_COINS_PER_LEVEL = 25
CARE_COIN = 2
CARE_BOND_DAILY_CAP = 6
CARE_XP_DAILY_CAP = 38
TREAT_LIKE_BOND_BONUS = 3
TOY_COIN_BONUS = 0.25

# --- Bond hint bands -----------------------------------------------------
BOND_HINT_EXPLICIT_MAX = 24
BOND_HINT_VAGUE_MAX = 59

# --- Story constants -----------------------------------------------------
STORY_CHAPTER_COINS = 40
ADOPTION_ENERGY = 100

# --- Quirks --------------------------------------------------------------
QUIRK_IDS = tuple(
    f"{prefix}_{activity}" for activity in ACTIVITIES for prefix in ("loves", "dislikes")
)


def assign_quirks(rng: random.Random, count: int = 2) -> list[str]:
    """Pick ``count`` distinct quirk ids using the injected RNG."""
    count = max(0, min(count, len(QUIRK_IDS)))
    return list(rng.sample(QUIRK_IDS, count))


def shy_ambiguous_activity(pet_name: str) -> str:
    """Deterministic activity a shy pet never lets confirm (excluded from notebook counting)."""
    index = sum(ord(ch) for ch in pet_name) % len(ACTIVITIES)
    return ACTIVITIES[index]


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
    portraits: dict[str, tuple[str, ...]] | None = None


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
        portraits={
            "happy": (
                " /\\_/\\",
                "( o.o )",
                " > ^ <",
            ),
            "sleepy": (
                " /\\_/\\",
                "(-.-) zZ",
                " > ^ <",
            ),
        },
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
        portraits={
            "happy": (
                "  /^ ^\\",
                " ( o.o )",
                "  \\ v /",
            ),
            "sleepy": (
                "  /u u\\",
                " ( o.o )",
                "  \\ zZ",
            ),
        },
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
        portraits={
            "happy": (
                "  (^v^)",
                " /(o.o)\\",
                "  >  <",
            ),
            "sleepy": (
                "  (u.u)",
                " /(o.o)\\",
                "  > zZ",
            ),
        },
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
        portraits={
            "happy": (
                "  (^_^)",
                " /(o_o)~~",
                "  ~  ~",
            ),
            "sleepy": (
                "  (u_u)",
                " /(o_o)~~",
                "  ~ zZ",
            ),
        },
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


@dataclass(frozen=True)
class StageProfile:
    key: str
    label: str
    min_level: int
    min_age_days: float


STAGES: tuple[StageProfile, ...] = (
    StageProfile("baby", "Baby", 1, 0.0),
    StageProfile("child", "Child", 3, 1.0),
    StageProfile("adult", "Adult", 8, 3.0),
    StageProfile("elder", "Elder", 15, 7.0),
)


LEVEL_XP_STEP = 100
MAX_LEVEL = 50


def level_for_xp(xp: int) -> int:
    xp = max(0, int(xp))
    return min(MAX_LEVEL, 1 + xp // LEVEL_XP_STEP)


def stage_for(level: int, age_days: float) -> str:
    current = STAGES[0].key
    for stage in STAGES:
        if level >= stage.min_level and age_days >= stage.min_age_days:
            current = stage.key
        else:
            break
    return current


# --- Activity ranking tables (tunable; used by the mini-game) ------------
SPECIES_ACTIVITY: dict[str, dict[str, int]] = {
    "cat": {"chase": 3, "cuddle": 2, "explore": 4, "trick": 1, "snack": 2, "nap": 5},
    "dog": {"chase": 5, "cuddle": 4, "explore": 2, "trick": 2, "snack": 3, "nap": 2},
    "parrot": {"chase": 2, "cuddle": 3, "explore": 4, "trick": 3, "snack": 2, "nap": 1},
    "kitsune": {"chase": 4, "cuddle": 1, "explore": 5, "trick": 5, "snack": 2, "nap": 1},
}

PERSONALITY_ACTIVITY: dict[str, dict[str, int]] = {
    "playful": {"chase": 3, "trick": 3, "explore": 2},
    "lazy": {"nap": 4, "cuddle": 2},
    "curious": {"explore": 4, "chase": 2},
    "affectionate": {"cuddle": 4, "chase": 1},
    "mischievous": {"trick": 4, "chase": 2},
    "shy": {"cuddle": 1, "nap": 3},
    "energetic": {"chase": 4, "explore": 3},
    "foodie": {"snack": 5, "cuddle": 1},
    "loyal": {"cuddle": 3, "chase": 2},
    "brave": {"explore": 3, "trick": 2},
}

QUIRK_ACTIVITY: dict[str, dict[str, int]] = {}
for activity in ACTIVITIES:
    QUIRK_ACTIVITY[f"loves_{activity}"] = {activity: 4}
    QUIRK_ACTIVITY[f"dislikes_{activity}"] = {activity: -4}


def _state_bonus(pet, activity: str) -> int:
    bonus = 0
    if activity == "snack" and pet.hunger >= 60:
        bonus += 4
    if activity == "nap" and pet.energy <= 30:
        bonus += 4
    if activity == "cuddle" and pet.happiness <= 40:
        bonus += 3
    if pet.sick and activity in ("cuddle", "nap"):
        bonus += 1
    return bonus


def rank_activities(pet, include_state: bool = True) -> list[str]:
    """Return all activities ranked best-first for this pet.

    Pure function of species, primary personality, secondary personality at
    half weight, stored quirks, and (optionally) current stats. Ties break by
    the fixed ACTIVITIES order so ranking is deterministic.
    """
    species_table = SPECIES_ACTIVITY.get(pet.species, {})
    primary_table = PERSONALITY_ACTIVITY.get(pet.primary, {})
    secondary_table = (
        PERSONALITY_ACTIVITY.get(pet.secondary, {}) if pet.secondary else {}
    )

    scores: dict[str, int] = {}
    for activity in ACTIVITIES:
        score = (
            species_table.get(activity, 0)
            + primary_table.get(activity, 0)
            + round(secondary_table.get(activity, 0) * SECONDARY_WEIGHT)
        )
        for quirk in pet.quirks:
            score += QUIRK_ACTIVITY.get(quirk, {}).get(activity, 0)
        if include_state:
            score += _state_bonus(pet, activity)
        scores[activity] = score

    return sorted(ACTIVITIES, key=lambda a: (-scores[a], ACTIVITIES.index(a)))


def nature_rank(pet) -> list[str]:
    """Rank by nature only (species, personality, quirks) — no state bending."""
    return rank_activities(pet, include_state=False)


def level_up_coins(old_level: int, new_level: int) -> int:
    """Coins earned when a pet gains levels (25 per new level)."""
    old_level = max(0, int(old_level))
    new_level = max(old_level, int(new_level))
    return sum(LEVEL_UP_COINS_PER_LEVEL * lvl for lvl in range(old_level + 1, new_level + 1))


# --- Items registry -------------------------------------------------------
ITEMS: dict[str, dict] = {
    "treat": {
        "price": 12,
        "kind": "consumable",
        "label": "Treat",
        "description": "A tasty snack: hunger -15, happiness +5, bond +1.",
    },
    "tonic": {
        "price": 30,
        "kind": "consumable",
        "label": "Tonic",
        "description": "Restorative: health +20; counts as one rest toward recovery.",
    },
    "toy_chase": {
        "price": 40,
        "kind": "permanent",
        "label": "Chase Toy",
        "description": "+25% coins when you pick chase.",
        "activity": "chase",
    },
    "toy_explore": {
        "price": 40,
        "kind": "permanent",
        "label": "Explore Toy",
        "description": "+25% coins when you pick explore.",
        "activity": "explore",
    },
    "toy_trick": {
        "price": 40,
        "kind": "permanent",
        "label": "Trick Toy",
        "description": "+25% coins when you pick trick.",
        "activity": "trick",
    },
    "cosy_bed": {
        "price": 120,
        "kind": "permanent",
        "label": "Cosy Bed",
        "description": "Sleep duration x 0.8 (permanent).",
    },
    "ribbon": {
        "price": 200,
        "kind": "cosmetic",
        "label": "Ribbon",
        "description": "Cosmetic only.",
    },
    "hat": {
        "price": 300,
        "kind": "cosmetic",
        "label": "Hat",
        "description": "Cosmetic only.",
    },
}


def item_price(item_id: str) -> int:
    return int(ITEMS[item_id]["price"]) if item_id in ITEMS else 0


# --- Story content (placeholders; real writing is a separate task) --------
STORY_BEATS: dict[int, dict[str, tuple[str, ...]]] = {
    1: {
        "cat": ("The town is quiet, and {name} waits on the step.", "A soft breeze stirs the leaves."),
        "dog": ("{name} paces the empty square, tail low.", "They keep watch for you."),
        "parrot": ("{name} repeats your name to the rafters.", "No one answers back."),
        "kitsune": ("{name} watches an illusion flicker and fade.", "The town holds its breath."),
    },
    2: {
        "cat": ("Small things keep moving when no one is looking.", "{name} is not surprised."),
        "dog": ("The bread vanishes from the counter each dawn.", "{name} guards it anyway."),
        "parrot": ("A tune hums through the empty streets at dusk.", "{name} whistles it back."),
        "kitsune": ("Shadows stretch longer than they should.", "{name} smiles, knowing."),
    },
    3: {
        "cat": ("The door stays shut, yet {name} finds a way through.", "They curl where the light was."),
        "dog": ("{name} barks at a visitor who never arrives.", "Loyalty is all they have left."),
        "parrot": ("{name} mimics a voice that hasn't lived here in years.", "The words echo alone."),
        "kitsune": ("An old tale whispers through {name}'s tails.", "The truth is half-remembered."),
    },
    4: {
        "cat": ("The town was never empty — it was waiting.", "{name} kept it alive for you."),
        "dog": ("They guarded the silence so you would have something to return to.", "{name} rests, finally."),
        "parrot": ("Every repeated word was a lantern in the dark.", "{name} lit the way home."),
        "kitsune": ("The illusion was the town itself, held by small magic.", "{name} lets it go."),
    },
    5: {
        "cat": ("Life returns to the streets, one pawstep at a time.", "{name} is no longer alone."),
        "dog": ("The square fills with laughter and barking again.", "{name} wags, home at last."),
        "parrot": ("Songs and voices spill from every window.", "{name} adds theirs to the chorus."),
        "kitsune": ("Lanterns bloom where shadows used to gather.", "{name} spins, and the world spins with them."),
    },
}


def story_beat_text(beat: int, species: str, tone: str = "normal") -> str:
    """Return a placeholder line for a beat (with a ``{name}`` placeholder).

    ``tone`` selects a variant index; neglect picks the quieter variant.
    The caller formats it with the pet's name.
    """
    lines = STORY_BEATS.get(beat, {}).get(species, ("...",))
    index = 0 if tone == "normal" else min(1, len(lines) - 1)
    return lines[index]
