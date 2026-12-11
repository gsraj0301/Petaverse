# Specification

> Last updated: 2026-12-11

## Project Scope

Petaverse is a small, single-player, terminal-based virtual pet. A user adopts one pet,
names it, and keeps it alive by feeding, playing, and letting it sleep. The pet's state is
persisted to a local JSON file, so it survives closing the terminal.

**In scope (v1.3):** one active pet, four species, ten personalities, four stats plus
health, a derived mood, offline time simulation, 37 context-aware random events, persistent
saves, progression (XP/level/stage), sickness and recovery, a capped journal, a coin economy
and shop, a hidden-preference mini-game, bond and a notebook, timed sleep with early wake,
five linear story chapters, and a colour-aware `petaverse` command-line entry point.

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
- **Timed sleep** — sleep lasts until a real wake time; energy recovers and hunger drains at half rate; early wake costs happiness.
- **Resting** — recovers health and energy at a small hunger cost; refused when too hungry.

### Systems
- **Mood** — derived from stats (Happy, Hungry, Sleepy, Bored, Sad); never stored.
- **Status screen** — mood, level, stage, condition, species-specific face, hunger/happiness/energy/health bars, coins, bond, and any active sleep timer.
- **Persistent save** — atomic JSON save in the OS user-data directory.
- **Offline simulation** — decay computed once at startup from elapsed time.
- **Random events** — 37 weighted events with optional stat eligibility, biased by
  personality flags and species hooks.
- **Progression** — experience, a derived level, and a derived life stage (baby → elder);
  stage needs both level and a minimum age, so care drives growth.
- **Stakes** — sickness (health < 20) is a stored latch with hysteresis (recover > 40);
  the `rest` action restores health; neglect is recoverable, never fatal.
- **Memory** — a capped journal records absences, illness, and recovery; a "while you
  were away" recap shows at startup.
- **Economy** — coins from care, levels, mini-game rounds, and story chapters; a data-driven
  shop with consumables, toys, a bed, and cosmetics.
- **Mini-game** — three offered activities per round; a hidden, state-bent preference
  ranking maps the choice to loved/liked/meh/disliked. Full payout for the first eight
  rounds per UTC day, then half. Hints tighten as bond grows.
- **Bond and notebook** — bond rises with play and care (daily care cap) and unlocks hints;
  the notebook records confirmed likes/dislikes after repeated nature-driven results.
- **Timed sleep** — duration scales with missing energy; hunger drains at half rate and
  energy recovers by an absolute wake time. Early wake gives partial energy and costs
  happiness.
- **Story** — five linear, state-triggered chapters with species-specific text; chapter
  rewards coins and a keepsake. Tone can change with neglect but chapters never lock.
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

> The numeric values above are starting balances tuned with the 30-day sweep; tune them
> in `content.py` without touching game logic.

---

## API / Interfaces

### Public library surface (`import petaverse`)

```python
from petaverse import (
    Pet, Mood, Species, Personality,
    ActionResult, feed, play, rest, sleep, wake,
    simulate, load_pet, save_pet, get_save_path,
    award_coins, can_afford, owns, buy, use_item,
    can_play, offer, resolve, rank_activities, hint_for,
    due_beat, advance, mark_read,
)
```

`feed`, `play`, `rest`, `sleep`, and `wake` also accept an optional `now` datetime so
time-dependent behaviour can be tested deterministically; omit it for normal use.
Mini-game functions accept injected `now`/`rng`; story `advance` accepts both.
`petaverse.__version__` is the single source of truth; `pyproject.toml` reads it dynamically.

A developer can use the pet with no CLI:

```python
from petaverse import Pet, feed, play

pet = Pet(name="Mochi", species="cat", primary="playful", secondary="curious")
print(pet.mood)
print(feed(pet).message)
result = play(pet)
print(result.message)
```

### CLI entry points

- Console script: `petaverse` → `petaverse.cli:main`
- Module form: `python -m petaverse`

### CLI menu (interactive)

```
[1] Feed     [2] Play     [3] Sleep    [4] Status
[5] Watch    [6] Exit     [7] Rest     [8] Game
[9] Shop     [v] Bag      [n] Notebook [k] Wake
```

The menu also accepts shortcuts (`f`, `p`, `s`, `i`, `w`, `q`, `t`, `g`, `b`, `v`, `n`, `k`,
`h`, `?`, `r`) and words such as `feed` or `rename`. Successful actions show their stat
deltas, `watch` applies one gameplay event plus up to two cosmetic lines, `game` runs a
mini-game round, and the shop/bag/notebook/wake screens are thin presentation only.

Optional flags:

| Flag | Purpose |
|------|---------|
| `--save-path PATH` | Override save file (mainly for testing) |
| `--no-color` | Disable ANSI colour |
| `--seed INT` | Seed RNG for reproducible events |
| `--reset` | Delete the current save immediately |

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
| `xp` | `int` | ≥ 0; experience earned from care |
| `sick` | `bool` | stored latch; true while unwell (hysteresis) |
| `journal` | `list[dict]` | capped at 50; absence/illness/recovery log |
| `created_at` | `datetime` | UTC |
| `last_updated` | `datetime` | UTC; drives offline simulation |
| `coins` | `int` | ≥ 0; spendable currency |
| `bond` | `int` | 0–100; rises with play/care, unlocks hints |
| `quirks` | `list[str]` | up to 2 stored preference quirks |
| `notebook` | `dict` | per-activity positive/negative counts |
| `inventory` | `dict` | item id → count |
| `keepsakes` | `list[str]` | story chapter rewards |
| `story` | `dict` | `{beat, flags}` progress |
| `daily` | `dict` | UTC date, rounds, care bond, care XP |
| `sleep` | `dict` | `until`, `started`, start energy/hunger |

Derived: `mood`, `level` (from xp), `stage` (from level + age), `condition`
(from sick + health), `effect()` composed modifiers, mini-game ranking, hint band.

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

### Save file (`pet.json`, schema version 3)

```json
{
  "version": 3,
  "name": "Mochi",
  "species": "cat",
  "primary": "playful",
  "secondary": "curious",
  "hunger": 35,
  "happiness": 80,
  "energy": 65,
  "health": 100,
  "interactions": 12,
  "xp": 0,
  "sick": false,
  "journal": [],
  "created_at": "2026-12-08T09:00:00+00:00",
  "last_updated": "2026-12-08T09:00:00+00:00",
  "coins": 0,
  "bond": 0,
  "quirks": [],
  "notebook": {"counts": {}},
  "inventory": {},
  "keepsakes": [],
  "story": {"beat": 0, "flags": {}},
  "daily": {"date": null, "rounds": 0, "care_bond": 0, "care_xp": 0},
  "sleep": {"until": null, "started": null, "start_energy": null, "start_hunger": null}
}
```

Loading is **tolerant**: v1 saves migrate through v2 to v3 (missing keys get defaults and
v1/v2 pets get deterministic quirks), unknown keys are ignored, out-of-range stats are
clamped, and unknown species/personality keys fall back to safe defaults. Corrupt saves are
backed up, never deleted.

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

## Terminal Design (v1.4)

- **Cozy minimal ASCII** — box rules, centred section headers, and padded cards; nothing
  wider than 92 columns, nothing narrower than 60.
- **Palette** — section accents in cyan, positive green, warning yellow, danger red, bold
  titles, dim hints; fully optional via `--no-color` / `NO_COLOR`.
- **Species portraits** — multi-line ASCII art per species with mood variants, plus the
  single-line face fallback.
- **Width-aware** — layouts adapt to terminal width; a deterministic 80-column fallback is
  used when no terminal is present.
- **Accessibility** — every screen is legible without colour; no emoji or Unicode
  box-drawing.

## Known Limitations (v1.3)

- One active pet per installation.
- No file locking — two simultaneous instances are last-write-wins.
- Awake time only advances at startup and on interaction; an active sleep advances on each
  menu loop via `refresh_sleep`.
- English-only text; ASCII faces only.
- Story content is species-specific placeholder prose; expanding it is a content task.
- Balance numbers are tuned against a deterministic 30-day sweep, not live playtesting.
