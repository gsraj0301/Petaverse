# Architecture

> Last updated: 2026-12-11

## Overview

**Petaverse** is a terminal-based virtual-pet game distributed as a zero-runtime-dependency Python package.
It has exactly two consumers:

1. **End users** — install it and run the `petaverse` command.
2. **Developers** — `import petaverse` and use the pet model inside their own program.

Both consumers use the *same* game logic. The terminal interface is a thin presentation
layer on top of a reusable library, so the pet can be created, fed, and inspected without
ever opening a menu.

Version 1.3 ships exactly four original companion species (Cat, Dog, Parrot, Kitsune),
ten personality traits, 37 context-aware events, experience/levels/stages, sickness and
recovery, a capped journal, a coin economy with a shop, a hidden-preference mini-game,
bond and a notebook, timed sleep with early wake, linear story chapters, persistent JSON
saves, offline time simulation, and a colour-aware CLI.

---

## System Architecture

Four layers, with dependencies pointing **downward only**:

```mermaid
flowchart TD
    subgraph CLI["CLI layer"]
        cli["cli.py"]
        main["__main__.py"]
    end

    subgraph LOGIC["Game logic layer"]
        pet["pet.py"]
        actions["actions.py"]
        sim["simulation.py"]
        events["events.py"]
        progression["progression.py"]
        economy["economy.py"]
        minigame["minigame.py"]
        story["story.py"]
    end

    subgraph CONTENT["Content (data) layer"]
        content["content.py"]
    end

    subgraph PERSIST["Persistence layer"]
        storage["storage.py"]
    end

    DISK[("pet.json<br/>user-data directory")]

    cli --> pet
    cli --> actions
    cli --> sim
    cli --> events
    cli --> progression
    cli --> economy
    cli --> minigame
    cli --> story
    cli --> storage
    main --> cli

    actions --> pet
    actions --> content
    actions --> progression
    actions --> economy
    actions --> minigame
    sim --> pet
    sim --> content
    events --> pet
    events --> content
    events --> progression
    minigame --> pet
    minigame --> content
    minigame --> economy
    minigame --> progression
    story --> pet
    story --> content
    story --> economy
    progression --> content
    economy --> content

    pet --> content
    storage --> pet
    storage --> content

    storage --> DISK
```

**The one hard rule:** game logic (`pet`, `actions`, `simulation`, `events`,
`progression`, `economy`, `minigame`, `story`) must **never** import `cli` or `storage`.
That is what makes the package a library rather than a game that happens to have importable
files.

---

## Module Breakdown

### `pet.py`
- **Purpose:** the `Pet` data model and its invariants.
- **Contains:** `Pet` dataclass/class, `Mood` enum, stat clamping, derived `mood`
  property, `to_dict()` / `from_dict()` serialization boundary, and `effect()` which returns
  the *composed* modifiers for this pet (delegating to `content.compose`).
- **Depends on:** `content` (for registry lookups when composing effects).

### `content.py`
- **Purpose:** all static game content as data — the species and personality registries.
- **Contains:** `SpeciesProfile` and `PersonalityProfile` frozen dataclasses, the
  `SPECIES` and `PERSONALITIES` dicts, mood faces, movement/flavour text, species behaviour
  hooks, multi-line species portraits, `compose(primary, secondary)`, activity-ranking
  tables, the `ITEMS` shop registry, all balance constants, and story beat text.
- **Depends on:** stdlib only.
- **Why it exists:** adding a species or personality becomes a *data edit in one file*,
  not a code change spread across five modules.

### `actions.py`
- **Purpose:** the player actions and their balancing rules.
- **Contains:** `feed(pet)`, `play(pet)`, `sleep(pet)`, `wake(pet)`, `rest(pet)`,
  `refresh_sleep(pet)`, `is_asleep(pet)`, `sleep_remaining_minutes(pet)`, and the
  `ActionResult` dataclass. Handles the timed-sleep model and the per-day care XP/bond
  caps. Reads composed modifiers from `pet.effect()`.
- **Depends on:** `pet`, `content`, `economy`, `progression`, `minigame`.

### `simulation.py`
- **Purpose:** time-based changes that happen while the app is closed.
- **Contains:** `simulate(pet, now)` — a deterministic function that splits elapsed time
  into awake and asleep segments, applies decay/recovery, and returns a `SimulationResult`
  summary. `now` is injected so tests are deterministic.
- **Depends on:** `pet`, `content`.

### `events.py`
- **Purpose:** random events and species-specific behaviour hooks.
- **Contains:** the weighted 37-event table with optional `min_stats` / `max_stats`
  eligibility, `pick_event(pet, rng)` (injected RNG), and the four v1 species behaviour
  hooks: `aloof`, `return_greeting`, `mimic`, `trick`.
- **Depends on:** `pet`, `content`.

### `progression.py`
- **Purpose:** experience, level, and stage progression.
- **Contains:** `award_xp(pet, amount)` plus the pure `level_for_xp` and `stage_for`
  helpers (kept in `content.py` alongside `compose`).
- **Depends on:** `content` only (mutates `pet` by attribute; imports neither `pet`,
  `cli`, nor `storage`).

### `progression.py`
- **Purpose:** experience, level, and stage progression.
- **Contains:** `award_xp(pet, amount)` plus the pure `level_for_xp` and `stage_for`
  helpers (kept in `content.py` alongside `compose`). Level-ups also award coins.
- **Depends on:** `content` only (mutates `pet` by attribute; imports neither `pet`,
  `cli`, nor `storage`).

### `economy.py`
- **Purpose:** the coin economy and item shop.
- **Contains:** `award_coins`, `can_afford`, `owns`, `buy`, `use_item`, and the
  `EconomyResult` dataclass. Items live in `content.ITEMS`; permanent effects are read by
  actions/minigame.
- **Depends on:** `content` only (uses the pet by duck typing).

### `minigame.py`
- **Purpose:** the "pick the activity" hidden-preference game.
- **Contains:** `rank_activities`, `nature_rank`, `offer`, `hint_for`, `can_play`, and
  `resolve` returning a `RoundResult`. Handles gates, daily round counting and half payout,
  toy bonuses, notebook counting, and the shy ambiguous quirk.
- **Depends on:** `pet`, `content`, `economy`, `progression`.

### `story.py`
- **Purpose:** linear, state-triggered story chapters.
- **Contains:** `due_beat(pet)`, `advance(pet, now, rng)` (journal entry, chapter coins,
  keepsake), and `mark_read(pet, beat)`. Triggered by state, never by luck.
- **Depends on:** `pet`, `content`, `economy`.

### `storage.py`
- **Purpose:** persist the pet to disk and recover safely.
- **Contains:** `get_save_path()`, `save_pet(pet)`, `load_pet()`, atomic writes via a
  temp file + `os.replace`, and corrupt-file backup/recovery.
- **Depends on:** `pet`, `content`.

### `cli.py`
- **Purpose:** the interactive terminal experience and orchestration.
- **Contains:** `main()`, the menu loop, cozy ASCII status cards, input parsing and
  shortcuts, colour handling, rename, action feedback, random-event presentation,
  flavour-only watch scenes, shop, inventory, notebook, mini-game round screen, sleep/wake
  status, and story chapter display. `theme.py` holds the palette, terminal-width clamping,
  and ASCII box/layout helpers; cosmetic randomness uses a separate RNG stream.
- **Depends on:** everything above. It contains **no game rules** — only presentation and
  orchestration.

### `__main__.py`
- **Purpose:** allows `python -m petaverse` to run the CLI.

### `__init__.py`
- **Purpose:** the public library surface and `__version__`. Exports `Pet`, `Mood`,
  `Personality`, `Species`, `ActionResult`, `feed`, `play`, `sleep`, `wake`, `simulate`,
  `load_pet`, `save_pet`, `get_save_path`, the economy/minigame/story public functions, and
  the module handles `content`, `economy`, `minigame`, and `story`.

---

## Data Flow

### Startup
1. `load_pet()` reads `<user-data-dir>/petaverse/pet.json`.
2. Missing file → begin adoption. Corrupt file → back it up, begin adoption.
3. `simulate(pet, now)` applies offline decay and resolves any completed sleep.
4. A due story beat is advanced and displayed; the "while you were away" recap is shown.
5. Save the updated pet.
6. `cli` renders the main screen.

### Player action
1. CLI reads and validates a menu choice.
2. CLI calls a library function, e.g. `actions.feed(pet)`.
3. The action reads the pet's composed modifiers, applies deltas, clamps stats, updates
   `interactions` and `last_updated`, and returns an `ActionResult`.
4. CLI may draw from `events.pick_event(pet, rng)` and render the result.
5. `save_pet(pet)` persists immediately.

### Mini-game round
1. CLI checks `minigame.can_play(pet, now)` and renders a bond-band hint.
2. CLI draws three activities with `minigame.offer(pet, rng)`.
3. The player picks one; `minigame.resolve` ranks it and applies outcome deltas, coins, XP,
   bond, and notebook counting.
4. `save_pet(pet)` persists immediately.

### Shop and inventory
1. CLI renders items from `content.ITEMS`; purchases go through `economy.buy`.
2. Consumables are used through `economy.use_item`; permanent/cosmetic items are passive.
3. `save_pet(pet)` persists immediately.

### Sleep and story
1. `actions.sleep` stores `until/started/start_energy/start_hunger`; the CLI shows remaining
   time and offers early `wake`.
2. `simulation.simulate` and `refresh_sleep` resolve sleep absolutely from the window.
3. `story.advance` writes a chapter to the journal, awards coins and a keepsake, and is
   triggered by level/stage/bond/age, never by luck.

### Watch
1. CLI draws exactly one gameplay event with `events.pick_event(pet, rng)` and applies it.
2. CLI draws up to two cosmetic scene lines from a separate flavour RNG.
3. Cosmetic lines never mutate stats or consume the gameplay RNG.
4. `save_pet(pet)` persists immediately.

### Exit
1. Save the pet.
2. Exit cleanly (also on `Ctrl+C` / `Ctrl+D`).

---

## Species, Personality, and Behaviour

Three concepts are deliberately kept separate:

| Concept | Controls | Lives in |
|---------|----------|----------|
| **Species** | appearance, mood faces, movement text, distinctive behaviour hooks | `content.SPECIES` |
| **Personality** | stat modifiers (action gains, decay multipliers) and behaviour flags | `content.PERSONALITIES` |
| **Behaviour** | the runtime effect of combining the two | `actions`, `simulation`, `events` |

A pet stores a `species` key, a `primary` personality key, and an optional `secondary`
key. The engine **composes** them at runtime; there are no `PlayfulCat` classes.

### v1 species and their behaviour hooks

| Species | Movement flavour | Behaviour hook(s) | Gameplay shape |
|---------|------------------|-------------------|----------------|
| **Cat** | walking, stretching, curling up, tail swishing, sleeping | `aloof`, `curious_events` | may ignore the player; drawn to discovery events |
| **Dog** | running, jumping, sitting, tail wagging | `return_greeting`, `playful_events` | excited on return; enjoys play |
| **Parrot** | hopping, flying, wing flapping, head tilting | `mimic`, `chatty_events` | repeats phrases/sounds; social events |
| **Kitsune** | graceful walking, jumping, tail swishing, playful spinning | `trick`, `mysterious_events` | performs little tricks/illusions; curious/mysterious events |

Species hooks are **identifiers** (strings) resolved in `events.py`, not callables baked
into data. This keeps `content.py` pure and easy to test, and lets new hooks be added
without rewriting the registry.

**Species are gameplay-neutral on raw stats.** They differ through movement, faces, and
event biases — not through hidden stat bonuses. This keeps balancing at 10 traits instead
of 4×10 combinations, while still making each companion feel different.

**Content originality.** Tests assert the packaged registry contains exactly Cat, Dog,
Parrot, and Kitsune and that known franchise names do not appear in the content source.
Those checks are automated, but they cannot prove creative originality — a human must review
descriptions, faces, flavour text, and any future assets before a public release.

### Personality composition

- `action_mods`: primary at 100%, secondary at 50%, summed.
- `decay_mults`: multiplied, with the secondary softened toward 1.0.
- `flags`: union; the secondary contributes only passive flags.
- The result is capped so stacked traits cannot break the game.

---

## Key Design Decisions

| Decision | Why | Alternatives considered |
|----------|-----|-------------------------|
| Four downward-only layers | Library reusable without the CLI; logic unit-testable | One `main.py` (rejected: untestable, unreusable) |
| Data-driven `content.py` | Add species/personality by editing one table | Per-combination subclasses (rejected: explosion) |
| Species = flavour + event hooks, personality = stat modifiers | Meaningful variety without combinatorial balancing | Species stat bonuses (rejected for v1) |
| Derived `mood` (not stored) | Cannot drift out of sync with stats | Stored mood (rejected: inconsistent) |
| Daily caps on rounds, care XP, and care bond | Prevents farming while keeping actions simple | Per-action cooldowns (rejected: fiddly) |
| Hidden preference ranking is derived, quirks are stored | State bends preferences without storing derived data | Stored ranking (rejected: drifts) |
| Timed sleep from an absolute `until` | Offline and in-session sleep share one model | Instant energy sleep (rejected: no stakes) |
| Story gated by state, variants by RNG | Chapters always progress; flavour stays fresh | Luck-based chapters (rejected: unfair) |
| `tools/balance.py` excluded from the wheel | Balance sweeps stay dev-only | Ship the harness (rejected: bloat) |
| Deterministic `simulate(pet, now)` | Deterministic tests, no sleeping | Reading system clock inside (rejected: flaky) |
| Injected `random.Random` | Seeded, reproducible event tests | Module-global `random` (rejected: untestable) |
| Atomic save (temp + `os.replace`) | Survives crashes mid-write | Direct write (rejected: corruption risk) |
| Corrupt save backed up, not deleted | Never silently destroy user data | Overwrite (rejected: data loss) |
| Zero runtime dependencies | Fast install, no conflicts, teaches stdlib | Rich/Click/platformdirs (deferred) |
| Original-only companions | Avoids IP issues on PyPI | Fan characters (rejected for public release) |
| Version single-sourced in `__init__.__version__` | Pyproject reads it dynamically; can't drift | Duplicated version in pyproject (rejected: drift) |

---

## External Integrations

None. The package performs no network calls, requires no accounts, and stores everything in
a single local JSON file. Publishing uses PyPI/TestPyPI only at release time (build/twine,
development-only tooling).

---

## Directory Structure

```
petaverse/
├── src/
│   └── petaverse/
│       ├── __init__.py      # public API + __version__
│       ├── __main__.py      # python -m petaverse
│       ├── pet.py           # Pet model, Mood, invariants
│       ├── content.py       # registries, compose(), constants, items, story text
│       ├── actions.py       # feed / play / rest / sleep / wake, ActionResult
│       ├── simulation.py    # offline + asleep decay, simulate(pet, now)
│       ├── events.py        # random events, species hooks
│       ├── progression.py   # award_xp, level/stage helpers
│       ├── economy.py       # coins, shop, item use
│       ├── minigame.py      # activity ranking, offer, hint, resolve
│       ├── story.py         # due_beat, advance, mark_read
│       ├── storage.py       # save/load, paths, atomic write, recovery
│       └── cli.py           # terminal interface, main()
│       └── theme.py         # colour palette, width, ASCII layout helpers
├── tests/
│   ├── test_pet.py
│   ├── test_content.py
│   ├── test_actions.py
│   ├── test_simulation.py
│   ├── test_events.py
│   ├── test_storage.py
│   ├── test_cli.py
│   ├── test_progression.py
│   ├── test_stakes.py
│   ├── test_economy.py
│   ├── test_minigame.py
│   ├── test_sleep.py
│   ├── test_bond.py
│   ├── test_story.py
│   ├── test_architecture.py
│   └── test_public_api.py
│   ├── test_ui.py
├── tools/
│   └── balance.py           # dev-only 30-day balance sweep (not shipped)
├── ARCHITECTURE.md
├── SPEC.md
├── PHASES.md
├── MEMORY.md
├── README.md
├── LICENSE
├── pyproject.toml
└── .gitignore
```
