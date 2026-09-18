#!/usr/bin/env python
"""Propose golden eval questions from the questions actually asked.

A thin wrapper; the harness itself is `evalkit` (see evalkit/harvest.py for why this
proposes rather than fills in expectations). Equivalent to:

    uv run evalkit harvest [--min-cluster 1] [--limit 40]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evalkit.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(["harvest", *sys.argv[1:]]))
