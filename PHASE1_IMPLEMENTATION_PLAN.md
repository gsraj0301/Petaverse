# Phase 1 Implementation Plan — "Alive"

> Handoff spec for an implementing model. Follow it top to bottom. Do not skip Step 0.
> Last updated: 2026-12-10

## 0. How to use this document

This is a build order, not a suggestion list. Implement each step, run the full test suite,
and only move on when the step's acceptance criteria pass. Steps are ordered on purpose:
Step 0 establishes the save format that every later step depends on.

- Baseline (verified): **154 tests pass** on Python 3.12.3 with
  `PYTHONPATH=src python3 -m unittest discover -s tests -q`.
- Runtime stays **zero-dependency** and **Python >= 3.10**.
- Tests use the stdlib `unittest` module only.

If something here conflicts with the existing code, prefer the existing architecture rule
(section 3) and record the conflict in your final report.

---

## 1. Scope

**In scope (Phase 1):**
1. Save schema v2 + v1→v2 migration (first, standalone, tested).
2. Progression: `xp`, derived `level`, derived `stage` (level-driven, age-gated).
3. Stakes: stored `sick` bit with hysteresis, derived `condition`, a `rest` recovery action.
4. Memory: a capped `journal` written inside `simulate`, deterministic "while you were away" recap.
5. Wiring, public API, docs, version bump.

**Out of scope (do NOT build in this phase):**
- Economy, coins, inventory, shop, items.
- Mini-games.
- Multiple pets, death/permadeath, "run away".
- Any TUI/GUI rewrite or new runtime dependency.
- Network, telemetry, cloud.

**Product rules locked for this phase:**
- Neglect is **recoverable, never fatal**. Health floors at 0; the pet can always recover.
- Stage is driven by **care (xp via level)**; age is only a **minimum gate**.
- Mood stays fully derived. `level`, `stage`, `condition` are derived. Only `sick` is stored
  (hysteresis needs one bit of state) — this is a deliberate, documented exception.

---

## 2. Repository map (current facts)

```
src/petaverse/
  __init__.py     public API + __version__ ("1.1.0")
  __main__.py     python -m petaverse -> cli.main
  pet.py          Pet model, Mood, clamp, to_dict/from_dict, SAVE_VERSION=1
  content.py      SPECIES / PERSONALITIES registries, compose(), STATS
  actions.py      feed / play / sleep, ActionResult
  simulation.py   simulate(pet, now) offline decay, SimulationResult
  events.py       EVENTS table, pick_event, apply_event, greeting_on_return
  storage.py      get_save_path / save_pet / load_pet, atomic write, corrupt backup
  cli.py          Renderer, menu loop, rendering, main()
tests/            one file per module + test_architecture.py, test_public_api.py, test_packaging.py
```

Existing conventions to preserve:
- `from __future__ import annotations` at the top of every module.
- Frozen dataclasses for content profiles; plain dataclass for `Pet`.
- UTF-8 everywhere.
- No code comments unless needed (do not add decorative comments).
- Logic functions take injected `now: datetime | None` and `rng: random.Random` so tests are
  deterministic. Never read the system clock inside testable logic without the injection seam.

---

## 3. Non-negotiable architecture rules

Four downward-only layers: **CLI → logic → content**, and **persistence → pet/content**.

- Game-logic modules (`pet`, `actions`, `simulation`, `events`, and the new `progression`)
  **must never import `cli` or `storage`.**
- `content.py` imports **stdlib only** and defines **no** package imports.
- The CLI contains **no game rules**, only I/O, rendering, and orchestration.
- Derived state (`mood`, `level`, `stage`, `condition`) is computed, never stored.
- Every stat mutation ends with `clamp()`.
- Persist immediately after every action and on exit.

`tests/test_architecture.py` enforces this with a hard-coded allowlist. You will update it
(see Step 4) when you add `progression`.

---

## 4. Environment & commands

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
PYTHONPATH=src python3 -m unittest discover -s tests -q
```

Manual smoke test (writes to a temp save, safe):

```bash
PYTHONPATH=src python3 -m petaverse --save-path /tmp/petaverse-smoke.json --no-color
```

Definition of a green run: `Ran 154 tests ... OK` grows to include your new tests, and
`FAILED`/`ERROR` counts are zero.

---

## 5. Data model changes (save schema v2)

Add to `Pet` (in `src/petaverse/pet.py`):

| Field | Type | Default | Stored? | Notes |
|-------|------|---------|---------|-------|
| `xp` | `int` | `0` | yes | progress; `int`, clamp to `>= 0` |
| `sick` | `bool` | `False` | yes | hysteresis latch; the one stored derived-ish bit |
| `journal` | `list[dict]` | `[]` | yes | capped at `MAX_JOURNAL = 50`, newest kept |

Derived (properties/methods, not stored):

| Name | Kind | Depends on | Deterministic? |
|------|------|-----------|----------------|
| `level` | `@property -> int` | `xp` | yes |
| `age_days(now=None)` | `method -> float` | `created_at`, `now` | yes when `now` injected |
| `stage(now=None)` | `method -> str` | `level`, `age_days(now)` | yes when `now` injected |
| `condition` | `@property -> str` | `sick`, `health` | yes |

Keep `mood` exactly as it is. Do not add a `Sick` mood.

### Constants

In `pet.py`:

```python
SAVE_VERSION = 2
MAX_JOURNAL = 50
SICK_ENTER = 20
SICK_RECOVER = 40
UNWELL_THRESHOLD = 30
```

In `content.py`:

```python
LEVEL_XP_STEP = 100
MAX_LEVEL = 50
```

XP award constants in `actions.py` (events get their own in `events.py`):

```python
FEED_XP = 5
PLAY_XP = 8
SLEEP_XP = 5
REST_XP = 5
EVENT_XP = 1
```

Recovery/illness constants in `actions.py`:

```python
REST_HEALTH = 10
REST_ENERGY = 5
REST_HUNGER = 2
REST_MAX_HUNGER = 90
SICK_HAPPINESS_FACTOR = 0.5
SICK_PLAY_EXTRA_COST = 5
```

### `STAGES` (data in `content.py`)

Add a frozen dataclass and an ordered tuple:

```python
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
```

These numbers are tunable data; keep them in `content.py`.

---

## 6. Reference implementations for the subtle pure logic

Copy these contracts exactly. They are the parts most likely to be gotten wrong.

### `content.py` — level and stage (pure, no package imports)

```python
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
```

### `pet.py` — hysteresis transition (pure)

```python
def _next_sick(sick: bool, health: int) -> bool:
    if sick:
        return health <= SICK_RECOVER
    return health < SICK_ENTER
```

Semantics: healthy→sick when `health < 20`; sick→healthy only when `health > 40`.
At exactly 20 stays healthy; at exactly 40 stays sick. No flicker between 20 and 40.

Call it from `clamp()` after the existing clamping, so every mutation path advances it:

```python
def clamp(self) -> None:
    # ...existing clamps unchanged...
    self.sick = _next_sick(self.sick, self.health)
```

### `pet.py` — derived properties/methods

```python
@property
def level(self) -> int:
    return content.level_for_xp(self.xp)


def age_days(self, now: datetime | None = None) -> float:
    moment = _as_utc(now) if now is not None else utcnow()
    return max(0.0, (moment - self.created_at).total_seconds() / 86400.0)


def stage(self, now: datetime | None = None) -> str:
    return content.stage_for(self.level, self.age_days(now))


@property
def condition(self) -> str:
    if self.sick:
        return "sick"
    if self.health <= UNWELL_THRESHOLD:
        return "unwell"
    return "healthy"
```

### `pet.py` — journal append (bounded, FIFO)

```python
def add_journal(self, kind: str, text: str, now: datetime | None = None) -> None:
    stamp = (_as_utc(now) if now is not None else utcnow()).isoformat()
    self.journal.append({"at": stamp, "kind": kind, "text": text})
    if len(self.journal) > MAX_JOURNAL:
        del self.journal[:-MAX_JOURNAL]
```

### `pet.py` — migration helper + `from_dict` seeding

```python
def _coerce_journal(value: object) -> list[dict]:
    if not isinstance(value, list):
        return []
    entries = [entry for entry in value if isinstance(entry, dict)]
    return entries[-MAX_JOURNAL:]
```

In `from_dict`, before constructing:

```python
version = _as_int(data.get("version"), 1)
health_value = _as_int(data.get("health"), 100)
if version < 2:
    sick = health_value < SICK_ENTER
else:
    sick = bool(data.get("sick", False))
xp = _as_int(data.get("xp"), 0)
journal = _coerce_journal(data.get("journal"))
```

Pass `xp=..., sick=..., journal=...` to the constructor. Do not delete or rewrite existing
tolerant behaviour (`name`, `species`, `primary`, `secondary`, timestamps).

### `pet.py` — `to_dict`

Add the three fields, keep everything else:

```python
"xp": self.xp,
"sick": self.sick,
"journal": self.journal,
```

Also truncate `journal` on construction (`__post_init__`) via `self.journal = self.journal[-MAX_JOURNAL:]`
so a direct `Pet(..., journal=[...60 items...])` cannot exceed the cap.

### `progression.py` (new logic module, imports `content` only)

Award XP and return the new level; the caller compares to the previous level to detect a
level-up. Operates on the pet by attribute (no need to import `Pet`):

```python
from __future__ import annotations

from . import content


def award_xp(pet, amount: int) -> int:
    amount = max(0, int(amount))
    if amount:
        pet.xp = max(0, pet.xp + amount)
        pet.clamp()
    return content.level_for_xp(pet.xp)
```

`progression.py` must not import `pet`, `cli`, or `storage`.

---

## 7. Ordered steps

### Step 0 — Save schema v2 + migration (no gameplay behaviour yet)

Goal: every save format change lands and is proven before behaviour depends on it.

Tasks:
1. In `pet.py`: `SAVE_VERSION = 2`, `MAX_JOURNAL = 50`, thresholds, `_next_sick`,
   `_coerce_journal`; add fields `xp`, `sick`, `journal`; add `add_journal`, `level`,
   `age_days`, `stage`, `condition`; update `clamp`, `to_dict`, `from_dict` as above.
2. Do **not** yet award xp, add `rest`, or write journal entries in `simulate`.
3. Update `tests/test_storage.py:53` which asserts `data["version"] == 1` → assert
   `data["version"] == 2` (or compare to `petaverse.pet.SAVE_VERSION`).
4. Add migration tests (in `tests/test_pet.py`):
   - A literal v1 dict (`{"version": 1, "name": "Mochi", "health": 5}`) loads with
     `xp == 0`, `sick is True`, `journal == []`.
   - A v1 dict with `health == 100` loads `sick is False`.
   - A v2 dict round-trips exactly through `to_dict`/`from_dict`.
   - `journal` with 60 dict entries loads with exactly 50 (oldest dropped).
   - Non-list `journal` and non-dict entries are ignored safely.

Acceptance:
- All pre-existing tests still pass except the updated version assertion.
- `to_dict()` emits `"version": 2` and the three new keys.
- Old saves load; corrupt-file behaviour is unchanged.

---

### Step 1 — Progression

Tasks:
1. `content.py`: add `LEVEL_XP_STEP`, `MAX_LEVEL`, `StageProfile`, `STAGES`,
   `level_for_xp`, `stage_for`.
2. `progression.py`: add `award_xp`.
3. `actions.py`: on **successful** actions award xp — `feed` +`FEED_XP`, `play` +`PLAY_XP`,
   `sleep` +`SLEEP_XP`. (Do not award on refused actions.)
4. `events.py`: `apply_event` awards `EVENT_XP` and still returns the formatted message.
5. Do not store `level` or `stage`; they stay derived.

Tests (`tests/test_progression.py`, new):
- `level_for_xp`: `0→1`, `99→1`, `100→2`, `1000→11`, huge value caps at `MAX_LEVEL`.
- `stage_for` gating:
  - level 1, age 0 → `baby`.
  - level 3, age 0 → `baby` (age floor blocks promotion).
  - level 3, age 1 → `child`.
  - level 8, age 3 → `adult`.
  - level 15, age 7 → `elder`.
- `award_xp` increases xp and returns the new level; negative amounts are ignored.
- Actions grant xp only when `result.success` is true.
- A neglected pet that only experiences `simulate` gains no xp and does not change stage.

Acceptance: progression tests pass; existing action/event tests still pass.

---

### Step 2 — Stakes & recovery

Tasks:
1. Hysteresis is already wired through `clamp()` from Step 0. Verify it.
2. `actions.py`: add `rest(pet, now=None) -> ActionResult`:
   - Refuse if `pet.hunger > REST_MAX_HUNGER` with a clear message.
   - On success: `health += REST_HEALTH`, `energy += REST_ENERGY`, `hunger += REST_HUNGER`,
     `award_xp(pet, REST_XP)`, `clamp()`, `touch(now)`, return a message.
3. Sickness effects in `actions.py`:
   - `feed`/`play` happiness delta is multiplied by `SICK_HAPPINESS_FACTOR` while sick
     (apply after `_apply_shy`, before `clamp`).
   - `play` costs `SICK_PLAY_EXTRA_COST` extra energy while sick.
4. `simulation.py`: allow health regen while sick (existing regen path is fine); guarantee
   health never goes below 0 (already clamped).
5. `cli.py`: add a `rest` menu entry (`[7/t] Rest`, aliases `7`, `t`, `rest`, `tend`) and add
   `rest` to the action dispatch dict in `run_loop`.

Tests (extend `tests/test_pet.py` and `tests/test_actions.py`):
- `_next_sick` truth table: `(False,19)→True`, `(False,20)→False`, `(True,40)→True`,
  `(True,41)→False`.
- No flicker: drive health on a sick pet across `41,40,39,40,41` and assert it recovers once
  and stays healthy.
- `clamp()` applies the transition.
- `rest` refuses when too hungry; succeeds otherwise; never pushes health over 100 or below 0.
- While sick, feed/play happiness gain is halved and play costs more energy (compare to a
  non-sick pet with identical inputs).
- Health never negative after arbitrary neglect sequences.
- `condition` reports `sick` / `unwell` / `healthy` at the right health bands.

Acceptance: all new stake tests pass; existing gameplay tests unchanged.

---

### Step 3 — Memory & deterministic recap

Tasks:
1. `simulation.py`, inside `simulate`, capture `was_sick = pet.sick` and `was_level = pet.level`
   before decay. After `clamp()` and `last_updated = now`:
   - Append a journal `"away"` entry with the duration when `elapsed_hours > 0`.
   - If `not was_sick and pet.sick`: append `"sick"` journal + a message.
   - If `was_sick and not pet.sick`: append `"recovered"` journal + a message.
   - Do **not** award xp offline, so level cannot change here; do not fabricate level-up text.
   - Keep the existing clock-moved-back message.
2. `SimulationResult.messages` remains the recap source; the CLI prints it (already does in
   `main()`). The CLI must not add randomness or recompute decay.
3. Journal uses the injected `now` for timestamps so tests are deterministic.

Tests (extend `tests/test_storage.py` or add `tests/test_simulation.py` cases):
- `simulate` writes journal entries and `len(pet.journal) <= MAX_JOURNAL`.
- Repeated event simulation beyond 50 stale entries keeps only the newest 50.
- With a fixed pet and fixed `now`, `simulate` produces identical `messages` and journal on
  two separate runs (determinism).
- Sickness onset and recovery each emit one message and one journal entry.

Acceptance: recap is a pure function of inputs; no CLI RNG involved; journal capped.

---

### Step 4 — Wiring, public API, docs, version

Tasks:
1. `cli.py`:
   - `render_status`: show `Level`, `Stage` (call `pet.stage()`; use live `utcnow` here — this
     is presentation, not tested logic), `XP`, and `Condition` with colour (reuse
     `MOOD_COLORS`-style mapping, e.g. sick=red, unwell=yellow, healthy=green).
   - After every action/event in `run_loop`, detect level change by comparing
     `pet.level` before and after and print a level-up line when it increases. This is the
     deterministic in-session level-up path (no rng).
   - Add `rest` to menu/help/dispatch.
2. `__init__.py`: export `award_xp`, `level_for_xp`, `stage_for`, `rest`, and add them to
   `__all__`. Bump `__version__ = "1.2.0"`.
3. `tests/test_public_api.py`: add the new names to `DOCUMENTED_NAMES`.
4. `tests/test_architecture.py`: add `"progression"` to `SIBLINGS` and to `ALLOWED` with
   `{"content"}`, and add it to the game-logic-no-cli/storage loop.
5. Docs (keep them honest and current):
   - `SPEC.md`: features, data model, save schema v2, derived-vs-stored, new action.
   - `ARCHITECTURE.md`: add `progression.py` to the diagram/module list; document the
     hysteresis exception (store `sick`, derive `condition`) and level-driven/age-gated stage.
   - `README.md`: new `rest` action, level/stage/condition, save v2 note.
   - `PHASES.md`: add "Milestone 8 — Phase 1: Alive" with acceptance.
   - `MEMORY.md`: record locked decisions — store `sick` bit with hysteresis; stage driven by
     level with age floor; journal capped at 50; migration-first.

Acceptance:
- `import petaverse` exposes the new API; `petaverse.__version__ == "1.2.0"`.
- `test_architecture.py` passes with `progression` included.
- CLI runs (smoke test) and shows level/stage/condition; `rest` works.
- Full suite green.

---

## 8. Determinism checklist (must all hold)

- [ ] No module-global `random` in logic; RNG stays injected.
- [ ] `simulate(pet, now)` and `age_days(now)` / `stage(now)` are deterministic when `now` is passed.
- [ ] `level`, `stage`, `condition`, `mood` are derived, never persisted.
- [ ] Only `sick` is stored; its transition is the pure `_next_sick`.
- [ ] Journal timestamps come from the injected `now` inside `simulate`.
- [ ] Recap text comes only from `SimulationResult.messages`; the CLI adds no randomness.
- [ ] Journal length never exceeds `MAX_JOURNAL` after append or load.

---

## 9. Definition of done

- [ ] Step 0 done first, with migration tests, before any behaviour.
- [ ] All four steps complete; full suite green (`FAILED/ERROR` = 0).
- [ ] Runtime dependencies still empty (`dependencies = []` in `pyproject.toml`).
- [ ] `requires-python` still `>=3.10`; no 3.11+ only syntax.
- [ ] Architecture guard passes with the new `progression` module.
- [ ] Public API and `__version__ = "1.2.0"` updated and tested.
- [ ] Docs updated as listed in Step 4.
- [ ] A v1 save fixture loads correctly (sick seeded from health, xp 0, empty journal).
- [ ] Manual smoke test: adopt, feed/play/sleep/rest, force `health` low, confirm sick →
      rest recovers; quit and relaunch to see the away recap.

---

## 10. Do NOT

- Do not add runtime dependencies.
- Do not store `mood`, `level`, `stage`, or `condition`.
- Do not put game rules in `cli.py`.
- Do not read the system clock inside `simulate` when `now` is provided.
- Do not delete corrupt saves (back them up — existing behaviour).
- Do not let `journal` exceed 50 entries.
- Do not implement economy, shops, items, or mini-games in this phase.
- Do not leave `test_storage.py` asserting `version == 1`; update it to 2.
- Do not add decorative code comments.

---

## 11. Risk notes (read before coding)

- **Hysteresis vs "derive everything":** `sick` is the single stored exception. If you can
  make it pure it will flicker; do not try. Keep `_next_sick` pure and call it from `clamp`.
- **`clamp` order in `__post_init__`:** construct with the stored/`migrated` `sick` value,
  then `clamp()` runs the transition once. A v1 save with `health=5` becomes sick on load,
  which is intended.
- **Stage needs time:** it is a method taking `now`, not a property, precisely so tests stay
  deterministic. Don't silently default all callers to `utcnow` in logic; only the CLI uses
  the live clock.
- **Level is derived from xp, so there is no "level up" event to persist.** Detect it by
  comparing `pet.level` before/after a mutation. Offline grants no xp, so recap never claims
  a level-up.
