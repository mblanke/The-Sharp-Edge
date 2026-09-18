#!/usr/bin/env python
"""Turn rated answers into golden eval questions.

A thin wrapper; the promotion rule itself is `evalkit` (see evalkit/promote.py for why a
thumbs up is the label a harvest cannot supply). Equivalent to:

    uv run evalkit promote --golden tests/golden_questions.json [--write]
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from evalkit.cli import main  # noqa: E402

GOLDEN = HERE.parent / "tests" / "golden_questions.json"

if __name__ == "__main__":
    raise SystemExit(main(["promote", "--golden", str(GOLDEN), *sys.argv[1:]]))
