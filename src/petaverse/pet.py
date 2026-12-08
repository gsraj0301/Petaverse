"""The Pet data model, its derived mood, and its invariants."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from . import content

MIN_STAT = 0
MAX_STAT = 100
MAX_NAME_LEN = 24
SAVE_VERSION = 1


class Mood(str, Enum):
    HAPPY = "happy"
    HUNGRY = "hungry"
    SLEEPY = "sleepy"
    BORED = "bored"
    SAD = "sad"


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    """Attach UTC to a naive datetime; leave aware datetimes untouched."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _as_int(value: object, default: int) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _as_datetime(value: object, default: datetime) -> datetime:
    if isinstance(value, datetime):
        return _as_utc(value)
    if isinstance(value, str):
        text = value[:-1] + "+00:00" if value.endswith("Z") else value
        try:
            return _as_utc(datetime.fromisoformat(text))
        except ValueError:
            return default
    return default


def _validate_name(value: object) -> str:
    """Return a stripped, validated pet name.

    Name rules live here so construction and the CLI rename flow cannot drift.
    """
    name = str(value).strip()
    if not name:
        raise ValueError("pet name must not be empty")
    if len(name) > MAX_NAME_LEN:
        raise ValueError(f"pet name must be at most {MAX_NAME_LEN} characters")
    return name


@dataclass
class Pet:
    """A single virtual pet.

    Stats live on the pet; game rules live in :mod:`petaverse.actions`. Every
    state change funnels through :meth:`clamp`, so the invariants below always
    hold:

    * every stat is within ``0..100``
    * ``hunger`` higher means hungrier
    * ``mood`` is derived, never stored
    """

    name: str
    species: str = "cat"
    primary: str = "curious"
    secondary: str | None = None
    hunger: int = 30
    happiness: int = 70
    energy: int = 70
    health: int = 100
    interactions: int = 0
    created_at: datetime = field(default_factory=utcnow)
    last_updated: datetime = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        self.name = _validate_name(self.name)
        if self.species not in content.SPECIES:
            raise ValueError(f"unknown species: {self.species!r}")
        if self.primary not in content.PERSONALITIES:
            raise ValueError(f"unknown personality: {self.primary!r}")
        if self.secondary is not None and self.secondary not in content.PERSONALITIES:
            raise ValueError(f"unknown secondary personality: {self.secondary!r}")
        if self.secondary == self.primary:
            raise ValueError("secondary personality must differ from primary")
        self.created_at = _as_utc(self.created_at)
        self.last_updated = _as_utc(self.last_updated)
        self.clamp()

    def clamp(self) -> None:
        """Enforce the stat invariants."""
        self.hunger = min(MAX_STAT, max(MIN_STAT, int(self.hunger)))
        self.happiness = min(MAX_STAT, max(MIN_STAT, int(self.happiness)))
        self.energy = min(MAX_STAT, max(MIN_STAT, int(self.energy)))
        self.health = min(MAX_STAT, max(MIN_STAT, int(self.health)))
        self.interactions = max(0, int(self.interactions))

    @property
    def mood(self) -> Mood:
        """Derive the current mood from stats.

        Order matters: a pet that is both sleepy and hungry shows as sleepy.
        """
        if self.energy < 20:
            return Mood.SLEEPY
        if self.hunger > 70:
            return Mood.HUNGRY
        if self.health < 30:
            return Mood.SAD
        if self.happiness < 30:
            return Mood.BORED
        return Mood.HAPPY

    def effect(self) -> content.Effect:
        """Return this pet's composed personality modifiers."""
        return content.compose(self.primary, self.secondary)

    def touch(self, now: datetime | None = None) -> None:
        """Record an interaction and update the timestamp."""
        self.interactions += 1
        self.last_updated = _as_utc(now) if now is not None else utcnow()

    def to_dict(self) -> dict:
        """Serialize the pet to a JSON-friendly dictionary."""
        return {
            "version": SAVE_VERSION,
            "name": self.name,
            "species": self.species,
            "primary": self.primary,
            "secondary": self.secondary,
            "hunger": self.hunger,
            "happiness": self.happiness,
            "energy": self.energy,
            "health": self.health,
            "interactions": self.interactions,
            "created_at": self.created_at.isoformat(),
            "last_updated": self.last_updated.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Pet":
        """Build a pet from a save dictionary, tolerating bad or missing data."""
        if not isinstance(data, dict):
            raise ValueError("save data must be an object")

        name = str(data.get("name") or "Pet").strip()[:MAX_NAME_LEN] or "Pet"

        species = data.get("species")
        if species not in content.SPECIES:
            species = next(iter(content.SPECIES))

        primary = data.get("primary")
        if primary not in content.PERSONALITIES:
            primary = next(iter(content.PERSONALITIES))

        secondary = data.get("secondary")
        if secondary not in content.PERSONALITIES or secondary == primary:
            secondary = None

        now = utcnow()
        return cls(
            name=name,
            species=species,
            primary=primary,
            secondary=secondary,
            hunger=_as_int(data.get("hunger"), 30),
            happiness=_as_int(data.get("happiness"), 70),
            energy=_as_int(data.get("energy"), 70),
            health=_as_int(data.get("health"), 100),
            interactions=_as_int(data.get("interactions"), 0),
            created_at=_as_datetime(data.get("created_at"), now),
            last_updated=_as_datetime(data.get("last_updated"), now),
        )
