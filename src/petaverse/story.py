"""Story machinery: linear, state-triggered beats with deterministic variants."""

from __future__ import annotations

from datetime import timezone

from . import content, economy
from .pet import Pet, utcnow


def _as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


_STAGE_RANK = {"baby": 0, "child": 1, "adult": 2, "elder": 3}


def due_beat(pet, now=None):
    """Return the next beat index (1..5) that is due, or ``None``."""
    now = _as_utc(now) if now is not None else utcnow()
    story = pet.story or {}
    if not isinstance(story, dict):
        story = {"beat": 0, "flags": {}}
    beat = int(story.get("beat", 0))

    if beat >= 5:
        return None

    level = pet.level
    stage = pet.stage(now)
    stage_idx = _STAGE_RANK.get(stage, 0)
    bond = int(getattr(pet, "bond", 0))
    age = pet.age_days(now)

    if beat == 0:
        return 1
    if beat == 1:
        return 2 if level >= 3 else None
    if beat == 2:
        return 3 if level >= 6 and stage_idx >= 1 else None
    if beat == 3:
        return 4 if level >= 10 and stage_idx >= 2 and bond >= 60 and age >= 7 else None
    if beat == 4:
        flags = story.get("flags", {})
        if isinstance(flags, dict) and flags.get("beat_4_read"):
            return 5
        return None
    return None


def advance(pet, now=None, rng=None):
    """Advance the story by one beat if one is due.

    Returns the formatted story line (ready for display), or ``None`` if no
    beat is due.
    """
    now = _as_utc(now) if now is not None else utcnow()
    beat = due_beat(pet, now)
    if beat is None:
        return None

    story = pet.story or {}
    if not isinstance(story, dict):
        story = {"beat": 0, "flags": {}}
    story["beat"] = beat
    flags = story.get("flags", {})
    if not isinstance(flags, dict):
        flags = {}
    story["flags"] = flags
    pet.story = story

    economy.award_coins(pet, content.STORY_CHAPTER_COINS)

    keepsake = f"keepsake_{beat}"
    pet.keepsakes = list(getattr(pet, "keepsakes", [])) + [keepsake]

    species = pet.species
    tone = "neglect" if pet.condition != "healthy" else "normal"
    line = content.story_beat_text(beat, species, tone).format(name=pet.name)

    pet.add_journal("story", f"[Chapter {beat}] {line}", now)

    return line


def mark_read(pet, beat):
    """Mark a beat as having been read by the player (enables epilogue)."""
    story = pet.story or {}
    if not isinstance(story, dict):
        story = {"beat": 0, "flags": {}}
    flags = story.get("flags", {})
    if not isinstance(flags, dict):
        flags = {}
    flags[f"beat_{int(beat)}_read"] = True
    story["flags"] = flags
    pet.story = story