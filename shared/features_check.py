#!/usr/bin/env python3
"""Hold `shared/features.toml` to the repository it describes.

The fixtures pin three implementations to the same answers, case for case. They cannot
say anything about a feature that was never ported at all — a module with no Swift twin
has no fixture to go red. This closes that gap: every feature names the file that carries
it on each surface and the fixtures that pin it, and this script fails when a claim stops
being true.

    python shared/features_check.py            # verify
    python shared/features_check.py --list     # print the matrix

Stdlib only, so CI can run it with no install step — but `tomllib` means Python 3.11+.
The project is 3.12 (CLAUDE.md §3); on a Mac whose `python3` is still the system 3.9, run
it with the API venv: `api/.venv/bin/python shared/features_check.py`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - depends on the interpreter
    raise SystemExit(
        f"features_check needs Python 3.11+ for tomllib; this is {sys.version.split()[0]}.\n"
        "Try: api/.venv/bin/python shared/features_check.py"
    ) from None

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "shared" / "features.toml"
FIXTURES = REPO / "shared" / "fixtures"
SURFACES = ("api", "web", "ios")


def load() -> list[dict]:
    with MANIFEST.open("rb") as fh:
        return tomllib.load(fh).get("feature", [])


def check(features: list[dict]) -> list[str]:
    problems: list[str] = []

    seen_ids: set[str] = set()
    claimed: dict[str, str] = {}

    for f in features:
        fid = f.get("id")
        if not fid:
            problems.append("a feature has no id")
            continue
        if fid in seen_ids:
            problems.append(f"{fid}: declared twice")
        seen_ids.add(fid)

        if not f.get("title"):
            problems.append(f"{fid}: no title")

        present = [s for s in SURFACES if f.get(s)]
        if not present:
            problems.append(f"{fid}: claims no surface at all")

        for surface in present:
            path = REPO / f[surface]
            if not path.exists():
                problems.append(f"{fid}: {surface} claims {f[surface]}, which does not exist")

        missing = [s for s in SURFACES if not f.get(s)]
        gap = (f.get("parity_gap") or "").strip()
        if missing and not gap:
            problems.append(
                f"{fid}: no {', '.join(missing)} port and no parity_gap saying why. "
                "Write the port, or write down what its absence costs."
            )
        if gap and not missing:
            problems.append(f"{fid}: has a parity_gap but is on all three surfaces — delete the note")
        if gap and len(gap) < 40:
            problems.append(f"{fid}: parity_gap is too short to be a reason")

        for name in f.get("fixtures", []):
            if not (FIXTURES / f"{name}.json").exists():
                problems.append(f"{fid}: names fixture {name}, which is not in shared/fixtures")
            elif name in claimed:
                problems.append(f"{fid}: fixture {name} is already claimed by {claimed[name]}")
            else:
                claimed[name] = fid

        ref = f.get("reference")
        if ref and ref not in SURFACES:
            problems.append(f"{fid}: reference surface {ref!r} is not one of {SURFACES}")
        if ref and not f.get(ref):
            problems.append(f"{fid}: reference surface {ref} is not one of its own surfaces")

    on_disk = {p.stem for p in FIXTURES.glob("*.json")}
    orphans = sorted(on_disk - set(claimed))
    for name in orphans:
        problems.append(
            f"fixture {name} belongs to no feature. Add it to shared/features.toml — an "
            "unclaimed fixture is arithmetic nobody has said which surfaces must agree on."
        )

    return problems


def matrix(features: list[dict]) -> str:
    width = max((len(f.get("id", "")) for f in features), default=8)
    lines = [f"{'feature'.ljust(width)}  api  web  ios  fixtures"]
    for f in features:
        cells = "".join("   ✓ " if f.get(s) else "   · " for s in SURFACES)
        lines.append(f"{f.get('id', '?').ljust(width)} {cells} {len(f.get('fixtures', []))}")
    full = [f for f in features if all(f.get(s) for s in SURFACES)]
    lines.append("")
    lines.append(f"{len(full)}/{len(features)} features on all three surfaces; "
                 f"{sum(len(f.get('fixtures', [])) for f in features)} fixtures claimed")
    for f in features:
        gap = (f.get("parity_gap") or "").strip()
        if gap:
            lines.append(f"\n{f['id']} — {' '.join(gap.split())}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="print the surface matrix and the recorded gaps")
    args = ap.parse_args(argv)

    features = load()
    if args.list:
        print(matrix(features))
        return 0

    problems = check(features)
    if problems:
        print("shared/features.toml does not match the repository:", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        return 1
    full = sum(1 for f in features if all(f.get(s) for s in SURFACES))
    print(f"features in step ({len(features)} features, {full} on all three surfaces)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
