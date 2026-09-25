"""Regenerate the TypeScript and Swift gluten tables from the Python ones.

Spliced with string slicing throughout: `re.sub` interprets backslashes in its
replacement, and that is how a `\b` once became a literal backspace in gf.ts — a byte
that sat in the file until a sweep found the three ports disagreeing on "zoodle".
Hand-copying a vocabulary into three files is the failure CLAUDE.md §14 exists to catch;
generating it is the fix, and the fixtures still prove the result.

    cd api && uv run --extra dev python scripts/port_gf_to_clients.py
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.services.gf_audit import (  # noqa: E402
    CLAUSE,
    CLEARED_CLAIM,
    CLEARED_PRODUCT,
    DOUBT,
    FILLER,
    INFLECTION,
    RULES,
    SHOP_ONLY,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]
TS = ROOT / "web/src/lib/gf.ts"
SWIFT = ROOT / "ios/TheSharpEdge/Domain/GlutenAudit.swift"


def js(text: str) -> str:
    """A JS string literal — json.dumps escapes backslashes correctly."""
    return json.dumps(text)


def splice(path: pathlib.Path, head: str, tail: str, body: str, *, after: int = 0) -> None:
    src = path.read_text()
    i = src.index(head, after) + len(head)
    j = src.index(tail, i)
    path.write_text(src[:i] + body + src[j:])


# --- the rule tables ---------------------------------------------------------
splice(TS, "export const GF_RULES: GfRule[] = [", "];",
       "\n" + "\n".join(f"  {{ term: {js(r.term)}, why: {js(r.why)} }}," for r in RULES) + "\n")
# The tail is a whole line, not the first "]": a rule may carry a character class
# ("so[jy]a"), and the first "]" after the head was inside it.
splice(SWIFT, "static let rules: [Rule] = [", "\n    ]",
       "\n" + "\n".join(f'        Rule(term: #"{r.term}"#, why: "{r.why}"),' for r in RULES))

# --- the four patterns -------------------------------------------------------
PATTERNS = [
    ("GF_CLEARED_PRODUCT", "clearedProductPattern", CLEARED_PRODUCT.pattern),
    ("GF_CLEARED_CLAIM", "clearedClaimPattern", CLEARED_CLAIM.pattern),
    ("GF_DOUBT", "doubtPattern", DOUBT.pattern),
]
for ts_name, swift_name, pattern in PATTERNS:
    # A regex *literal* carries its pattern verbatim; only "/" needs escaping.
    splice(TS, f"export const {ts_name} = /", "/i;", pattern.replace("/", "\\/"))
    splice(SWIFT, f'static let {swift_name} = #"', '"#', pattern)

splice(TS, "const CLAUSE = /", "/i;", CLAUSE.pattern.replace("/", "\\/"))
splice(SWIFT, 'static let clausePattern = #"', '"#', CLAUSE.pattern)

# --- the inflection class after a cleared product ---------------------------------
# A string, not a regex literal, because both ports build the product-word regex from
# it at load time.
splice(TS, "export const GF_INFLECTION = ", ";", js(INFLECTION))
splice(SWIFT, 'static let inflectionPattern = #"', '"#', INFLECTION)

# --- the filler words --------------------------------------------------------------
# Hand-copied until the fourth sweep, and hand-copying is the failure this script
# exists to end: `qualifies` and `matches` both read it, on every port.
splice(TS, "export const GF_FILLER: ReadonlySet<string> = new Set([", "]);",
       ", ".join(js(w) for w in sorted(FILLER)))
splice(SWIFT, "static let filler: Set<String> = [", "\n    ]",
       "\n" + "\n".join(f'        "{w}",' for w in sorted(FILLER)))

# --- the shop tier -----------------------------------------------------------
splice(TS, "export const GF_SHOP_ONLY: string[] = [", "];",
       "\n" + "".join(f"  {js(t)},\n" for t in SHOP_ONLY))
splice(SWIFT, "static let shopOnly: [String] = [", "\n    ]",
       "\n" + "\n".join(f'        "{t}",' for t in SHOP_ONLY))

print(f"ported {len(RULES)} rules, 4 patterns, the inflection class, {len(FILLER)} filler "
      f"words and {len(SHOP_ONLY)} shop terms to both clients")
