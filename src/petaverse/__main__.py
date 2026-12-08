"""Allow ``python -m petaverse`` to launch the game."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
