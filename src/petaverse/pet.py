"""The Pet data model, its derived mood, and its invariants."""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from . import content

MIN_STAT = 0
MAX_NAME_LEN = 24
SAVE_VERSION = 3
MAX_JOURNAL = 50
SICK_ENTER = 20
SICK_RECOVER = 40
UNWELL_THRESHOLD = 30
MAX_QUIRKS = 2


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


def _stable_seed(text: str) -> int:
    """Return a stable, run-to-run deterministic integer seed from text."""
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)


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


def _next_sick(sick: bool, health: int) -> bool:
    if sick:
        return health <= SICK_RECOVER
    return health < SICK_ENTER


def _coerce_journal(value: object) -> list[dict]:
    if not isinstance(value, list):
        return []
    entries = [entry for entry in value if isinstance(entry, dict)]
    return entries[-MAX_JOURNAL:]


def _coerce_notebook(value: object) -> dict:
    if not isinstance(value, dict):
        return {"counts": {}}
    counts = value.get("counts")
    if not isinstance(counts, dict):
        counts = {}
    clean: dict[str, dict] = {}
    for activity, entry in counts.items():
        if not isinstance(entry, dict):
            continue
        clean[str(activity)] = {
            "positive": _as_int(entry.get("positive"), 0),
            "negative": _as_int(entry.get("negative"), 0),
        }
    return {"counts": clean}


def _coerce_story(value: object) -> dict:
    if not isinstance(value, dict):
        return {"beat": 0, "flags": {}}
    beat = value.get("beat", 0)
    if not isinstance(beat, int):
        beat = 0
    flags = value.get("flags", {})
    if not isinstance(flags, dict):
        flags = {}
    return {"beat": beat, "flags": flags}


def _coerce_daily(value: object) -> dict:
    if not isinstance(value, dict):
        return {"date": None, "rounds": 0, "care_bond": 0, "care_xp": 0}
    return {
        "date": value.get("date"),
        "rounds": _as_int(value.get("rounds"), 0),
        "care_bond": _as_int(value.get("care_bond"), 0),
        "care_xp": _as_int(value.get("care_xp"), 0),
    }


def _coerce_sleep(value: object) -> dict:
    default = {"until": None, "started": None, "start_energy": None, "start_hunger": None}
    if not isinstance(value, dict):
        return default
    return {
        "until": value.get("until"),
        "started": value.get("started"),
        "start_energy": value.get("start_energy") if value.get("start_energy") is None else _as_int(value.get("start_energy"), 0),
        "start_hunger": value.get("start_hunger") if value.get("start_hunger") is None else _as_int(value.get("start_hunger"), 0),
    }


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
    xp: int = 0
    sick: bool = False
    journal: list[dict] = field(default_factory=list)
    created_at: datetime = field(default_factory=utcnow)
    last_updated: datetime = field(default_factory=utcnow)
    coins: int = 0
    bond: int = 0
    quirks: list[str] = field(default_factory=list)
    notebook: dict = field(default_factory=lambda: {"counts": {}})
    inventory: dict = field(default_factory=dict)
    keepsakes: list[str] = field(default_factory=list)
    story: dict = field(default_factory=lambda: {"beat": 0, "flags": {}})
    daily: dict = field(
        default_factory=lambda: {"date": None, "rounds": 0, "care_bond": 0, "care_xp": 0}
    )
    sleep: dict = field(default_factory=lambda: {"until": None, "started": None, "start_energy": None})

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
        self.journal = _coerce_journal(self.journal)
        self.quirks = [str(q) for q in (self.quirks or [])][:MAX_QUIRKS]
        self.notebook = _coerce_notebook(self.notebook)
        self.inventory = self.inventory if isinstance(self.inventory, dict) else {}
        self.keepsakes = [str(k) for k in (self.keepsakes or [])]
        self.story = _coerce_story(self.story)
        self.daily = _coerce_daily(self.daily)
        self.sleep = _coerce_sleep(self.sleep)

    def clamp(self) -> None:
        """Enforce the stat invariants."""
        self.hunger = min(content.MAX_STAT, max(MIN_STAT, int(self.hunger)))
        self.happiness = min(content.MAX_STAT, max(MIN_STAT, int(self.happiness)))
        self.energy = min(content.MAX_STAT, max(MIN_STAT, int(self.energy)))
        self.health = min(content.MAX_STAT, max(MIN_STAT, int(self.health)))
        self.interactions = max(0, int(self.interactions))
        self.sick = _next_sick(self.sick, self.health)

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

    @property
    def level(self) -> int:
        return content.level_for_xp(self.xp)

    @property
    def condition(self) -> str:
        if self.sick:
            return "sick"
        if self.health <= UNWELL_THRESHOLD:
            return "unwell"
        return "healthy"

    def age_days(self, now: datetime | None = None) -> float:
        moment = _as_utc(now) if now is not None else utcnow()
        return max(0.0, (moment - self.created_at).total_seconds() / 86400.0)

    def stage(self, now: datetime | None = None) -> str:
        return content.stage_for(self.level, self.age_days(now))

    def add_journal(self, kind: str, text: str, now: datetime | None = None) -> None:
        stamp = (_as_utc(now) if now is not None else utcnow()).isoformat()
        self.journal.append({"at": stamp, "kind": kind, "text": text})
        if len(self.journal) > MAX_JOURNAL:
            del self.journal[:-MAX_JOURNAL]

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
            "xp": self.xp,
            "sick": self.sick,
            "journal": self.journal,
            "created_at": self.created_at.isoformat(),
            "last_updated": self.last_updated.isoformat(),
            "coins": self.coins,
            "bond": self.bond,
            "quirks": self.quirks,
            "notebook": self.notebook,
            "inventory": self.inventory,
            "keepsakes": self.keepsakes,
            "story": self.story,
            "daily": self.daily,
            "sleep": self.sleep,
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

        version = _as_int(data.get("version"), 1)
        health_value = _as_int(data.get("health"), 100)
        if version < 2:
            sick = health_value < SICK_ENTER
        else:
            sick = bool(data.get("sick", False))
        xp = _as_int(data.get("xp"), 0)
        journal = _coerce_journal(data.get("journal"))

        now = utcnow()
        created_at = _as_datetime(data.get("created_at"), now)
        last_updated = _as_datetime(data.get("last_updated"), now)

        # v1/v2 saves have no quirks: assign lazily, seeded deterministically
        # from name + created_at + species so the result is stable across loads.
        if version < 3:
            quirks = content.assign_quirks(
                random.Random(_stable_seed(f"{name}|{created_at.isoformat()}|{species}")),
                MAX_QUIRKS,
            )
        else:
            quirks = data.get("quirks")
            if not isinstance(quirks, list):
                quirks = []
            quirks = [str(q) for q in quirks][:MAX_QUIRKS]

        coins = _as_int(data.get("coins"), 0)
        bond = _as_int(data.get("bond"), 0)
        notebook = _coerce_notebook(data.get("notebook"))
        inventory = data.get("inventory")
        if not isinstance(inventory, dict):
            inventory = {}
        keepsakes = data.get("keepsakes")
        if not isinstance(keepsakes, list):
            keepsakes = []
        keepsakes = [str(k) for k in keepsakes]
        story = _coerce_story(data.get("story"))
        daily = _coerce_daily(data.get("daily"))
        sleep = _coerce_sleep(data.get("sleep"))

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
            xp=xp,
            sick=sick,
            journal=journal,
            created_at=created_at,
            last_updated=last_updated,
            coins=coins,
            bond=bond,
            quirks=quirks,
            notebook=notebook,
            inventory=inventory,
            keepsakes=keepsakes,
            story=story,
            daily=daily,
            sleep=sleep,
        )
