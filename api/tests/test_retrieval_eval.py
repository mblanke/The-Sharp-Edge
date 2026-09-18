"""Retrieval quality against the LIVE Atlas rag-api.

Skipped unless RAG_EVAL=1 (needs the tailnet and a populated references_v2). The
classification, the ratchet and the report live in `evalkit` and are tested against fakes
in tests/test_evalkit.py, which runs everywhere — this file is only the live wiring.

Every question resolves to HIT, MISS or ABSENT; the ratchet is per question, not a
percentage, because a rate alone lets one regression hide behind one unrelated
improvement. See evalkit/ratchet.py for why ABSENT is excluded from the floor.
"""

import json
import os
from pathlib import Path

import pytest

from evalkit import (
    CoverageUnavailable,
    baseline_payload,
    evaluate,
    full_report,
    load_baseline,
    load_golden,
    regressions,
    summarise,
)
from evalkit.ratchet import DEFAULT_MIN_HIT_RATE

HERE = Path(__file__).parent
GOLDEN = load_golden((HERE / "golden_questions.json").read_text())
BASELINE_PATH = HERE / "retrieval_baseline.json"

MIN_HIT_RATE = DEFAULT_MIN_HIT_RATE

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(os.environ.get("RAG_EVAL") != "1", reason="live-Atlas eval; set RAG_EVAL=1"),
]


async def _rows():
    from app.eval_adapters import AtlasRetriever, AtlasShelf

    try:
        return await evaluate(GOLDEN, AtlasShelf(), AtlasRetriever())
    except CoverageUnavailable as exc:
        pytest.skip(str(exc))


async def test_retrieval_quality():
    rows = await _rows()
    print("\n" + full_report(rows))

    # Per-question ratchet: nothing that worked may quietly stop working.
    if BASELINE_PATH.exists():
        regressed = regressions(rows, load_baseline(BASELINE_PATH.read_text()))
        assert not regressed, "questions that used to work and no longer do:\n  " + "\n  ".join(regressed)

    rate = summarise(rows).rate
    assert rate >= MIN_HIT_RATE, (
        f"hit rate over reachable questions {rate:.0%} is below the {MIN_HIT_RATE:.0%} floor\n"
        f"{full_report(rows)}"
    )


@pytest.mark.skipif(
    os.environ.get("RAG_EVAL_WRITE_BASELINE") != "1",
    reason="set RAG_EVAL_WRITE_BASELINE=1 to re-record the baseline",
)
async def test_write_baseline():
    """Deliberately opt-in. Re-recording is a commit someone makes on purpose, so a
    regression can never be laundered into the baseline by a normal test run."""
    rows = await _rows()
    BASELINE_PATH.write_text(json.dumps(baseline_payload(rows), indent=2, ensure_ascii=False) + "\n")
    print(f"\nwrote baseline → {BASELINE_PATH}")
