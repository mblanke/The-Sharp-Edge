"""The retrieval ratchet: a per-question record that only moves one way.

A single hit rate lets one regression hide behind one unrelated improvement, so the
baseline is per question: a question that was a HIT may never become a MISS. The rate is
kept as a floor over *reachable* questions only, because a question about a book nobody
owns is a shelf gap, not a retrieval failure — counting it would push the team to tune
retrieval for a book that is not there.
"""

from __future__ import annotations

import json

from .types import CoverageUnavailable, Retriever, Row, Shelf, Summary

DEFAULT_TOP_K = 8
DEFAULT_MIN_HIT_RATE = 0.5

BASELINE_COMMENT = (
    "Per-question outcomes from the last deliberate recording. CI asserts no HIT becomes "
    "a MISS. Re-record on purpose and commit the diff."
)


async def evaluate(
    golden: list[dict],
    shelf: Shelf,
    retriever: Retriever,
    *,
    top_k: int = DEFAULT_TOP_K,
    close: bool = True,
) -> list[Row]:
    """Classify every golden question as HIT, MISS or ABSENT.

    Raises `CoverageUnavailable` when the shelf cannot say what is indexed — without that
    a shelf gap is indistinguishable from a retrieval failure, and every question would
    be reported as a MISS for a reason that has nothing to do with retrieval.
    """
    indexed = await shelf.indexed_ids()
    if not indexed:
        raise CoverageUnavailable("the shelf reported nothing indexed; cannot tell MISS from ABSENT")

    try:
        rows: list[Row] = []
        for item in golden:
            want = set(item["expect_any"])
            chunks = await retriever.retrieve(item["q"], top_k=top_k)
            got_ids = [g for g in (shelf.resolve(str(c.get("source_path") or "")) for c in chunks) if g]

            if want & set(got_ids):
                outcome = "HIT"
            elif not (want & indexed):
                outcome = "ABSENT"
            else:
                outcome = "MISS"

            rows.append(Row(q=item["q"], outcome=outcome, want=sorted(want), got=list(dict.fromkeys(got_ids))[:4]))
        return rows
    finally:
        if close:
            await retriever.aclose()


def summarise(rows: list[Row]) -> Summary:
    return Summary(
        hits=sum(1 for r in rows if r.outcome == "HIT"),
        misses=sum(1 for r in rows if r.outcome == "MISS"),
        absent=sum(1 for r in rows if r.outcome == "ABSENT"),
    )


def regressions(rows: list[Row], baseline: dict[str, str]) -> list[str]:
    """Questions that used to work and no longer do. The only assertion with teeth."""
    return [r.q for r in rows if baseline.get(r.q) == "HIT" and r.outcome == "MISS"]


def report(rows: list[Row]) -> str:
    mark = {"HIT": "✓", "MISS": "✗", "ABSENT": "·"}
    lines = []
    for r in rows:
        line = f"  {mark[r.outcome]} {r.q}"
        if r.outcome == "MISS":
            line += f"\n      wanted {r.want} · got {r.got}"
        elif r.outcome == "ABSENT":
            line += f"\n      not on the shelf: {r.want}"
        lines.append(line)
    return "\n".join(lines)


def full_report(rows: list[Row]) -> str:
    s = summarise(rows)
    out = [
        f"retrieval eval — {s.hits}/{s.reachable} reachable ({s.rate:.0%})"
        f" · {s.absent} absent from the shelf",
        report(rows),
    ]
    gaps = [r for r in rows if r.outcome == "ABSENT"]
    if gaps:
        out.append("\n  shelf gaps (ingest these, don't tune retrieval for them):")
        for r in gaps:
            out.append(f"    {r.q} → {r.want}")
    return "\n".join(out)


def baseline_payload(rows: list[Row]) -> dict:
    return {"comment": BASELINE_COMMENT, "outcomes": {r.q: r.outcome for r in rows}}


def load_golden(text: str) -> list[dict]:
    return json.loads(text)["questions"]


def load_baseline(text: str) -> dict[str, str]:
    return json.loads(text)["outcomes"]
