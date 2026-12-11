"""Presentation theme: palette, terminal width, and ASCII layout helpers.

CLI-presentation only. Never imports game-logic modules.
"""

from __future__ import annotations

import shutil
import textwrap
from dataclasses import dataclass

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
ACCENT = "\033[36m"   # cyan — section accents
POSITIVE = "\033[32m" # green
WARNING = "\033[33m"  # yellow
DANGER = "\033[31m"   # red
TITLE = "\033[1m"

DEFAULT_WIDTH = 80
MIN_WIDTH = 60
MAX_WIDTH = 92
GUTTER = 2


@dataclass(frozen=True)
class Theme:
    color: bool = True
    width: int = DEFAULT_WIDTH


def terminal_width(default: int = DEFAULT_WIDTH) -> int:
    try:
        columns = shutil.get_terminal_size((default, 24)).columns
    except (OSError, AttributeError):
        columns = default
    if not columns:
        columns = default
    return max(MIN_WIDTH, min(MAX_WIDTH, columns))


def current_theme(color: bool = True) -> Theme:
    return Theme(color=color, width=terminal_width())


def paint(text: str, code: str, theme: Theme) -> str:
    if not theme.color or not code:
        return text
    return f"{code}{text}{RESET}"


def rule(char: str = "-", theme: Theme | None = None) -> str:
    theme = theme or Theme()
    return char * theme.width


def border(char: str = "-", theme: Theme | None = None) -> str:
    theme = theme or Theme()
    inner = theme.width - 2
    if inner < 1:
        inner = 1
    return "+" + char * inner + "+"


def fit(text: str, width: int) -> str:
    if len(text) >= width:
        return text[:width]
    return text + " " * (width - len(text))


def wrap(text: str, width: int) -> list[str]:
    width = max(10, int(width))
    wrapped = textwrap.wrap(text, width=width)
    return wrapped if wrapped else [""]


def boxed(lines: list[str], theme: Theme, title: str | None = None) -> list[str]:
    """Return ASCII box lines (top, rows, bottom) for a list of inner lines."""
    width = theme.width
    inner = width - 2
    out = [border("-", theme)]
    if title:
        t = f" {title} "
        pad = inner - len(t)
        if pad < 0:
            pad = 0
        out.append("|" + t + " " * pad + "|")
    for line in lines:
        out.append(_cell(line, inner, theme))
    out.append(border("-", theme))
    return out


def _cell(text: str, inner: int, theme: Theme) -> str:
    visible = len(text)
    pad = inner - visible
    if pad < 0:
        pad = 0
    return "|" + text + " " * pad + "|"


def paint_cell(text: str, code: str, inner: int, theme: Theme) -> str:
    return _cell(paint(text, code, theme), inner, theme)
