"""The interactive terminal experience."""

from __future__ import annotations

import argparse
import os
import random
import sys
from pathlib import Path

from . import content, events, minigame, story
from .actions import (
    feed,
    is_asleep,
    play,
    refresh_sleep,
    rest,
    sleep,
    sleep_remaining_minutes,
    wake,
)
from .economy import buy, use_item
from .pet import Pet, _validate_name, utcnow
from .simulation import simulate
from .storage import get_save_path, load_pet, save_pet
from . import theme
from .theme import Theme, current_theme, border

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

CONDITION_COLORS = {
    "healthy": GREEN,
    "unwell": YELLOW,
    "sick": RED,
}


def _condition_color(condition: str) -> str:
    return CONDITION_COLORS.get(condition, "")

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
    "7": "rest",
    "t": "rest",
    "rest": "rest",
    "tend": "rest",
    "8": "game",
    "g": "game",
    "game": "game",
    "9": "shop",
    "b": "shop",
    "shop": "shop",
    "bag": "inventory",
    "inventory": "inventory",
    "v": "inventory",
    "n": "notebook",
    "notebook": "notebook",
    "k": "wake",
    "wake": "wake",
    "h": "help",
    "?": "help",
    "help": "help",
    "r": "rename",
    "rename": "rename",
}

ACTIVITY_LABELS = {
    "chase": "Chase",
    "cuddle": "Cuddle",
    "explore": "Explore",
    "trick": "Trick",
    "snack": "Snack",
    "nap": "Nap",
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


def render_portrait(pet: Pet) -> tuple[str, ...]:
    """Multi-line ASCII portrait for the pet's mood, with a face fallback."""
    profile = content.SPECIES[pet.species]
    portraits = profile.portraits or {}
    lines = portraits.get(pet.mood.value) or portraits.get("happy") or ()
    if lines:
        return tuple(lines)
    return (profile.faces.get(pet.mood.value, "?"),)


def _box_cell(text: str, inner: int) -> str:
    return f"| {text.ljust(inner)} |"


def _box_split(left: str, right: str, inner: int) -> str:
    """One box row: a short left cell (portrait) plus padded right text."""
    gap = 2
    right_w = max(1, inner - len(left) - gap - 2)
    return f"| {left}{' ' * gap}{right.ljust(right_w)} |"


def render_status(pet: Pet, renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    thm = current_theme(color=renderer.color)
    width = thm.width
    inner = max(12, width - 4)
    profile = content.SPECIES[pet.species]
    primary = content.PERSONALITIES[pet.primary].label
    traits = (
        f"{primary} + {content.PERSONALITIES[pet.secondary].label}"
        if pet.secondary
        else primary
    )

    mood = pet.mood.value
    mood_color = MOOD_COLORS.get(mood, "")
    condition_color = _condition_color(pet.condition)

    bars = {
        stat: render_bar(getattr(pet, stat), renderer=renderer, stat=stat)
        for stat in ("bond", "hunger", "happiness", "energy", "health")
    }

    portrait = list(render_portrait(pet))
    while len(portrait) < 3:
        portrait.append("")

    lines = ["", border("-", thm)]
    name_line = f"{renderer.paint(pet.name, BOLD)} the {profile.label}"
    lines.append(_box_split(portrait[0], f"{name_line}", inner))
    for extra in portrait[1:]:
        lines.append(_box_split(extra, "", inner))
    lines.append(
        _box_cell(
            f"{renderer.paint('Mood', BOLD)}:        {renderer.paint(mood.title(), mood_color)}",
            inner,
        )
    )
    lines.append(_box_cell(f"{renderer.paint('Personality', BOLD)}: {traits}", inner))
    lines.append(
        _box_cell(
            f"{renderer.paint('Level', BOLD)}: {pet.level:>3}  "
            f"{renderer.paint('Stage', BOLD)}: {pet.stage().title()}  "
            f"{renderer.paint('XP', BOLD)}: {pet.xp}",
            inner,
        )
    )
    lines.append(
        _box_cell(
            f"{renderer.paint('Condition', BOLD)}: "
            f"{renderer.paint(pet.condition.title(), condition_color)}",
            inner,
        )
    )
    lines.append(
        _box_cell(
            f"{renderer.paint('Coins', BOLD)}: {pet.coins}   "
            f"{renderer.paint('Bond', BOLD)}: {pet.bond:3d}/100  {bars['bond']}",
            inner,
        )
    )
    lines.append(
        _box_cell(
            f"{renderer.paint('Hunger', BOLD)}: {pet.hunger:3d}/100  {bars['hunger']}",
            inner,
        )
    )
    lines.append(
        _box_cell(
            f"{renderer.paint('Happiness', BOLD)}: {pet.happiness:3d}/100  {bars['happiness']}",
            inner,
        )
    )
    lines.append(
        _box_cell(
            f"{renderer.paint('Energy', BOLD)}: {pet.energy:3d}/100  {bars['energy']}",
            inner,
        )
    )
    lines.append(
        _box_cell(
            f"{renderer.paint('Health', BOLD)}: {pet.health:3d}/100  {bars['health']}",
            inner,
        )
    )
    if is_asleep(pet):
        minutes = sleep_remaining_minutes(pet)
        lines.append(
            _box_cell(
                f"{renderer.paint('Sleep', BOLD)}: asleep, "
                f"{minutes // 60}h {minutes % 60:02d}m remaining",
                inner,
            )
        )
    lines.append(border("-", thm))
    lines.append("")
    return "\n".join(lines)


def render_menu(renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    thm = current_theme(color=renderer.color)
    inner = max(20, thm.width - 4)

    def col(left: str, right: str) -> str:
        gap = 4
        right_w = max(1, inner - len(left) - gap - 2)
        return f"  {left}{' ' * gap}{right.ljust(right_w)}"

    sections = [
        (
            renderer.paint("CARE", BOLD),
            [
                col(renderer.paint("[1/f] Feed", GREEN), renderer.paint("[2/p] Play", GREEN)),
                col(renderer.paint("[3/s] Sleep", GREEN), renderer.paint("[7/t] Rest", GREEN)),
            ],
        ),
        (
            renderer.paint("EXPLORE", BOLD),
            [
                col(renderer.paint("[5/w] Watch", CYAN), renderer.paint("[8/g] Game", MAGENTA)),
            ],
        ),
        (
            renderer.paint("MANAGE", BOLD),
            [
                col(renderer.paint("[4/i] Status", CYAN), renderer.paint("[9/b] Shop", MAGENTA)),
                col(renderer.paint("[v] Bag", MAGENTA), renderer.paint("[n] Notebook", DIM)),
                col(renderer.paint("[k] Wake", DIM), renderer.paint("[h] Help", DIM)),
                f"  {renderer.paint('[r] Rename', DIM)}",
                f"  {renderer.paint('[6/q] Exit', RED)}",
            ],
        ),
    ]

    lines = [""]
    for title, rows in sections:
        lines.append(title)
        lines.extend(rows)
        lines.append("")
    return "\n".join(lines)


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
            "    7 / t / rest      Rest and recover health",
            "    8 / g / game      Play the activity mini-game",
            "    9 / b / shop      Buy treats, toys, and comforts",
            "    v / bag           Open your inventory",
            "",
            "  Other:",
            "    n / notebook      Review confirmed likes and dislikes",
            "    k / wake          Wake your companion early",
            "    h / ? / help      Show this help",
            "    r / rename        Give your companion a new name",
            "",
        ]
    )


def render_banner(renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    thm = current_theme(color=renderer.color)
    width = thm.width
    inner = width - 2
    title = " PETAVERSE "
    if len(title) >= inner:
        title_line = title[:inner]
    else:
        pad = inner - len(title)
        left = pad // 2
        right = pad - left
        title_line = " " * left + title + " " * right
    top = border("-", thm)
    mid = "|" + renderer.paint(title_line, MAGENTA) + "|"
    return "\n".join([top, mid, border("-", thm)])


def render_shop(pet: Pet, renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    thm = current_theme(color=renderer.color)
    width = thm.width
    inner = max(20, width - 4)
    desc_w = max(20, inner - 22)
    inventory = pet.inventory if isinstance(pet.inventory, dict) else {}

    lines = [
        "",
        f"  {renderer.paint('Coins', BOLD)}: {pet.coins}",
        "",
        renderer.paint("  Shop", MAGENTA),
        "",
    ]
    for index, (item_id, item) in enumerate(content.ITEMS.items(), 1):
        owned = int(inventory.get(item_id, 0))
        price = int(item["price"])
        affordable = price <= pet.coins or owned > 0
        tag = ""
        if not affordable:
            tag = renderer.paint("  (too pricey)", DIM)
        lines.append(
            f"  [{index}] {item['label']:<12} {price:>4} coins"
            f"{'  (owned x' + str(owned) + ')' if owned else ''}{tag}"
        )
        for chunk in theme.wrap(item["description"], desc_w):
            lines.append(f"         {chunk}")
    lines.extend(["", "  [0] Back", ""])
    return "\n".join(lines)


def run_shop(pet: Pet, input_func, output, renderer: Renderer | None = None) -> None:
    items = list(content.ITEMS)
    while True:
        output(render_shop(pet, renderer))
        raw = input_func("Buy which item? (0 to go back) ").strip().lower()
        if raw in {"0", "", "q", "b", "back"}:
            return
        if not raw.isdigit() or not 1 <= int(raw) <= len(items):
            output("Please enter one of the listed numbers.\n")
            continue
        result = buy(pet, items[int(raw) - 1])
        output(f"{result.message}\n")


def render_inventory(pet: Pet, renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    thm = current_theme(color=renderer.color)
    width = thm.width
    inner = max(20, width - 4)
    inventory = pet.inventory if isinstance(pet.inventory, dict) else {}
    owned = [
        (item_id, int(count))
        for item_id, count in inventory.items()
        if int(count) > 0 and item_id in content.ITEMS
    ]
    if not owned:
        return f"\n  {renderer.paint('Your bag is empty.', DIM)}\n"

    groups: dict[str, list[tuple[str, int]]] = {}
    for item_id, count in owned:
        kind = content.ITEMS[item_id].get("kind", "other")
        groups.setdefault(kind, []).append((item_id, count))
    order = ["consumable", "permanent", "cosmetic", "other"]

    lines = ["", f"  {renderer.paint('Bag', BOLD)} ({len(owned)} item(s))", ""]
    for kind in order:
        if kind not in groups:
            continue
        lines.append(renderer.paint(f"  {kind.title()}", BOLD))
        for item_id, count in groups[kind]:
            item = content.ITEMS[item_id]
            tag = "usable" if item.get("kind") == "consumable" else "passive"
            lines.append(
                f"     {item['label']:<14} x{count}  ({tag})"
            )
        lines.append("")
    lines.append("  [0] Back")
    lines.append("")
    return "\n".join(lines)


def run_inventory(pet: Pet, input_func, output, renderer: Renderer | None = None) -> None:
    inventory = pet.inventory if isinstance(pet.inventory, dict) else {}
    while True:
        owned = [
            (item_id, int(count))
            for item_id, count in inventory.items()
            if int(count) > 0 and item_id in content.ITEMS
        ]
        if not owned:
            output(render_inventory(pet, renderer))
            return
        output(render_inventory(pet, renderer))
        raw = input_func("Use which item? (0 to go back) ").strip().lower()
        if raw in {"0", "", "q", "b", "back"}:
            return
        if not raw.isdigit() or not 1 <= int(raw) <= len(owned):
            output("Please enter one of the listed numbers.\n")
            continue
        item_id = owned[int(raw) - 1][0]
        item = content.ITEMS[item_id]
        if item.get("kind") != "consumable":
            output(f"{item['label']}: {item['description']}\n")
            continue
        result = use_item(pet, item_id)
        output(f"{result.message}\n")


def render_notebook(pet: Pet, renderer: Renderer | None = None) -> str:
    renderer = renderer or Renderer(False)
    notebook = pet.notebook if isinstance(pet.notebook, dict) else {}
    counts = notebook.get("counts", {})
    if not isinstance(counts, dict):
        counts = {}

    def dots(activity):
        entry = counts.get(activity, {})
        if not isinstance(entry, dict):
            entry = {}
        positive = int(entry.get("positive", 0))
        negative = int(entry.get("negative", 0))
        total = min(3, max(positive, negative))
        filled = min(3, positive)
        return "*" * filled + "-" * (total - filled)

    likes = [
        ACTIVITY_LABELS.get(activity, activity)
        for activity in content.ACTIVITIES
        if int((counts.get(activity) or {}).get("positive", 0)) >= 2
    ]
    dislikes = [
        ACTIVITY_LABELS.get(activity, activity)
        for activity in content.ACTIVITIES
        if int((counts.get(activity) or {}).get("negative", 0)) >= 2
    ]
    learning = [
        (activity, counts.get(activity, {}))
        for activity in content.ACTIVITIES
        if activity in counts
    ]

    lines = ["", f"  {renderer.paint(pet.name + chr(39) + 's notebook', BOLD)}", ""]
    if learning:
        lines.append(renderer.paint("  Learning", BOLD))
        for activity, entry in learning:
            if not isinstance(entry, dict):
                entry = {}
            pos = int(entry.get("positive", 0))
            neg = int(entry.get("negative", 0))
            lines.append(
                f"    {ACTIVITY_LABELS.get(activity, activity):<10} {dots(activity)} "
                f"(+{pos}/-{neg})"
            )
        lines.append("")
    if likes:
        lines.append(f"  {renderer.paint('Likes', GREEN)}: {', '.join(likes)}")
    if dislikes:
        lines.append(f"  {renderer.paint('Dislikes', RED)}: {', '.join(dislikes)}")
    if not likes and not dislikes and not learning:
        lines.append("  Nothing confirmed yet. Play together to learn preferences.")
    lines.append("")
    return "\n".join(lines)


def run_minigame(
    pet: Pet,
    rng: random.Random,
    input_func,
    output,
    renderer: Renderer | None = None,
    now=None,
) -> bool:
    renderer = renderer or Renderer(False)
    now = now or utcnow()
    allowed, reason = minigame.can_play(pet, now)
    if not allowed:
        output(f"\n{reason}\n")
        return False

    offered = minigame.offer(pet, rng)
    hint = minigame.hint_for(pet, rng)

    rows = []
    if hint:
        rows.append(renderer.paint(f"  Hint: {hint}", DIM))
    rows.append(f"  {pet.name} is choosing what to do...")
    for index, activity in enumerate(offered, 1):
        rows.append(f"  [{index}] {ACTIVITY_LABELS.get(activity, activity)}")

    chosen = _ask_index(len(offered), "Pick an activity: ", input_func, output)
    result = minigame.resolve(pet, offered[chosen], rng, now)

    rows.append("")
    rows.append(f"  {result.message}")
    output("")
    round_theme = Theme(color=renderer.color)
    for line in theme.boxed(rows, round_theme, f"{pet.name}'s round"):
        output(line)
    output("")
    return result.success


def _maybe_story(
    pet: Pet,
    rng: random.Random,
    renderer: Renderer,
    output,
    now=None,
    allow_epilogue: bool = True,
) -> int | None:
    now = now or utcnow()
    beat = story.due_beat(pet, now)
    if beat is None or (beat == 5 and not allow_epilogue):
        return None
    line = story.advance(pet, now, rng)
    if line is None:
        return None
    output("")
    output(renderer.paint(f"  Chapter {beat}", BOLD))
    output("")
    story_theme = Theme(color=renderer.color)
    for line in theme.boxed([line], story_theme):
        output(line)
    output("")
    if beat == 4:
        story.mark_read(pet, 4)
    return beat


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
        portrait_line = (profile.portraits or {}).get(
            "happy", (profile.faces.get("happy", "?"),)
        )[0]
        output(
            f"  [{index}] {profile.label:<8} {portrait_line}  "
            f"{', '.join(profile.movements[:3])}"
        )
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
    pet.energy = content.ADOPTION_ENERGY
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
    allow_epilogue: bool = True,
) -> None:
    renderer = renderer or Renderer(False)
    input_func = input_func or input
    flavor_rng = flavor_rng or random.Random()
    last_level = pet.level

    while True:
        sleep_result = refresh_sleep(pet, utcnow())
        if sleep_result is not None and sleep_result.success:
            output(f"\n{sleep_result.message}\n")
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
        elif choice == "game":
            run_minigame(pet, rng, input_func, output, renderer)
        elif choice == "shop":
            run_shop(pet, input_func, output, renderer)
        elif choice == "inventory":
            run_inventory(pet, input_func, output, renderer)
        elif choice == "notebook":
            output(render_notebook(pet, renderer))
            continue
        elif choice == "wake":
            result = wake(pet)
            output(f"\n{result.message}\n")
        else:
            action = {
                "feed": feed,
                "play": play,
                "sleep": sleep,
                "rest": rest,
            }[choice]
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
        beat = _maybe_story(
            pet, rng, renderer, output, allow_epilogue=allow_epilogue
        )
        if beat == 4:
            allow_epilogue = False
        if pet.level > last_level:
            output(f"  {renderer.paint(f'Level up to {pet.level}!', BOLD)}\n")
            last_level = pet.level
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

    startup_beat = _maybe_story(pet, rng, renderer, print)

    try:
        run_loop(
            pet,
            rng,
            save_path=args.save_path,
            renderer=renderer,
            flavor_rng=flavor_rng,
            allow_epilogue=startup_beat != 4,
        )
    except (EOFError, KeyboardInterrupt):
        save_pet(pet, args.save_path)
        print("\nGoodbye!")
    return 0
