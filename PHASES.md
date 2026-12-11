# Phases

> Last updated: 2026-12-11

Development proceeds in milestones. Each milestone has a deliverable and an
acceptance check, and the next milestone does not start until the current one is green.
This keeps every layer understood and tested before more is added.

**Current milestone:** v1.3 — Playful *(1.3.0 release candidate)*
**Progress:** Milestones 1–7 complete; v1.0.0 and v1.1.0 published; Phase 1 (v1.2.0) and
Phase 2 sub-phases 2.0–2.7 complete; Milestone 10 (v1.4.0 design) complete; 297 tests
passing; balance targets met

---

## Milestone 1 — Project planning ✅

- [x] Lock features and non-goals
- [x] Define pet attributes and action rules
- [x] Decide module structure and dependency direction
- [x] Define species (Cat, Dog, Parrot, Kitsune) and personalities (10)
- [x] Decide persistence and offline-simulation strategy
- [x] Decide packaging approach (hatchling, `petaverse`, `>=3.10`, MIT)
- [x] Write `ARCHITECTURE.md`, `SPEC.md`, `PHASES.md`, `MEMORY.md`

**Deliverable:** technical design document.
**Status:** complete.

---

## Milestone 2 — Pet logic ✅

- [x] Create `src/petaverse/` package skeleton and `pyproject.toml`
- [x] Implement `Mood` enum and `Pet` model with attributes
- [x] Implement `clamp()` invariants and derived `mood` property
- [x] Implement `to_dict()` / `from_dict()` round-trip
- [x] Implement `content.py`: `SpeciesProfile`, `PersonalityProfile`, registries, `compose()`
- [x] Implement `actions.py`: `feed`, `play`, `sleep`, `ActionResult`
- [x] Write `tests/test_pet.py`, `tests/test_content.py`, `tests/test_actions.py`

**Acceptance:** `python -m unittest` passes; pet can be created, fed, played with, slept,
and inspected with no CLI and no file I/O. **Met — 48 tests pass.**
**Status:** complete.

**Deliverable:** working pet model without a CLI.

---

## Milestone 3 — Persistence and time ✅

- [x] Implement `storage.get_save_path()` (cross-platform, stdlib only)
- [x] Implement `save_pet()` with atomic temp-file + `os.replace`
- [x] Implement `load_pet()` with tolerant reads
- [x] Back up corrupt saves (never delete) and start fresh
- [x] Implement deterministic `simulation.simulate(pet, now)` with decay multipliers and a cap
- [x] Handle clock-moved-backwards safely
- [x] Write `tests/test_storage.py`, `tests/test_simulation.py`

**Acceptance:** a pet survives save → reload; corrupt JSON is backed up and recovered;
24-hour decay is computed deterministically from an injected `now`. **Met — 69 tests pass.**
**Status:** complete.

**Deliverable:** pet survives application restarts.

---

## Milestone 4 — Terminal interface ✅

- [x] Implement `cli.main()` menu loop and input validation
- [x] Render species-specific ASCII faces per mood
- [x] Render status screen (stats, mood, health)
- [x] Connect actions and save-after-action
- [x] Implement `events.py` table, `pick_event(pet, rng)`, and the four species hooks
- [x] Graceful `Ctrl+C` / `Ctrl+D`; readable without colour
- [x] Add `__main__.py`

**Acceptance:** a user can play a full session from the menu; invalid input never crashes;
events fire and render; the game is playable with ANSI colour disabled. **Met — 95 tests pass.**
**Status:** complete.

**Deliverable:** playable terminal game.

---

## Milestone 5 — Library interface ✅

- [x] Finalize `__init__.py` public exports and `__version__`
- [x] Confirm no game-logic module imports `cli` or `storage`
- [x] Add `[project.scripts] petaverse = "petaverse.cli:main"`
- [x] Verify both `petaverse` and `python -m petaverse` work

**Acceptance:** `import petaverse` exposes the documented API and can drive a pet with no
terminal; the console script launches the CLI. **Met — 105 tests pass; installed `petaverse`
and `python -m petaverse` both verified in a clean venv.**
**Status:** complete.

**Deliverable:** importable Python library with a CLI entry point.

---

## Milestone 6 — Testing and polish ✅

- [x] Test minimum and maximum stat boundaries
- [x] Test every primary/secondary personality combination
- [x] Verify all four species have complete profiles and valid behaviour hooks
- [x] Test Unicode pet names, missing saves, and corrupt-save recovery
- [x] Test long inactivity and clock rollback
- [x] Verify seeded RNG produces reproducible event sequences
- [x] Test CLI invalid input, `Ctrl+C`, and `Ctrl+D`
- [x] Verify the packaged content registry contains exactly Cat, Dog, Parrot, and Kitsune,
      with original descriptions, behaviours, and assets. Confirm no third-party
      copyrighted character names, artwork, sprites, dialogue, or other franchise material
      is included. (Automated registry/source checks exist; creative originality still
      requires human review.)
- [x] Cross-platform path and encoding checks
- [x] Write `README.md` with install, CLI, and library usage instructions
- [x] Build a wheel, install it (non-editable) into a clean venv, and run the README examples
- [x] Confirm zero runtime dependencies in installed metadata

**Acceptance:** all tests pass; wheel installs and runs in a fresh venv; README examples
work after installation; metadata lists no runtime dependencies. **Met — 125 tests pass;
wheel `petaverse-0.1.0` verified in a clean venv.**
**Status:** complete.

**Deliverable:** release candidate.

---

## Milestone 7 — Publishing ✅

- [x] Verify the `petaverse` distribution name is available on PyPI and does not conflict
      with an existing package. *(Checked 2026-12-08: PyPI `404`, TestPyPI `404` — available.
      Re-check immediately before uploading.)*
- [x] Finalize `pyproject.toml` metadata and classifiers; add `LICENSE`; bump to `1.0.0`
- [x] `python -m build` → `petaverse-1.0.0` wheel + sdist
- [x] `twine check dist/*` — both distributions **PASSED**
- [x] Install the built wheel in a clean venv; README examples and both entry points pass
- [ ] Upload to TestPyPI; install from TestPyPI in a clean venv and smoke-test
      *(skipped; production was verified directly)*
- [x] Upload to PyPI using a scoped API token or Trusted Publishing
      *(1.0.0 and 1.1.0 published 2026-12-08)*
- [ ] Tag the release *(pending user approval)*

**Acceptance:** metadata is valid; wheel and sdist build; `twine check` passes; the wheel
installs with zero runtime dependencies and README examples work. Final acceptance —
`pip install petaverse` from PyPI — verified for 1.1.0.
**Status:** PyPI publishing complete; TestPyPI and git tagging not used.

**Deliverable:** versions 1.0.0 and 1.1.0 published on PyPI.

---

## v1.1 — Polish ✅

- [x] Checkpoint 1 — presentation foundation: private name validator reused by CLI rename;
      centralized colour in `Renderer`; aliases/help/rename; separate flavour RNG plumbing
- [x] Checkpoint 2 — event/content expansion: 37 distinct events, eligibility filters,
      bounded effects, and expanded tests
- [x] Checkpoint 3 — watch scenes, action feedback, flavour-only presentation
- [x] Checkpoint 4 — docs, `1.1.0` version bump, build/check, release prep
- [x] Publish `1.1.0` to PyPI and verify a clean install from PyPI

**Acceptance:** version `1.1.0` builds as a wheel and sdist; `twine check` passes; the wheel
installs in a clean venv with zero runtime dependencies; tests pass. Published to PyPI and
verified with `pip install petaverse==1.1.0` in a clean venv.
**Status:** complete and published.

## Milestone 8 — Phase 1: Alive (v1.2.0)

- [x] Save schema v2 + tested v1→v2 migration
- [x] Progression: xp, derived level, derived stage (level + age floor)
- [x] Stakes: stored `sick` latch with hysteresis, `rest` recovery action
- [x] Memory: capped journal, deterministic "while you were away" recap
- [x] CLI wiring, public API, version 1.2.0, docs

**Deliverable:** a pet that grows, can fall ill and recover, and remembers your absences.
**Status:** complete.

## Milestone 9 — Phase 2: Playful (v1.3.0)

- [x] 2.0 Save schema v3 + v1/v2 migrations; lazy deterministic quirks
- [x] 2.1 Economy core: coins, `ITEMS`, care coins, level-up coins, inventory
- [x] 2.2 Mini-game core: ranking, offer, hint, resolve, half payout, toys, shy quirk
- [x] 2.3 Timed sleep rework: duration curve, early wake, offline completion, half hunger
- [x] 2.4 Bond, notebook, hints, daily care caps and UTC resets
- [x] 2.5 Story machinery: five state-gated beats, coins, keepsakes, tone variants
- [x] 2.6 Balance sweep: deterministic 30-day casual/optimal/absent players; daily care XP
      cap added so care actions cannot be farmed; targets met
- [x] 2.7 CLI screens (game, shop, bag, notebook, wake, sleep status, chapters, bond);
      public API exports; docs; version `1.3.0`; wheel/sdist build and `twine check`

**Balance result:** casual reveals on day 20, optimal on day 14, optimal earns
~236 coins/day, absent stays recoverable.
**Deliverable:** a playful, economical, story-driven companion.
**Status:** complete; 1.3.0 release candidate built and checked.

## Milestone 10 — Phase 3: Design (v1.4.0)

- [x] Cozy minimal ASCII theme: palette, width clamping (60–92 columns), box rules
- [x] Multi-line species portraits with mood variants; single-line face fallback
- [x] Width-aware status card, shop, notebook, mini-game, story, and adoption screens
- [x] Presentation-only change: no game rules, balance, or save-schema changes
- [x] 297 tests passing; balance targets still met
- [x] Wheel/sdist build and `twine check`

**Status:** complete; 1.4.0 release candidate ready.
