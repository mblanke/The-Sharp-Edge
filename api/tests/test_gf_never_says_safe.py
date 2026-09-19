"""No gluten surface tells a cook a recipe is safe.

Eighteen regexes over the words a cook typed do not know what is in the jar. The rules
can say what they checked and what they found; they cannot certify a dish, and a false
"safe" is a health incident rather than a bug (CLAUDE.md §1).

"Gluten-free" is fine — it is the owner's own claim about their own recipe, and a
cleared phrasing a cook wrote. The word being refused is the app asserting safety.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

#: Files that render the gluten audit to a person.
SURFACES = [
    REPO / "web/src/routes/r/[slug]/+page.svelte",
    REPO / "web/src/routes/r/[slug]/cook/+page.svelte",
    REPO / "web/src/lib/components/RecipeForm.svelte",
    REPO / "ios/TheSharpEdge/Features/Reference/GlutenRiskBanner.swift",
    REPO / "api/app/services/gf_audit.py",
]

#: `safe` as a claim about the food. Not `safely`, not a variable name, and not the
#: word inside a comment explaining why it is refused.
CLAIM = re.compile(r"\bis safe\b|\bare safe\b|\bsafe to eat\b|\bgluten[- ]safe\b|\bcertified safe\b", re.I)


def test_no_surface_calls_a_recipe_safe():
    offenders = []
    for path in SURFACES:
        assert path.exists(), f"surface moved: {path}"
        for n, line in enumerate(path.read_text().splitlines(), 1):
            if CLAIM.search(line):
                offenders.append(f"{path.relative_to(REPO)}:{n}: {line.strip()}")
    assert not offenders, (
        "a gluten surface asserts safety; say what was checked and what was found "
        "instead:\n  " + "\n  ".join(offenders)
    )
