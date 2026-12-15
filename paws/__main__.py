"""Allow running Paws via `python -m paws`."""

from __future__ import annotations

import sys

from paws.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
