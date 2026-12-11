"""Petaverse: a tiny persistent virtual pet for your terminal."""

from . import content, economy, minigame, story
from .actions import (
    ActionResult,
    feed,
    is_asleep,
    play,
    rest,
    sleep,
    sleep_remaining_minutes,
    wake,
)
from .content import Personality, Species
from .economy import EconomyResult, award_coins, buy, can_afford, owns, use_item
from .minigame import (
    RoundResult,
    can_play,
    hint_for,
    offer,
    rank_activities,
    resolve,
)
from .pet import Mood, Pet
from .progression import award_xp, level_for_xp, stage_for
from .simulation import SimulationResult, simulate
from .storage import get_save_path, load_pet, save_pet
from .story import advance, due_beat, mark_read

__version__ = "1.4.0"

__all__ = [
    "Pet",
    "Mood",
    "Species",
    "Personality",
    "ActionResult",
    "feed",
    "play",
    "rest",
    "sleep",
    "wake",
    "is_asleep",
    "sleep_remaining_minutes",
    "simulate",
    "SimulationResult",
    "load_pet",
    "save_pet",
    "get_save_path",
    "award_xp",
    "level_for_xp",
    "stage_for",
    "EconomyResult",
    "award_coins",
    "can_afford",
    "owns",
    "buy",
    "use_item",
    "RoundResult",
    "can_play",
    "offer",
    "resolve",
    "rank_activities",
    "hint_for",
    "due_beat",
    "advance",
    "mark_read",
    "content",
    "economy",
    "minigame",
    "story",
    "__version__",
]
