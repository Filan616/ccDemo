"""Agent harness entry point: python -m agent.main"""
from __future__ import annotations

import asyncio
import sys


def main() -> None:
    from agent.cli.repl import repl
    try:
        asyncio.run(repl())
    except KeyboardInterrupt:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
