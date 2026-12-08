# Architecture

> Last updated: 2026-12-08

## Overview

**Petaverse** is a terminal-based virtual-pet game distributed as a zero-runtime-dependency Python package.
It has exactly two consumers:

1. **End users** — install it and run the `petaverse` command.
2. **Developers** — `import petaverse` and use the pet model inside their own program.

Both consumers use the *same* game logic. The terminal interface is a thin presentation
layer on top of a reusable library, so the pet can be created, fed, and inspected without
ever opening a menu.

Version 1.1 ships exactly four original companion species (Cat, Dog, Parrot, Kitsune),
ten personality traits, 37 context-aware events, persistent JSON saves, offline time
simulation, and a colour-aware CLI with shortcuts, rename, action feedback, and
flavour-only watch scenes.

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
    cli --> storage
    main --> cli

    actions --> pet
    actions --> content
    sim --> pet
    sim --> content
    events --> pet
    events --> content

    pet --> content
    storage --> pet
    storage --> content

    storage --> DISK
```

**The one hard rule:** game logic (`pet`, `actions`, `simulation`, `events`) must **never**
import `cli` or `storage`. That is what makes the package a library rather than a game that
happens to have importable files.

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
  `SPECIES` and `PERSONALITIES` dicts, mood faces, movement/ flavour text, species behaviour
  hooks, and the `compose(primary, secondary)` function.
- **Depends on:** stdlib only.
- **Why it exists:** adding a species or personality becomes a *data edit in one file*,
  not a code change spread across five modules.

### `actions.py`
- **Purpose:** the player actions and their balancing rules.
- **Contains:** `feed(pet)`, `play(pet)`, `sleep(pet)`, and the `ActionResult` dataclass.
  Reads composed modifiers from `pet.effect()`.
- **Depends on:** `pet`, `content`.

### `simulation.py`
- **Purpose:** time-based changes that happen while the app is closed.
- **Contains:** `simulate(pet, now)` — a deterministic function that mutates the pet based
  on elapsed time and returns a `SimulationResult` summary. `now` is injected so tests are
  deterministic.
- **Depends on:** `pet`, `content`.

### `events.py`
- **Purpose:** random events and species-specific behaviour hooks.
- **Contains:** the weighted 37-event table with optional `min_stats` / `max_stats`
  eligibility, `pick_event(pet, rng)` (injected RNG), and the four v1 species behaviour
  hooks: `aloof`, `return_greeting`, `mimic`, `trick`.
- **Depends on:** `pet`, `content`.

### `storage.py`
- **Purpose:** persist the pet to disk and recover safely.
- **Contains:** `get_save_path()`, `save_pet(pet)`, `load_pet()`, atomic writes via a
  temp file + `os.replace`, and corrupt-file backup/recovery.
- **Depends on:** `pet`, `content`.

### `cli.py`
- **Purpose:** the interactive terminal experience and orchestration.
- **Contains:** `main()`, the menu loop, ASCII rendering, status screen, input parsing and
  shortcuts, colour handling, rename, action feedback, random-event presentation, and
  flavour-only watch scenes. Cosmetic randomness uses a separate RNG stream.
- **Depends on:** everything above. It contains **no game rules** — only presentation and
  orchestration.

### `__main__.py`
- **Purpose:** allows `python -m petaverse` to run the CLI.

### `__init__.py`
- **Purpose:** the public library surface and `__version__`. Exports `Pet`, `Mood`,
  `Personality`, `Species`, `ActionResult`, `feed`, `play`, `sleep`, `simulate`,
  `load_pet`, `save_pet`, `get_save_path`.

---

## Data Flow

### Startup
1. `load_pet()` reads `<user-data-dir>/petaverse/pet.json`.
2. Missing file → begin adoption. Corrupt file → back it up, begin adoption.
3. `simulate(pet, now)` applies offline decay.
4. Save the updated pet.
5. `cli` renders the main screen.

### Player action
1. CLI reads and validates a menu choice.
2. CLI calls a library function, e.g. `actions.feed(pet)`.
3. The action reads the pet's composed modifiers, applies deltas, clamps stats, updates
   `interactions` and `last_updated`, and returns an `ActionResult`.
4. CLI may draw from `events.pick_event(pet, rng)` and render the result.
5. `save_pet(pet)` persists immediately.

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
│       ├── content.py       # species + personality registries, compose()
│       ├── actions.py       # feed / play / sleep, ActionResult
│       ├── simulation.py    # offline decay, simulate(pet, now)
│       ├── events.py        # random events, species hooks
│       ├── storage.py       # save/load, paths, atomic write, recovery
│       └── cli.py           # terminal interface, main()
├── tests/
│   ├── test_pet.py
│   ├── test_content.py
│   ├── test_actions.py
│   ├── test_simulation.py
│   ├── test_events.py
│   ├── test_storage.py
│   ├── test_cli.py
│   ├── test_architecture.py
│   └── test_public_api.py
├── ARCHITECTURE.md
├── SPEC.md
├── PHASES.md
├── MEMORY.md
├── README.md
├── LICENSE
├── pyproject.toml
└── .gitignore
```
