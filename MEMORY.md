# Memory

> Last updated: 2026-12-08

This file is the project's persistent memory: locked decisions, invariants, conventions,
and open questions. Read it before starting work; update it when a decision changes.

---

## Project Identity

- **Name:** Petaverse
- **Distribution / import name:** `petaverse`
- **What it is:** a terminal virtual pet, shipped as a zero-dependency PyPI package with a
  reusable library and a CLI.
- **Tagline:** a tiny digital companion that survives closing the terminal.
- **License:** MIT
- **Python:** `>=3.10`
- **Build backend:** hatchling (`src/` layout)

---

## Locked Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Four downward-only layers (CLI → logic → content; persistence → pet/content) | Library reusable without the CLI; logic unit-testable |
| 2 | `content.py` holds species + personality data; logic reads it | Add content by editing one table, not five modules |
| 3 | No per-combination classes (`PlayfulCat`) | Avoids 4×10 explosion |
| 4 | Species are **gameplay-neutral on stats**; they vary by faces, movement, event hooks | Variety without combinatorial balancing |
| 5 | Personality drives stat modifiers; primary 100%, secondary 50% | Meaningful traits without runaway stacking |
| 6 | `mood` is **derived**, never stored | Cannot drift out of sync |
| 7 | `simulate(pet, now)` is deterministic (mutates the pet); `now` injected | Deterministic tests, no sleeping |
| 8 | RNG injected into `pick_event(pet, rng)` | Seeded, reproducible tests |
| 9 | Saves use atomic temp-file + `os.replace` | Survives crashes mid-write |
| 10 | Corrupt saves are **backed up, never deleted** | Never silently destroy user data |
| 11 | Save path is the OS user-data dir, never the package dir | Permissions + upgrades |
| 12 | Zero runtime dependencies | Fast install, no conflicts, learn the stdlib |
| 13 | **Original companions only** — Cat, Dog, Parrot, Kitsune | Avoids IP issues on PyPI |
| 14 | Rules live as functions in `actions.py`, not methods on `Pet` | Separates state from tunable balance |
| 15 | `unittest` (stdlib) for tests | Demonstrate stdlib understanding |
| 16 | Gameplay RNG and flavour RNG are separate streams | Cosmetic draws must never change gameplay event sequences |
| 17 | Watch shows exactly one gameplay event plus up to two flavour-only messages | Prevents stat farming while adding atmosphere |
| 18 | Name validation lives in private `pet._validate_name`, reused by `Pet` and CLI rename | One source of truth without changing the public API |
| 19 | Events may declare `min_stats` / `max_stats`; ineligible events are skipped before weighting | State-appropriate events without changing existing event meaning |
| 20 | `sick` is the one stored latch; hysteresis (enter < 20, recover > 40) is pure in `clamp` | Mood stays derived; sickness needs state |
| 21 | Stage is driven by `level` (xp); age is only a minimum floor | Care matters for growth, neglect stalls it |
| 22 | Journal capped at 50 entries, FIFO; save-schema changes go through a tested migration first | Bounded saves, safe upgrades |
| 23 | Mini-game ranking is derived from species/personality/quirks/state; only quirks are stored | State bends preferences without storing derived rankings |
| 24 | Sleep uses an absolute `until`; offline and in-session sleep share one resolver | One model for decay/recovery, early wake stays consistent |
| 25 | Story beats are state-gated; RNG only picks flavour variants | Chapters always progress, never gated by luck |
| 26 | Care XP is capped per UTC day (`CARE_XP_DAILY_CAP`) like care bond | Prevents feeding/resting loops from farming levels |
| 27 | Terminal UI is ASCII-only and cozy minimal: box rules, padded cards, width clamped to 60–92 columns | Works on any terminal, including narrow and Windows consoles |
| 28 | Palette is semantic (accent/positive/warning/danger) and fully optional | Colour is never required for legibility |

---

## Architecture Invariants

- Game logic (`pet`, `actions`, `simulation`, `events`) must **never** import `cli` or `storage`.
- The CLI contains **no game rules** — only I/O, rendering, and orchestration.
- `content.py` is pure data (stdlib only); behaviour hooks are **string identifiers**
  resolved in `events.py`, not callables stored in data.
- Every state change ends with `clamp()` so stats stay in `0..100`.
- Persist after every action and on exit.

---

## Content Constraints

- **Exactly four species** in v1: `cat`, `dog`, `parrot`, `kitsune`.
- **Ten personalities:** playful, lazy, curious, affectionate, mischievous, shy,
  energetic, foodie, loyal, brave.
- **Kitsune is an original folklore-inspired creation** — not any existing anime/game
  character. All names, descriptions, faces, and dialogue must be original.
- Species hooks in v1: `aloof`, `return_greeting`, `mimic`, `trick` (+ event-bias flags
  such as `curious_events`, `playful_events`, `chatty_events`, `mysterious_events`).
- No fan/pirated characters may enter the package. A test must assert the packaged
  registry contains only the four original species.

---

## Conventions

- Standard library only at runtime; `build` and `twine` are dev-only.
- Use frozen dataclasses for content profiles; a plain `Pet` model for mutable state.
- Always `encoding="utf-8"`.
- No comments in code unless the user asks.
- Add tests alongside each module; keep tests deterministic (inject time and RNG).
- Keep the CLI thin; move any reusable logic down into the library.

---

## Working Agreement

- The user is learning and will **write the code themselves**.
- The assistant's role is to teach, explain trade-offs, design, and review — not to dump
  finished implementations unprompted.
- Do not implement a milestone without explicit approval.
- Explain **why** for each architectural choice, and name the alternatives considered.

---

## Glossary

| Term | Meaning |
|------|---------|
| Species | Appearance + movement + behaviour hooks (not stats) |
| Personality | Stat modifiers + behaviour flags |
| Primary / Secondary | First and optional second personality (secondary at 50%) |
| Hook | A string identifier resolved in `events.py` that gives species personality |
| Mood | Derived state from stats (Happy/Hungry/Sleepy/Bored/Sad) |
| Offline simulation | Decay applied at startup based on elapsed time |
| ActionResult | Dataclass returned by actions/events (`success`, `message`, optional event) |

---

## Project Status

- Status: Phase 3 design complete; `1.4.0` release candidate built and checked locally.
- Published version: `1.1.0` on PyPI (1.2.0/1.3.0 not uploaded yet).
- Repository: https://github.com/gsraj0301/Petaverse
- Source branch: `main`.
- Test suite: 290 tests passing.

## Balance Snapshot (2026-12-11)

Deterministic 30-day sweep, seed 42, via `tools/balance.py`:

| Player | Reveal day | Final level | Coins/day | Notes |
|--------|-----------|-------------|-----------|-------|
| Casual (3 rounds/day) | 20 | 14 | ~114 | feeds/sleeps daily |
| Optimal (sleep cycles) | 14 | 19 | ~236 | stops at the 8-round cut |
| Absent (2 on / 5 off) | — | 4 | ~12 | recoverable, 24 sick days |

Key tuned constants: `LEVEL_XP_STEP = 100`, `LEVEL_UP_COINS_PER_LEVEL = 25`,
`CARE_XP_DAILY_CAP = 38`, `FEED_XP/SLEEP_XP/REST_XP = 20`, `PLAY_XP = 10`,
`MINIGAME_MIN_ENERGY = 30`, `HALF_PAYOUT_AFTER_ROUND = 8`.

The daily care XP cap was added during 2.6 because an optimal player fed/rested every
session; without the cap, care XP drove level 50 and ~1,140 coins/day. With the cap the
care-farming path is bounded and all balance targets hold.

## Open Questions

- Exact decay rates and action deltas; tuned via the deterministic 30-day sweep, live playtesting pending.
- Whether mood-priority order needs tuning after playtesting (current order in `SPEC.md`).
- Whether the 37-event table needs rebalancing after wider playtesting.
- Whether level-up coins should stay at 25×level once live playtesting replaces the sweep.

---

## Change Log

| Date | Change |
|------|--------|
| 2026-12-08 | Initial planning approved; locked decisions recorded. |
| 2026-12-08 | Reduced scope to four original species (Cat, Dog, Parrot, Kitsune); removed fan companions and adopted original-only policy. |
| 2026-12-08 | Created `ARCHITECTURE.md`, `SPEC.md`, `PHASES.md`, `MEMORY.md`. |
| 2026-12-08 | Milestone 2 complete: `content.py`, `pet.py`, `actions.py`, `pyproject.toml`, 48 passing tests. Current milestone: M3. |
| 2026-12-08 | Milestone 3 complete: `simulation.py`, `storage.py`, 69 passing tests. Current milestone: M4. |
| 2026-12-08 | Milestone 4 complete: `events.py`, `cli.py`, `__main__.py`, console script, 95 passing tests. Current milestone: M5. |
| 2026-12-08 | Milestone 5 complete: single-source dynamic version, architecture guard tests, public-API tests, 105 passing; both entry points verified in a clean venv. Current milestone: M6. |
| 2026-12-08 | Milestone 6 complete: expanded edge-case tests (125 total), README, .gitignore, packaging tests; built wheel and verified README examples after clean install with zero deps. Current milestone: M7. |
| 2026-12-08 | Milestone 7 local prep: `petaverse` name free on PyPI + TestPyPI (404); bumped to 1.0.0; added LICENSE, classifiers, expanded README (install/launch/adopt/species/personalities/library/public API/Python/license); built wheel + sdist; `twine check` passed; clean-install verified. Upload pending credentials. |
| 2026-12-08 | v1.1 Checkpoint 1: extracted `_validate_name`; centralized CLI colour in `Renderer`; added aliases/help/rename; separated flavour RNG plumbing; 138 tests pass. |
| 2026-12-08 | v1.1 Checkpoint 2: expanded events 13→37 with eligibility filters (`min_stats`/`max_stats`), bounded effects, species/flag biases, and expanded tests; 150 tests pass. |
| 2026-12-08 | v1.1 Checkpoint 3: action stat-delta feedback; watch = one gameplay event + up to two flavour-only scene lines using the separate flavour RNG; 154 tests pass. |
| 2026-12-08 | v1.1 Checkpoint 4: bumped to 1.1.0; updated SPEC/ARCHITECTURE/README/PHASES; built wheel + sdist; `twine check` and clean-install smoke test passed; `1.1.0` published to PyPI and source pushed to GitHub `main`. Project closed. |
| 2026-12-10 | Phase 2.0 complete: save schema v3 + migration (v1/v2->v3, lazy deterministic quirks, `start_hunger` sleep field); 195 tests pass. |
| 2026-12-10 | Phase 2.1 complete: economy core (`economy.py`, `ITEMS`, care coins, level-up coins at 25/level, `MAX_STAT` single source of truth in `content.py`); `test_economy.py` added. |
| 2026-12-10 | Phase 2.2 complete: mini-game core (`OUTCOME_DELTAS` aligned to plan, daily reset before gates, half-payout from round 9, toy bonus, shy quirk); `test_minigame.py` added. |
| 2026-12-10 | Phase 2.3 complete: sleep rework tests (duration formula, early wake, offline completion, half hunger, actions refused); `test_sleep.py` added. |
| 2026-12-10 | Phase 2.4 complete: bond/notebook/hints integration (daily care cap, midnight UTC reset, bond clamp, hint bands 24/25/59/60); `test_bond.py` added. |
| 2026-12-10 | Phase 2.5 complete: story machinery tests (gates, advance, coins/keepsake/journal, deterministic variants, beat ordering); `test_story.py` added. |
| 2026-12-10 | Phase 2.6 started: balancing script runs; targets missed (casual reveal day 25 vs 14-21; optimal coins/day 1315 vs <250); constants need tuning in `content.py`. |
| 2026-12-11 | Phase 2.6 complete: fixed `OptimalPlayer` to respect the 8-round payout cut; discovered care-XP farming; added `CARE_XP_DAILY_CAP = 38` with `daily["care_xp"]` and raised care XP to 20/10/20/20; removed unused `ROUND_XP`; balance now `ALL TARGETS MET` (casual day 20, optimal day 14, ~236 coins/day, absent recoverable). |
| 2026-12-11 | Phase 2.7 complete: CLI screens (game/shop/bag/notebook/wake, coins/bond/sleep status, story chapters), `minigame.can_play`, `actions.is_asleep`/`sleep_remaining_minutes`, expanded public API and `1.3.0` version; 290 tests pass; docs updated; wheel + sdist built, `twine check` and clean-install CLI smoke test passed. |
| 2026-12-11 | Phase 3 design complete: cozy minimal ASCII theme (`theme.py`), width clamping 60–92 columns, multi-line species portraits with mood variants, width-aware status card/shop/notebook/mini-game/story/adoption screens; `tests/test_ui.py` added; 297 tests passing; balance targets still met. |
| 2026-12-11 | Bumped `__version__` to `1.4.0`; SPEC/ARCHITECTURE/README/PHASES/MEMORY updated; wheel + sdist built and `twine check` passed for the 1.4.0 candidate. |
