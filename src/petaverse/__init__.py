"""Petaverse: a tiny persistent virtual pet for your terminal."""

from . import content
from .actions import ActionResult, feed, play, sleep
from .content import Personality, Species
from .pet import Mood, Pet
from .simulation import SimulationResult, simulate
from .storage import get_save_path, load_pet, save_pet

__version__ = "1.1.0"

__all__ = [
    "Pet",
    "Mood",
    "Species",
    "Personality",
    "ActionResult",
    "feed",
    "play",
    "sleep",
    "simulate",
    "SimulationResult",
    "load_pet",
    "save_pet",
    "get_save_path",
    "content",
    "__version__",
]
