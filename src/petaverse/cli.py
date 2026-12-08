"""The interactive terminal experience."""

from __future__ import annotations

import argparse
import os
import random
import sys
from pathlib import Path

from . import content, events
from .actions import feed, play, sleep
from .pet import Pet, _validate_name
from .simulation import simulate
from .storage import get_save_path, load_pet, save_pet

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
MAGENTA = "\033[35m"

MOOD_COLORS = {
    "happy": GREEN,
    "hungry": YELLOW,
    "sleepy": CYAN,
    "bored": YELLOW,
    "sad": RED,
}

MENU = {
    "1": "feed",
    "f": "feed",
    "feed": "feed",
    "2": "play",
    "p": "play",
    "play": "play",
    "3": "sleep",
    "s": "sleep",
    "sleep": "sleep",
    "4": "status",
    "i": "status",
    "status": "status",
    "5": "watch",
    "w": "watch",
    "watch": "watch",
    "6": "exit",
    "q": "exit",
    "quit": "exit",
    "exit": "exit",
    "h": "help",
    "?": "help",
    "help": "help",
    "r": "rename",
    "rename": "rename",
}

EVENT_CHANCE = 0.3
FLAVOR_SEED_SALT = 0x5EEDF00D
STAT_LABELS = {
    "hunger": "Hunger",
    "happiness": "Happiness",
    "energy": "Energy",
    "health": "Health",
}


class Renderer:
    """Small helper that can turn ANSI colour on or off."""

    def __init__(self, color: bool = True) -> None:
        self.color = color

    def paint(self, text: str, code: str) -> str:
        if not self.color or not code:
            return text
        return f"{code}{text}{RESET}"


def style(text: str, code: str, enabled: bool = True) -> str:
    return Renderer(enabled).paint(text, code)


def _supports_color(stream) -> bool:
    is_tty = getattr(stream, "isatty", lambda: False)()
    return bool(is_tty) and not os.environ.get("NO_COLOR")


def _stat_color(stat: str, value: int) -> str:
    if stat == "hunger":
        if value >= 70:
            return RED
        if value >= 40:
            return YELLOW
        return GREEN
    if value <= 25:
        return RED
    if value <= 50:
        return YELLOW
    return GREEN


def render_bar(
    value: int,
    width: int = 20,
    renderer: Renderer | None = None,
    stat: str = "value",
) -> str:
    clamped = max(0, min(100, int(value)))
    filled = round(clamped / 100 * width)
    bar = "[" + "#" * filled + "-" * (width - filled) + "]"
    if renderer is None:
        return bar
    return renderer.paint(bar, _stat_color(stat, clamped))


def render_pet(pet: Pet) -> str:
    profile = content.SPECIES[pet.species]
    return profile.faces.get(pet.mood.value, "?")


def render_status(pet: Pet, renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    profile = content.SPECIES[pet.species]
    primary = content.PERSONALITIES[pet.primary].label
    if pet.secondary:
        secondary = content.PERSONALITIES[pet.secondary].label
        traits = f"{primary} + {secondary}"
    else:
        traits = primary

    mood = pet.mood.value
    mood_color = MOOD_COLORS.get(mood, "")
    lines = [
        "",
        f"  {renderer.paint(render_pet(pet), mood_color)}   "
        f"{renderer.paint(pet.name, BOLD)} the {profile.label}",
        "",
        f"  {renderer.paint('Mood', BOLD)}        : "
        f"{renderer.paint(mood.title(), mood_color)}",
        f"  {renderer.paint('Personality', BOLD)} : {traits}",
        f"  {renderer.paint('Hunger', BOLD)}      : {pet.hunger:3d}/100 "
        f"{render_bar(pet.hunger, renderer=renderer, stat='hunger')}",
        f"  {renderer.paint('Happiness', BOLD)}   : {pet.happiness:3d}/100 "
        f"{render_bar(pet.happiness, renderer=renderer, stat='happiness')}",
        f"  {renderer.paint('Energy', BOLD)}      : {pet.energy:3d}/100 "
        f"{render_bar(pet.energy, renderer=renderer, stat='energy')}",
        f"  {renderer.paint('Health', BOLD)}      : {pet.health:3d}/100 "
        f"{render_bar(pet.health, renderer=renderer, stat='health')}",
        "",
    ]
    return "\n".join(lines)


def render_menu(renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    return "\n".join(
        [
            f"  {renderer.paint('[1/f] Feed', GREEN)}    "
            f"{renderer.paint('[2/p] Play', GREEN)}    "
            f"{renderer.paint('[3/s] Sleep', GREEN)}",
            f"  {renderer.paint('[4/i] Status', CYAN)}  "
            f"{renderer.paint('[5/w] Watch', CYAN)}   "
            f"{renderer.paint('[6/q] Exit', RED)}",
            f"  {renderer.paint('[h] Help', DIM)}       "
            f"{renderer.paint('[r] Rename', DIM)}",
        ]
    )


def render_help(renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    return "\n".join(
        [
            "",
            f"  {renderer.paint('Petaverse help', BOLD)}",
            "",
            "  Actions:",
            "    1 / f / feed      Feed your companion",
            "    2 / p / play      Play together",
            "    3 / s / sleep     Let your companion rest",
            "    4 / i / status    Show the status screen",
            "    5 / w / watch     Watch a moment pass",
            "    6 / q / quit      Save and exit",
            "",
            "  Other:",
            "    h / ? / help      Show this help",
            "    r / rename        Give your companion a new name",
            "",
        ]
    )


def render_banner(renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    border = renderer.paint("+----------------------------------+", MAGENTA)
    title = renderer.paint("|            PETAVERSE             |", MAGENTA)
    return "\n".join([border, title, border])


def parse_menu_choice(raw: str) -> str | None:
    return MENU.get(raw.strip().lower())


def _snapshot_stats(pet: Pet) -> dict[str, int]:
    return {stat: getattr(pet, stat) for stat in content.STATS}


def _format_deltas(before: dict[str, int], pet: Pet) -> str:
    parts: list[str] = []
    for stat in content.STATS:
        delta = getattr(pet, stat) - before[stat]
        if delta:
            sign = "+" if delta > 0 else ""
            parts.append(f"{STAT_LABELS[stat]} {sign}{delta}")
    return "  ".join(parts)


def _scene_flavor(pet: Pet, rng: random.Random, limit: int = 2) -> tuple[str, ...]:
    """Return cosmetic scene lines without touching pet state."""
    profile = content.SPECIES[pet.species]
    pool = list(profile.flavor.get("idle", ()))
    pool.extend(profile.flavor.get("adopt", ()))
    pool.extend(f"{pet.name} {movement}." for movement in profile.movements)
    count = rng.randint(1, max(1, limit))
    return tuple(rng.sample(pool, min(count, len(pool))))


def _ask_index(
    count: int,
    prompt: str,
    input_func=None,
    output=print,
) -> int:
    input_func = input_func or input
    while True:
        raw = input_func(prompt).strip()
        if raw.isdigit() and 1 <= int(raw) <= count:
            return int(raw) - 1
        output("Please enter one of the listed numbers.")


def _ask_name(
    input_func=None,
    output=print,
    prompt: str = "Name your companion: ",
) -> str:
    input_func = input_func or input
    while True:
        try:
            return _validate_name(input_func(prompt))
        except ValueError as exc:
            output(str(exc))


def adopt(
    input_func=None,
    output=print,
    renderer: Renderer | None = None,
) -> Pet:
    """Walk the user through adopting a pet."""
    output(render_banner(renderer))
    output("\nWelcome! Let's adopt a companion.\n")

    species_keys = list(content.SPECIES)
    for index, key in enumerate(species_keys, 1):
        profile = content.SPECIES[key]
        output(f"  [{index}] {profile.label:<8} {', '.join(profile.movements[:3])}")
    species = species_keys[
        _ask_index(
            len(species_keys), "\nChoose a species: ", input_func, output
        )
    ]

    personality_keys = list(content.PERSONALITIES)
    output("\nPersonalities:")
    for index, key in enumerate(personality_keys, 1):
        profile = content.PERSONALITIES[key]
        output(f"  [{index}] {profile.label:<12} {profile.tagline}")
    primary = personality_keys[
        _ask_index(
            len(personality_keys),
            "\nChoose a primary personality: ",
            input_func,
            output,
        )
    ]

    secondary = None
    input_func = input_func or input
    answer = input_func("Add a secondary personality? [y/N] ").strip().lower()
    if answer in {"y", "yes"}:
        remaining = [key for key in personality_keys if key != primary]
        output("\nSecondary personality:")
        for index, key in enumerate(remaining, 1):
            profile = content.PERSONALITIES[key]
            output(f"  [{index}] {profile.label:<12} {profile.tagline}")
        secondary = remaining[
            _ask_index(
                len(remaining),
                "\nChoose a secondary personality: ",
                input_func,
                output,
            )
        ]

    name = _ask_name(input_func, output)
    pet = Pet(name=name, species=species, primary=primary, secondary=secondary)
    output(
        f"\nWelcome, {pet.name} the {content.SPECIES[species].label}! "
        "Take good care of them."
    )
    return pet


def run_loop(
    pet: Pet,
    rng: random.Random,
    save_path: str | Path | None = None,
    renderer: Renderer | None = None,
    input_func=None,
    output=print,
    flavor_rng: random.Random | None = None,
) -> None:
    renderer = renderer or Renderer(False)
    input_func = input_func or input
    flavor_rng = flavor_rng or random.Random()

    while True:
        output(render_status(pet, renderer))
        output(render_menu(renderer))
        try:
            raw = input_func("What would you like to do? ")
        except (EOFError, KeyboardInterrupt):
            output("\nGoodbye!")
            save_pet(pet, save_path)
            return

        choice = parse_menu_choice(raw)
        if choice is None:
            output("Sorry, I did not understand that.\n")
            continue
        if choice == "exit":
            save_pet(pet, save_path)
            output(f"\nGoodbye! {pet.name} will be waiting for you.")
            return
        if choice == "help":
            output(render_help(renderer))
            continue
        if choice == "status":
            continue
        if choice == "rename":
            output(f"\nCurrent name: {pet.name}\n")
            try:
                new_name = _ask_name(input_func, output, "New name: ")
            except (EOFError, KeyboardInterrupt):
                output("\nRename cancelled.\n")
                continue
            pet.name = new_name
            save_pet(pet, save_path)
            output(f"\n{pet.name} will answer to that name now.\n")
            continue
        if choice == "watch":
            event = events.pick_event(pet, rng)
            output(f"\n{events.apply_event(pet, event)}\n")
            flavor = _scene_flavor(pet, flavor_rng)
            if flavor:
                output(renderer.paint("  Scene:", DIM))
                for line in flavor:
                    output(f"  {renderer.paint('~ ' + line, DIM)}")
                output("")
        else:
            action = {"feed": feed, "play": play, "sleep": sleep}[choice]
            before = _snapshot_stats(pet)
            result = action(pet)
            output(f"\n{result.message}\n")
            if result.success:
                deltas = _format_deltas(before, pet)
                if deltas:
                    output(f"  {renderer.paint(deltas, DIM)}\n")
            if rng.random() < EVENT_CHANCE:
                event = events.pick_event(pet, rng)
                output(f"{events.apply_event(pet, event)}\n")
        save_pet(pet, save_path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="petaverse",
        description="A tiny persistent virtual pet for your terminal.",
    )
    parser.add_argument("--save-path", help="override the save file location")
    parser.add_argument(
        "--no-color", action="store_true", help="disable ANSI colour"
    )
    parser.add_argument(
        "--seed", type=int, default=None, help="seed the event RNG"
    )
    parser.add_argument(
        "--reset", action="store_true", help="delete the current save"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    renderer = Renderer(color=not args.no_color and _supports_color(sys.stdout))
    rng = random.Random(args.seed)
    flavor_seed = None if args.seed is None else args.seed ^ FLAVOR_SEED_SALT
    flavor_rng = random.Random(flavor_seed)

    if args.reset:
        target = Path(args.save_path) if args.save_path else get_save_path()
        try:
            target.unlink()
            print(f"Deleted save at {target}.")
        except FileNotFoundError:
            print("There is no save file to reset.")
        except OSError as exc:
            print(f"Could not reset the save: {exc}")
            return 1

    pet = load_pet(args.save_path)
    if pet is None:
        try:
            pet = adopt(renderer=renderer)
        except (EOFError, KeyboardInterrupt):
            print("\nAdoption cancelled. See you next time!")
            return 0
        save_pet(pet, args.save_path)
    else:
        result = simulate(pet)
        for message in result.messages:
            print(message)
        if result.elapsed_hours > 0:
            greeting = events.greeting_on_return(pet)
            if greeting:
                print(greeting)
        save_pet(pet, args.save_path)

    try:
        run_loop(
            pet,
            rng,
            save_path=args.save_path,
            renderer=renderer,
            flavor_rng=flavor_rng,
        )
    except (EOFError, KeyboardInterrupt):
        save_pet(pet, args.save_path)
        print("\nGoodbye!")
    return 0
