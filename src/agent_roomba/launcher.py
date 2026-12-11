"""Windows-friendly entry: no args → open localhost dashboard."""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    # Double-click / Start Menu: open the console UI
    if not args:
        args = ["dashboard"]
    from agent_roomba.cli import main as cli_main

    return cli_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
