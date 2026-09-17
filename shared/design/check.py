#!/usr/bin/env python3
"""Hold the web implementation to shared/design/{type,motion}.json.

    python shared/design/check.py        # from the repo root; exits 1 on drift

Checked today:
  * web/src/app.css `@theme` — every `--text-<name>` size, `--text-<name>--line-height`
    and `--text-<name>--letter-spacing` against type.json `scale`, and each
    `--font-<role>` names the family in type.json `families`.
  * web/src/lib/tokens.css — every duration on a line carrying a `/* verb:<name> */`
    marker against motion.json `verbs.<name>.duration_ms`, and that line names the
    verb's easing. A verb with no marker is reported, not failed (page-level verbs
    live in components). No markers at all is a failure: the check must bite.

Stdlib only, so CI can run it before anything is installed.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "shared" / "design"
APP_CSS = ROOT / "web" / "src" / "app.css"
TOKENS_CSS = ROOT / "web" / "src" / "lib" / "tokens.css"


def _norm(value: str) -> str:
    return re.sub(r"\s+", "", value.strip().lower())


def _theme_block(css: str) -> str:
    m = re.search(r"@theme[^{]*\{(.*?)\n\}", css, re.S)
    if not m:
        raise SystemExit(f"{APP_CSS}: no @theme block")
    return m.group(1)


def check_type(problems: list[str]) -> int:
    spec = json.loads((DESIGN / "type.json").read_text(encoding="utf-8"))
    block = _theme_block(APP_CSS.read_text(encoding="utf-8"))
    declared = {
        k: v for k, v in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", block)
    }
    checked = 0
    for name, entry in spec["scale"].items():
        want = {f"--text-{name}": entry["size"]}
        if "line_height" in entry:
            want[f"--text-{name}--line-height"] = str(entry["line_height"])
        if "letter_spacing" in entry:
            want[f"--text-{name}--letter-spacing"] = entry["letter_spacing"]
        for prop, value in want.items():
            checked += 1
            got = declared.get(prop)
            if got is None:
                problems.append(f"app.css @theme: missing {prop} (type.json wants {value})")
            elif _norm(got) != _norm(value):
                problems.append(f"app.css @theme: {prop} is {got.strip()}, type.json says {value}")
    for role, fam in spec["families"].items():
        checked += 1
        got = declared.get(f"--font-{role}")
        if got is None:
            problems.append(f"app.css @theme: missing --font-{role}")
        elif fam["family"].lower() not in got.lower():
            problems.append(f"app.css @theme: --font-{role} is {got.strip()}, type.json says {fam['family']}")
    return checked


_DURATION = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(ms|s)(?![\w])")


def check_motion(problems: list[str]) -> int:
    spec = json.loads((DESIGN / "motion.json").read_text(encoding="utf-8"))["verbs"]
    seen: set[str] = set()
    checked = 0
    for lineno, line in enumerate(TOKENS_CSS.read_text(encoding="utf-8").splitlines(), 1):
        m = re.search(r"/\*\s*verb:([\w-]+)\s*\*/", line)
        if not m:
            continue
        verb = m.group(1)
        where = f"tokens.css:{lineno}"
        if verb not in spec:
            problems.append(f"{where}: marker names unknown verb '{verb}'")
            continue
        seen.add(verb)
        durations = [float(n) * (1000 if unit == "s" else 1) for n, unit in _DURATION.findall(line)]
        if not durations:
            problems.append(f"{where}: verb:{verb} marker on a line with no duration")
            continue
        for got in durations:
            checked += 1
            if got != spec[verb]["duration_ms"]:
                problems.append(f"{where}: {verb} runs {got:g} ms, motion.json says {spec[verb]['duration_ms']} ms")
        easing = spec[verb]["easing"]
        checked += 1
        if not re.search(rf"(?<![\w-]){re.escape(easing)}(?![\w-])", line):
            problems.append(f"{where}: {verb} does not use easing '{easing}'")
    if not seen:
        problems.append("tokens.css: no /* verb:NAME */ markers — the motion check has nothing to bite")
    for verb in spec:
        if verb not in seen:
            print(f"  note: verb '{verb}' has no marker in tokens.css (implemented at page level)")
    return checked


def main() -> int:
    problems: list[str] = []
    n = check_type(problems) + check_motion(problems)
    if problems:
        print("Design language drift:", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        return 1
    print(f"design language in step ({n} values checked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
