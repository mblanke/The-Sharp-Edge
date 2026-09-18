"""evalkit on the command line.

    evalkit harvest  --golden tests/golden_questions.json
    evalkit promote  --golden tests/golden_questions.json [--write]
    evalkit ratchet  --golden tests/golden_questions.json \
                     --baseline tests/retrieval_baseline.json [--write-baseline]

Adapters are named as `module:Class` so the harness can be pointed at another corpus
without editing it. The defaults are this app's (`app.eval_adapters`), so inside the repo
the commands above are enough.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import sys
from pathlib import Path

from .harvest import harvest
from .harvest import render as render_harvest
from .promote import promote_from
from .promote import render as render_promotion
from .ratchet import (
    DEFAULT_MIN_HIT_RATE,
    DEFAULT_TOP_K,
    baseline_payload,
    evaluate,
    full_report,
    load_baseline,
    load_golden,
    regressions,
    summarise,
)
from .types import CoverageUnavailable

DEFAULT_SHELF = "app.eval_adapters:AtlasShelf"
DEFAULT_RETRIEVER = "app.eval_adapters:AtlasRetriever"
DEFAULT_MESSAGES = "app.eval_adapters:DbMessages"
DEFAULT_TOKENIZER = "app.services.lexical:tokenize"


def load(ref: str):
    """`package.module:Name` → the object. Nothing is imported until it is asked for."""
    if ":" not in ref:
        raise SystemExit(f"expected module:Name, got {ref!r}")
    module_name, attr = ref.split(":", 1)
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:  # pragma: no cover - environment-specific
        raise SystemExit(f"cannot import {module_name}: {exc}") from exc
    try:
        return getattr(module, attr)
    except AttributeError as exc:
        raise SystemExit(f"{module_name} has no {attr}") from exc


async def _harvest(args) -> int:
    source = load(args.messages)()
    shelf = load(args.shelf)()
    tokenize = load(args.tokenizer)
    clusters, hint = await harvest(source, shelf, tokenize, min_cluster=args.min_cluster, limit=args.limit)
    print(render_harvest(clusters, hint))
    return 0


async def _promote(args) -> int:
    golden_path = Path(args.golden)
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    existing = {q["q"].lower() for q in golden["questions"]}
    result = await promote_from(load(args.messages)(), load(args.shelf)(), existing)
    print(render_promotion(result))
    if args.write and result.candidates:
        golden["questions"].extend(result.candidates)
        golden_path.write_text(json.dumps(golden, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nwrote {len(result.candidates)} questions → {golden_path}")
        print("now re-record the baseline on purpose: evalkit ratchet --write-baseline")
    return 0


async def _ratchet(args) -> int:
    golden_path = Path(args.golden)
    baseline_path = Path(args.baseline) if args.baseline else None
    golden = load_golden(golden_path.read_text(encoding="utf-8"))
    retriever = load(args.retriever)()
    try:
        rows = await evaluate(golden, load(args.shelf)(), retriever, top_k=args.top_k)
    except CoverageUnavailable as exc:
        print(f"skipped: {exc}", file=sys.stderr)
        return 2

    print(full_report(rows))
    summary = summarise(rows)

    if args.write_baseline:
        if baseline_path is None:
            raise SystemExit("--write-baseline needs --baseline")
        baseline_path.write_text(json.dumps(baseline_payload(rows), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nwrote baseline → {baseline_path}")
        return 0

    failed = False
    if baseline_path and baseline_path.exists():
        regressed = regressions(rows, load_baseline(baseline_path.read_text(encoding="utf-8")))
        if regressed:
            failed = True
            print("\nquestions that used to work and no longer do:", file=sys.stderr)
            for q in regressed:
                print(f"  {q}", file=sys.stderr)
    if summary.rate < args.min_hit_rate:
        failed = True
        print(
            f"\nhit rate over reachable questions {summary.rate:.0%} is below the "
            f"{args.min_hit_rate:.0%} floor",
            file=sys.stderr,
        )
    return 1 if failed else 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="evalkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shelf", default=DEFAULT_SHELF, help="module:Class resolving paths to book ids")
    sub = ap.add_subparsers(dest="command", required=True)

    h = sub.add_parser("harvest", help="propose golden questions from the conversation log")
    h.add_argument("--messages", default=DEFAULT_MESSAGES)
    h.add_argument("--tokenizer", default=DEFAULT_TOKENIZER)
    h.add_argument("--min-cluster", type=int, default=1)
    h.add_argument("--limit", type=int, default=40)
    h.set_defaults(run=_harvest)

    p = sub.add_parser("promote", help="turn thumbs-up answers into golden questions")
    p.add_argument("--golden", required=True)
    p.add_argument("--messages", default=DEFAULT_MESSAGES)
    p.add_argument("--write", action="store_true", help="append new questions to the golden set")
    p.set_defaults(run=_promote)

    r = sub.add_parser("ratchet", help="measure retrieval against the golden set")
    r.add_argument("--golden", required=True)
    r.add_argument("--baseline")
    r.add_argument("--retriever", default=DEFAULT_RETRIEVER)
    r.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    r.add_argument("--min-hit-rate", type=float, default=DEFAULT_MIN_HIT_RATE)
    r.add_argument("--write-baseline", action="store_true", help="re-record the baseline (do this on purpose)")
    r.set_defaults(run=_ratchet)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return asyncio.run(args.run(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
