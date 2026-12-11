# Petaverse Phase 2 "Playful" — Implementation Plan (v1.2.0 → v1.3.0)

Audience: an AI coding agent working in the Petaverse repo. Read this whole file first, then work one sub-phase at a time. Every sub-phase ends green (`PYTHONPATH=src python3 -m unittest discover -s tests -v`) before the next starts. Do not start a sub-phase until the previous one is merged and passing.

## 0. Non-negotiable invariants (from Phase 1)

- Zero runtime dependencies. Standard library only.
- Layering: logic modules (`pet.py`, `actions.py`, `events.py`, `simulation.py`, `progression.py`, `economy.py`, `minigame.py`, `story.py`, `content.py`) must NEVER import `cli` or `storage`. `test_architecture.py` must be updated to guard every new module.
- `content.py` is stdlib-only, pure data plus pure helpers.
- Determinism: all time comes from an injected `now`; all randomness from an injected `random.Random`. No `datetime.now()` or global `random` in logic modules.
- Derived state is never stored (mood, level, stage, condition, preference ranking, hint band). Only the minimal facts those derive from are stored.
- Saves are atomic; loads are tolerant (unknown keys ignored, missing keys defaulted); corrupt saves are backed up, never deleted.
- Journal stays capped at 50 entries (FIFO).
- Docs are first-class: update SPEC, ARCHITECTURE, README, PHASES, MEMORY at the end of each sub-phase.
- The CLI is a thin presentation layer. No game rules in `cli.py`.
- Stats run 0–100 (`MAX_STAT = 100`). In this game higher `hunger` means hungrier.

## 1. Locked design decisions

### 1.1 Mini-game: "pick the activity"
- Activity pool (6): `chase`, `cuddle`, `explore`, `trick`, `snack`, `nap`.
- Each round offers 3 activities drawn from the pool using the injected rng. The player picks one.
- The pet has a hidden full ranking of all 6 activities. The ranking is a pure function of `(species, primary personality, secondary personality at half weight, stored quirks, current stats)`. State bends it: a hungry pet ranks `snack` higher, a tired pet ranks `nap` higher, a low-happiness pet ranks `cuddle` higher, and so on.
- The picked activity's position in the ranking maps to an outcome: rank 1 = `loved`, 2 = `liked`, 3–4 = `meh`, 5–6 = `disliked`.
- Effects per outcome (energy cost 12 always):

| Outcome | Coins | Happiness | Hunger | XP | Bond |
|---|---|---|---|---|---|
| loved | 8 | +6 | +2 | 3 | +3 |
| liked | 4 | +4 | +2 | 3 | +1 |
| meh | 1 | +2 | +2 | 2 | 0 |
| disliked | 0 | -2 | +2 | 1 | -1 |

- Gate to play: energy >= 30 AND pet not sick AND not asleep. Otherwise refuse with a clear message.
- Half payout: from the 9th round on the same UTC day, coins and xp are halved (round down, minimum 0). Make `HALF_PAYOUT_AFTER_ROUND = 8` a constant in `content.py`.
- Hints: before the player picks, show one line about the pet's current state. Hint band depends on bond: 0–24 explicit, 25–59 vague, 60+ none. Hint text is data in `content.py`.
- Notebook: when the same activity gets `loved` or `liked` twice for the pet's nature (not a state-driven swing), record it as a confirmed like. Record confirmed dislikes the same way. The notebook is shown in the CLI.
- Shy personality keeps one ambiguous quirk that never reaches a confirmed state at any bond.

### 1.2 Preferences source
- Base ranking: derived from species and personality via data tables in `content.py`. Not stored.
- Quirks: at adoption, assign 2 random quirks (for example `loves nap`, `dislikes chase`) using the injected rng. Stored in the save as a list of quirk ids.

### 1.3 Sleep: real wall-clock time
- Store `sleeping_until` (UTC ISO timestamp or null) and `sleep_started` plus the energy at sleep start.
- Duration in minutes: `min(180, 0.02 * (100 - energy) ** 2)` (about 50 min at energy 50, about 128 at 20, 180 cap). Cosy Bed multiplies the duration by 0.8.
- While asleep: hunger drains at half rate; energy recovers linearly toward full by `sleeping_until`; all actions except `wake` are refused.
- Early wake: allowed. Energy gained = full gain x elapsed fraction x 0.6; happiness -5; journal entry "woke up grumpy".
- `simulate(pet, now)` must split elapsed time into the asleep portion (half hunger, energy recovery) and the awake portion (normal decay). The one-week offline cap applies to total elapsed time. A sleep that finished while the player was away completes fully and writes a recap line.
- Replaces the old instant `+40 energy` sleep. Adoption energy becomes 100.

### 1.4 Economy
- Coin sources: mini-game (table above), care actions (2 coins each, only when needed), level-up (25 x new level), story chapter (40 + one non-purchasable keepsake).
- Care coin rules: `feed` pays when hunger >= 40; `rest` pays when health < 100 or sick; `sleep` pays when energy < 60 at start.
- Free forever: basic food and `rest`. Nobody gets stuck.
- Items (data-driven `ITEMS` in `content.py`):

| Item | Price | Effect |
|---|---|---|
| treat | 12 | hunger -15, happiness +5, bond +1 (+3 if it matches a confirmed like) |
| tonic | 30 | health +20, counts as one `rest` toward sick recovery |
| toy | 40 | +25% coins on its matching activity |
| cosy_bed | 120 | sleep duration x 0.8 (permanent) |
| ribbon / hat etc. | 200–400 | cosmetic only |

- Medicine is NOT a pay-to-fix. `rest` stays free; items only accelerate recovery.

### 1.5 Bond
- Stored integer 0–100. Gains: see table, plus +2 per successful care action with a daily cap of +6 from care actions. Clamp 0–100.
- "Day" = UTC calendar day. Daily counters (`rounds_today`, `care_bond_today`) reset when the UTC date changes, evaluated against the injected `now`.

### 1.6 Phase 1 behaviour changes (call out in changelog)
- Sick pets can no longer play (previously allowed at half happiness).
- `MIN_PLAY_ENERGY` raised from 15 to 30 for the mini-game gate.
- Adoption energy 100.

### 1.7 Story (content writing is separate; this phase builds the machinery)
- One shared cozy town; each species perceives a different angle. Hidden truth: the town is empty and the pets kept it alive waiting for the player; the journal/recap was the pet's waiting. Ending: epilogue where the town fills with life.
- Five beats, linear, no branching, triggered by state not luck:

| Beat | Gate |
|---|---|
| 1 Cozy intro | start |
| 2 Oddities repeat | level >= 3 |
| 3 Species-specific crack | level >= 6 and stage >= child |
| 4 The reveal | level >= 10, stage >= adult, bond >= 60, pet age >= 7 days |
| 5 Epilogue | the session after beat 4 is read |

- Randomness may pick flavour variants only, never whether the story advances.
- Personality = line variants of the same beat. Neglect changes tone (quieter version), never locks a chapter.
- Each chapter is 2–3 sentences per beat per species in v1.3.0; keep content as data in `content.py` (or a `story_content` section).
- Delivered through the journal and the "while you were away" recap; the recap can end with "a new chapter is waiting".

## 2. Constants to put in `content.py` (single source of truth)

```
MINIGAME_ENERGY_COST = 12
MINIGAME_MIN_ENERGY = 30
HALF_PAYOUT_AFTER_ROUND = 8
ROUND_OFFER_SIZE = 3
SLEEP_MAX_MINUTES = 180
SLEEP_CURVE_K = 0.02
SLEEP_EARLY_WAKE_FACTOR = 0.6
SLEEP_EARLY_WAKE_HAPPINESS = -5
SLEEP_HUNGER_RATE = 0.5
LEVEL_UP_COINS_PER_LEVEL = 25
CARE_COIN = 2
CARE_BOND_DAILY_CAP = 6
BOND_HINT_EXPLICIT_MAX = 24
BOND_HINT_VAGUE_MAX = 59
STORY_CHAPTER_COINS = 40
ADOPTION_ENERGY = 100
```

Tunables go through this file so the balancing script can sweep them.

## 3. Sub-phases

### 2.0 Save schema v3 + migration (do this first, alone)
- Bump `SAVE_VERSION` to 3. New fields with defaults: `coins=0`, `bond=0`, `quirks=[]`, `notebook={likes:[], dislikes:[]}`, `inventory={}`, `keepsakes=[]`, `story={beat:0, flags:{}}`, `daily={date:null, rounds:0, care_bond:0}`, `sleep={until:null, started:null, start_energy:null}`.
- `migrate(v2 -> v3)` in `storage.load_pet`; v1 saves migrate through v2 then v3. Old saves must still load. For migrated pets, assign quirks lazily (seeded from pet name + created_at so it is deterministic) rather than leaving them empty.
- Tests: v1->v3, v2->v3, round-trip, unknown keys ignored, corrupt save still backed up. Update `test_public_api.py`.
- Acceptance: all existing tests still pass; no new behaviour.

### 2.1 Economy core
- New `economy.py` (logic layer). Functions: `award_coins`, `can_afford`, `buy`, `use_item`, plus `ITEMS` registry in `content.py`.
- Wire care-coin payouts into `actions.py` with the thresholds in 1.4. Wire level-up coins into `progression.py` / the level-up detection path.
- Tests: buy success/insufficient funds, item effects, care coins only when needed (no spam farming), level-up coins, inventory persistence.

### 2.2 Mini-game core (pure logic, no CLI)
- New `minigame.py`. Pure functions: `rank_activities(pet)`, `offer(pet, rng)`, `resolve(pet, activity, rng, now)` returning a `RoundResult` (outcome, coin/stat/xp/bond deltas, new notebook entries, messages), `hint_for(pet, rng)`.
- Enforce gates (energy >= 30, not sick, not asleep), per-day round counter with half payout after round 8, toy bonus, shy quirk.
- Tests (deterministic, injected rng/now): ranking is stable for a fixed pet state; state shifts ranking as specified; each outcome's deltas; half payout from round 9; gates refuse correctly; notebook confirms after two matching nature-driven results; hint band by bond.
- Acceptance: a headless test plays 6 rounds from energy 100 and ends at energy 28.

### 2.3 Sleep rework
- Implement the timed sleep model in `actions.py` and `simulation.py` per 1.3. Add a `wake` action. Cosy Bed multiplier.
- Update `simulate` recap lines (slept through, woke grumpy).
- Tests: duration formula at energy 50/20/0; early wake partial recovery and happiness penalty; sleep completing offline; half hunger while asleep; offline cap interaction; actions refused while asleep.

### 2.4 Bond, notebook, hints integration
- Wire bond gains/losses and the daily care cap through actions and the mini-game. Daily counter reset on UTC date change.
- Tests: daily reset at midnight UTC using injected `now`; care bond cap; bond clamp; hint bands at 24/25/59/60.

### 2.5 Story machinery
- New `story.py` (logic layer): `due_beat(pet)` pure function from level/stage/bond/age/story state; `advance(pet, now, rng)` writes a journal entry and awards chapter coins plus a keepsake; picks species + personality + tone variant.
- Content: placeholder text for 5 beats x 4 species is acceptable in this sub-phase; real writing is a separate task. Structure content so adding text requires no code change.
- Hook into the recap: end with "a new chapter is waiting" when a beat is due. The epilogue unlocks the session after beat 4 is read.
- Tests: each gate; reveal needs all four conditions; neglect changes tone not availability; deterministic variant choice for a fixed rng; beats advance in order only.

### 2.6 Balancing script (dev tool, not shipped in the wheel)
- `tools/balance.py`, importing the library and driving it with injected `now`/`rng`. Exclude from the wheel packaging.
- Three scripted players over 30 simulated days:
  - casual: 1 session/day, 3 rounds, feeds when hungry.
  - optimal: plays every sleep cycle (about every 2 hours awake), maximises rounds before the half-payout cut.
  - absent: plays 2 days, vanishes 5, repeats.
- Output per player: coins earned/spent, level by day, bond by day, day the reveal fires, sickness days.
- Targets: reveal at about day 14–21 for casual, not before day 7 for optimal; optimal earns well under ~250 coins/day; absent never hits an unrecoverable state; cosmetics (200–400) take a casual player roughly a week of saving.
- Tune constants in `content.py` (including `xp` per round) until targets hold. Record the final numbers in `MEMORY.md`.
- Also bump xp per round to 3 as the starting value; do not change `level_for_xp` (1 + xp // 100) unless the script shows it is needed.

### 2.7 CLI screens, docs, release
- CLI: shop screen, inventory, notebook view, mini-game round screen (hint, 3 choices, outcome), sleep status with time remaining, wake option, story chapter display, bond in status. Keep all rules in logic modules.
- Docs: update SPEC, ARCHITECTURE, README (new features, new commands), PHASES (mark Phase 2 done), MEMORY (balance numbers, decisions).
- Version 1.3.0; update `__version__`, `pyproject`, public API exports (`economy`, `minigame`, `story` public functions).
- Changelog must list the Phase 1 behaviour changes in 1.6.

## 4. Do-not list

- Do not adopt `rich` or `textual` in this phase.
- Do not add branching story choices.
- Do not make medicine purchasable as a cure-all.
- Do not store anything derivable (ranking, hint band, stage, level, condition).
- Do not use wall-clock time or global random in logic modules.
- Do not ship `tools/` in the wheel.

## 5. Definition of done

- All sub-phases merged; full test suite green; `test_architecture.py` guards every new module.
- A v1 save and a v2 save both load and play correctly on v1.3.0.
- Balancing script runs deterministically and meets the targets in 2.6.
- Docs updated; version 1.3.0.
