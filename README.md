# Petaverse

A tiny persistent virtual pet for your terminal — built with the Python standard library and
zero runtime dependencies.

Adopt a companion, feed it, play with it, and let it sleep. Your pet is saved to a JSON file
in your user-data directory, so it is still there when you open your terminal again — even
if that is days later.

## What’s new in 1.1

- **37 context-aware events** with stat-based eligibility, species hooks, and personality
  biases.
- A **colour-aware CLI** with menu shortcuts, in-game help, rename, and plain output when
  colour is disabled or unavailable.
- **Action feedback** showing stat changes after successful care actions.
- **Watch scenes** with one real gameplay event plus a short flavour-only scene that never
  changes stats.

## Requirements

- Python **3.10 or newer**.
- **No runtime dependencies** — the standard library only.
- Linux, macOS, or Windows.
- **MIT licensed** (see [LICENSE](LICENSE)).

## Install

```bash
pip install petaverse
```

## Launch the game

```bash
petaverse
```

or, without the console script:

```bash
python -m petaverse
```

## Adopt a pet

On first launch you adopt a pet:

1. Choose a **species** (Cat, Dog, Parrot, or Kitsune).
2. Choose a **primary personality**.
3. Optionally add a **secondary personality** with `y` — it applies at half strength.
4. Give your companion a **name** (1–24 characters).

Then use the on-screen menu to feed, play, sleep, check status, watch, or exit — by number
or shortcut (`f`, `p`, `s`, `i`, `w`, `q`). Type `h` or `?` for help, and `r` to rename your
companion. Successful actions show their stat changes, and `watch` shows one gameplay event
plus a short flavour-only scene with no extra stat effects. There is one active pet per
installation, saved after every action. To start over, launch with `--reset`.

## Available species

Four original companions, each with its own faces, movement text, and behaviour hooks:

- **Cat** — independent and curious; may ignore you and is drawn to discoveries.
- **Dog** — loyal and affectionate; gets excited when you return.
- **Parrot** — social and talkative; repeats words and sounds.
- **Kitsune** — clever and mysterious; performs little tricks and illusions.

## Available personalities

Ten personalities change how a pet behaves. A pet has one primary personality and may have
one secondary personality at half strength:

- **Playful** — frequently asks to play.
- **Lazy** — sleeps more and recovers energy faster.
- **Curious** — explores and discovers random things.
- **Affectionate** — seeks attention and enjoys interaction.
- **Mischievous** — occasionally creates trouble.
- **Shy** — takes time to warm up to interactions.
- **Energetic** — recovers quickly and loves activities.
- **Foodie** — gets hungry faster and loves food.
- **Loyal** — reacts positively when you return.
- **Brave** — responds confidently to unexpected events.

## Use it as a library

The game logic is a reusable library. You do not need the terminal interface to drive a pet.

```python
from petaverse import Pet, feed, play, sleep

pet = Pet(name="Mochi", species="cat", primary="playful", secondary="curious")
print(pet.mood.value)
print(feed(pet).message)
print(play(pet).message)
print(sleep(pet).message)
```

The public API also exposes `Mood`, `Species`, `Personality`, `ActionResult`, `simulate`,
`SimulationResult`, `load_pet`, `save_pet`, and `get_save_path`. Import any of them from
`petaverse`.

Save and load explicitly when you want persistence:

```python
from petaverse import Pet, load_pet, save_pet, get_save_path

pet = load_pet() or Pet(name="Mochi", species="dog", primary="loyal")
save_pet(pet)
print("saved to", get_save_path())
```

Offline time can be simulated deterministically by passing `now`:

```python
from datetime import datetime, timedelta, timezone
from petaverse import Pet, simulate

pet = Pet(name="Mochi", species="parrot", primary="foodie")
now = datetime.now(timezone.utc) + timedelta(hours=6)
result = simulate(pet, now)
print(result.messages)
print(pet.hunger)
```

## Persistence and offline life

The save file lives in your user-data directory:

| OS | Location |
|----|----------|
| Linux | `$XDG_DATA_HOME/petaverse/pet.json` or `~/.local/share/petaverse/pet.json` |
| macOS | `~/Library/Application Support/petaverse/pet.json` |
| Windows | `%APPDATA%\petaverse\pet.json` |

Set `PETAVERSE_SAVE_PATH` to override it. Saves are written atomically, and a corrupt save is
backed up rather than deleted. When you return, offline decay is applied once based on the
elapsed time (capped at one week).

## Command-line options

| Option | Purpose |
|--------|---------|
| `--save-path PATH` | Use a specific save file |
| `--no-color` | Disable ANSI colour |
| `--seed INT` | Seed the event RNG |
| `--reset` | Delete the current save |

Colour also turns off automatically when output is not a terminal or `NO_COLOR` is set.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Releasing (maintainers)

Before building, confirm the distribution name is still free on PyPI and TestPyPI. A `404`
means the name is available:

```bash
python - <<'PY'
import urllib.error, urllib.request
for label, url in (
    ("PyPI", "https://pypi.org/pypi/petaverse/json"),
    ("TestPyPI", "https://test.pypi.org/pypi/petaverse/json"),
):
    try:
        urllib.request.urlopen(url, timeout=10)
        print(label, "TAKEN")
    except urllib.error.HTTPError as exc:
        print(label, "AVAILABLE" if exc.code == 404 else exc.code)
PY
```

Then build, validate, and publish:

```bash
python -m pip install build twine
python -m build                       # writes wheel + sdist to dist/
twine check dist/*                    # validate metadata and README rendering
twine upload --repository testpypi dist/*   # try TestPyPI first
pip install --index-url https://test.pypi.org/simple/ petaverse
twine upload dist/*                   # publish to PyPI
```

Use a scoped API token supplied through `TWINE_PASSWORD` (never commit it). Prefer
Trusted Publishing through GitHub Actions for ongoing releases.

## License

MIT. See [LICENSE](LICENSE).
