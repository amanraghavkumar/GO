"""Command-line / module entry point.

    gameorbit                 # open the dashboard
    gameorbit snake           # play one game, no dashboard
    gameorbit play snake      # same, explicit
    gameorbit list            # show every available game id
"""

from __future__ import annotations

import sys

from gameorbit import UnknownGameError, launch, list_games


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if args and args[0] in {"-h", "--help", "help"}:
        print(__doc__.strip())
        return 0

    if args and args[0] in {"-V", "--version"}:
        from gameorbit import __version__

        print(__version__)
        return 0

    if args and args[0] == "list":
        games = list_games()
        print("\n".join(games) if games else "No games found.")
        return 0

    if args and args[0] == "play":
        args = args[1:]
        if not args:
            print("usage: gameorbit play <game-id>", file=sys.stderr)
            return 2

    if args:
        # Anything left is treated as a game id: run it, skip the dashboard.
        try:
            launch(args[0])
        except UnknownGameError as exc:
            print(exc.args[0], file=sys.stderr)
            return 2
        return 0

    launch()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())