# Specification

> Last updated: 2026-12-08

## Project Scope

Petaverse is a small, single-player, terminal-based virtual pet. A user adopts one pet,
names it, and keeps it alive by feeding, playing, and letting it sleep. The pet's state is
persisted to a local JSON file, so it survives closing the terminal.

**In scope (v1.1):** one active pet, four species, ten personalities, four stats plus
health, a derived mood, offline time simulation, 37 context-aware random events, persistent
saves, a reusable Python library, and a colour-aware `petaverse` command-line entry point
with shortcuts, help, rename, action feedback, and flavour-only watch scenes.

**Out of scope (deliberately):** multiplayer, online accounts, cloud sync, real-time
background processes, complex animation, artificial intelligence, and any third-party
runtime dependency.

**Content policy:** the package ships four original species and original personality
content. Automated tests guard the registry and scan for known franchise names, but
creative originality requires human review before release.

---

## Features

### Core gameplay
- **Adoption** — choose a species, a primary (and optional secondary) personality, and a name.
- **Feeding** — reduces hunger, small happiness gain; refused when the pet is already full.
- **Playing** — raises happiness, costs energy; refused when energy is too low.
- **Sleeping** — restores energy; refused or no-op when energy is already full.

### Systems
- **Mood** — derived from stats (Happy, Hungry, Sleepy, Bored, Sad); never stored.
- **Status screen** — hunger, happiness, energy, health, mood, and species-specific face.
- **Persistent save** — atomic JSON save in the OS user-data directory.
- **Offline simulation** — decay computed once at startup from elapsed time.
- **Random events** — 37 weighted events with optional stat eligibility, biased by
  personality flags and species hooks.
- **Species** — four original companions with distinct movement/flavour text and hooks.
- **Personality** — ten traits that modify actions/decay; primary full, secondary halved.

### Species (exactly four, all original)

| Key | Name | Tendencies | Distinctive behaviour hook(s) |
|-----|------|------------|-------------------------------|
| `cat` | Cat | independent, curious, mischievous | `aloof` (sometimes ignores), `curious_events` |
| `dog` | Dog | loyal, energetic, affectionate | `return_greeting`, `playful_events` |
| `parrot` | Parrot | social, curious, talkative | `mimic` (repeats words/sounds), `chatty_events` |
| `kitsune` | Kitsune | clever, playful, curious, mysterious | `trick` (tricks/illusions), `mysterious_events` |

Species are gameplay-neutral on stats. All mechanical variety comes from personality;
species contribute appearance, movement, and event bias only.

### Personalities (ten)

| Key | Label | Mechanical effect | Behaviour flag |
|-----|-------|-------------------|----------------|
| `playful` | Playful | play happiness +10 | asks to play more |
| `lazy` | Lazy | sleep energy +15; energy decay ×0.7 | sleeps more |
| `curious` | Curious | discovery events more likely; +5 happiness on discovery | explorer |
| `affectionate` | Affectionate | feed and play +5 happiness | seeks attention |
| `mischievous` | Mischievous | small random happiness swings | troublemaker |
| `shy` | Shy | early interactions give −5 happiness; warms up | slow warmup |
| `energetic` | Energetic | play energy cost −5; energy decay ×0.8 | loves activity |
| `foodie` | Foodie | hunger decay ×1.5; feed happiness +5 | food excitement |
| `loyal` | Loyal | happiness boost on return after absence | greets on return |
| `brave` | Brave | fewer negative events; confident flavour | confident |

> The numeric values above are the v1 starting balance and may be tuned in `content.py`
> without touching game logic.

---

## API / Interfaces

### Public library surface (`import petaverse`)

```python
from petaverse import (
    Pet, Mood, Species, Personality,
    ActionResult, feed, play, sleep,
    simulate, load_pet, save_pet, get_save_path,
)
```

`feed`, `play`, and `sleep` also accept an optional `now` datetime so time-dependent
behaviour can be tested deterministically; omit it for normal use.
`petaverse.__version__` is the single source of truth; `pyproject.toml` reads it dynamically.

A developer can use the pet with no CLI:

```python
from petaverse import Pet, feed, play

pet = Pet(name="Mochi", species="cat", primary="playful", secondary="curious")
print(pet.mood)
print(feed(pet).message)
pet = play(pet)
```

### CLI entry points

- Console script: `petaverse` → `petaverse.cli:main`
- Module form: `python -m petaverse`

### CLI menu (interactive)

```
[1] Feed     [2] Play     [3] Sleep
[4] Status   [5] Watch    [6] Exit
```

The menu also accepts shortcuts (`f`, `p`, `s`, `i`, `w`, `q`, `h`, `?`, `r`) and words
such as `feed` or `rename`. Successful actions show their stat deltas, while `watch` applies
one gameplay event and up to two cosmetic scene lines with no extra stat effects.

Optional flags:

| Flag | Purpose |
|------|---------|
| `--save-path PATH` | Override save file (mainly for testing) |
| `--no-color` | Disable ANSI colour |
| `--seed INT` | Seed RNG for reproducible events |
| `--reset` | Delete the current save after confirmation |

---

## Data Models

### `Pet` (in memory)

| Attribute | Type | Range / notes |
|-----------|------|---------------|
| `name` | `str` | 1–24 chars, non-empty after strip |
| `species` | `str` | key into `SPECIES` |
| `primary` | `str` | key into `PERSONALITIES` |
| `secondary` | `str \| None` | key into `PERSONALITIES`, ≠ primary |
| `hunger` | `int` | 0–100 (higher = hungrier) |
| `happiness` | `int` | 0–100 |
| `energy` | `int` | 0–100 |
| `health` | `int` | 0–100 |
| `interactions` | `int` | ≥ 0; drives Shy warm-up |
| `created_at` | `datetime` | UTC |
| `last_updated` | `datetime` | UTC; drives offline simulation |

Derived: `mood` property, `effect()` composed modifiers.

### `SpeciesProfile` (frozen dataclass, in `content.py`)

| Field | Type | Purpose |
|-------|------|---------|
| `key` | `str` | registry key |
| `label` | `str` | display name |
| `faces` | `dict[str, str]` | ASCII face keyed by mood value (`"happy"`, …) |
| `movements` | `tuple[str, ...]` | flavour lines |
| `hooks` | `frozenset[str]` | behaviour identifiers |
| `flavor` | `dict[str, tuple[str, ...]]` | contextual lines |

### `PersonalityProfile` (frozen dataclass, in `content.py`)

| Field | Type | Purpose |
|-------|------|---------|
| `key` | `str` | registry key |
| `label` | `str` | display name |
| `tagline` | `str` | one-line description |
| `action_mods` | `dict[str, int]` | additive action deltas |
| `decay_mults` | `dict[str, float]` | multiplicative decay per stat |
| `flags` | `frozenset[str]` | event/behaviour flags |

### Save file (`pet.json`, schema version 1)

```json
{
  "version": 1,
  "name": "Mochi",
  "species": "cat",
  "primary": "playful",
  "secondary": "curious",
  "hunger": 35,
  "happiness": 80,
  "energy": 65,
  "health": 100,
  "interactions": 12,
  "created_at": "2026-12-08T09:00:00+00:00",
  "last_updated": "2026-12-08T09:00:00+00:00"
}
```

Loading is **tolerant**: missing keys get defaults, unknown keys are ignored, out-of-range
stats are clamped, and unknown species/personality keys fall back to safe defaults.

---

## Configuration

| Mechanism | Default | Purpose |
|-----------|---------|---------|
| `PETAVERSE_SAVE_PATH` | OS data dir | Override the save file |
| `NO_COLOR` | unset | Disable ANSI colour |
| `--seed` | random | Reproducible event RNG |

Default save locations:

| OS | Path |
|----|------|
| Linux | `$XDG_DATA_HOME/petaverse/pet.json` or `~/.local/share/petaverse/pet.json` |
| macOS | `~/Library/Application Support/petaverse/pet.json` |
| Windows | `%APPDATA%\petaverse\pet.json` |

---

## Non-Functional Requirements

- **Dependencies:** zero runtime dependencies; `build`/`twine` are dev-only.
- **Python:** `>=3.10`.
- **Platforms:** Linux, macOS, Windows; UTF-8 file encoding everywhere.
- **Network:** none; no telemetry.
- **Robustness:** never crash on missing/corrupt save or invalid input; never destroy a
  corrupt save silently (back it up).
- **Determinism for tests:** `now` and RNG are injected into logic functions.
- **Terminal:** readable without colour or emoji support.

---

## Known Limitations (v1.1)

- One active pet per installation.
- No file locking — two simultaneous instances are last-write-wins.
- Time only advances at startup and on interaction; no live ticking while the menu is open.
- English-only text; ASCII faces only.
- No migration beyond schema `version` 1 yet (the field exists for the future).
