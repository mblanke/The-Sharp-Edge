"""Hidden-gluten audit (F3): scan every recipe's current ingredients against
the celiac watch-out list. GF status is load-bearing — this catches a soy-sauce
slip before it reaches a plate.

Rules live here (curated from the gf-reference card) rather than being parsed
out of its prose — prose parsing would silently weaken when the card is
reworded. Update both together; test_gf_audit.py pins the load-bearing terms.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    term: str  # regex, case-insensitive
    why: str


# An ingredient matching a rule is risky unless it also matches CLEARED.
RULES: list[Rule] = [
    Rule(r"soy sauce", "usually wheat-brewed — use GF tamari"),
    Rule(r"\bshoyu\b", "wheat-brewed soy sauce"),
    Rule(r"worcestershire", "often contains malt vinegar (US); Lea & Perrins Canada is GF"),
    Rule(r"\bmalt(ed)?\b|malt vinegar|malt extract", "malt is barley"),
    Rule(r"\bbarley\b", "gluten grain"),
    Rule(r"\brye\b", "gluten grain"),
    Rule(r"\bwheat\b", "gluten grain"),
    Rule(r"\bflour\b", "wheat unless explicitly GF"),
    Rule(r"\bpanko\b|breadcrumbs?|bread crumbs?", "wheat bread"),
    Rule(r"\bcouscous\b|\bsemolina\b|\bfarro\b|\bspelt\b|\borzo\b", "wheat product"),
    Rule(r"hoisin", "commonly thickened with wheat"),
    Rule(r"oyster sauce", "often contains wheat"),
    Rule(r"\bmiso\b", "some miso is barley-based"),
    Rule(r"\bbeer\b|\blager\b|\bstout\b|\bale\b", "barley malt"),
    Rule(r"\bseitan\b", "is wheat gluten"),
    Rule(r"bouillon|broth base|stock cube", "cheap bases can hide wheat"),
    Rule(r"\bpaprika blend\b|spice mix|seasoning mix", "anti-caking agents can be wheat"),
    Rule(r"wasabi (oil|paste|powder)", "often contains wheat — check the label"),
]

CLEARED = re.compile(
    r"gluten[- ]free|\bgf\b|certified gf|tamari|rice flour|almond flour|corn flour|"
    r"chickpea flour|buckwheat|potato flour|oat flour",
    re.I,
)


#: Invisible characters that a word boundary must not see. Text pasted from a web page
#: or an OCR'd label carries zero-width spaces and soft hyphens, and they land between
#: the letters of a gluten word. Python's `re` treats them as non-word (so `\bbarley\b`
#: still matches), but ICU — which the Swift port uses — suppresses the boundary
#: entirely, so "pearl barley<ZWSP>" read as safe on the iPad and risky on the server.
#: Stripping them first means all three ports see the same letters. GF is load-bearing
#: (CLAUDE.md §1): a term that is only invisible is still gluten.
#: A soft hyphen is a hyphenation point *inside* a word, so it closes up: "bar-ley"
#: is "barley". Every other invisible separates, so it becomes a space: "wheat<ZWJ>flour"
#: is "wheat flour", not "wheatflour". Both readings must find the gluten.
SOFT_HYPHEN = re.compile(r"\u00ad")
INVISIBLE = re.compile(r"[\u200b-\u200f\u2060\ufeff]")


#: Runs of whitespace collapse to one, and that is not cosmetic.
#:
#: Turning an invisible into a space is right — "wheat<ZWJ>flour" is "wheat flour" — but
#: when the invisible sits *beside* a space it leaves two, and every multi-word rule
#: stops matching: "soy<ZWSP> sauce" became "soy  sauce", which `soy sauce` does not
#: find. The same for oyster sauce, bread crumbs, malt vinegar, stock cube, spice mix
#: and wasabi paste. The first invisible-character fix caught the single-word case —
#: "pearl barley<ZWSP>" — and left this one, which is the more common shape, because a
#: pasted ingredient carries its zero-width space at a word break.
SPACES = re.compile(r"\s+")


def strip_invisible(text: str) -> str:
    return SPACES.sub(" ", INVISIBLE.sub(" ", SOFT_HYPHEN.sub("", text)))


#: Where one ingredient line stops describing one thing and starts describing another.
#:
#: `CLEARED` used to be tested against the whole `name + note`, so a cleared phrase
#: *anywhere* in the row cleared every risk in it. "all-purpose flour, plus corn flour
#: for dusting" scanned clean: "corn flour" cleared the row and the wheat flour beside
#: it was never checked. So did "soy sauce" with the note "or use a rice flour slurry".
#: No exotic input — a comma. All three ports were identical, because parity guarantees
#: they are wrong together, and all 21 fixture cases tested a single clean phrase.
#:
#: Splitting is deliberately eager, and that asymmetry is the whole point: splitting too
#: much reports a risk a cook then dismisses, splitting too little feeds a celiac gluten
#: (CLAUDE.md §1). One of those is an annoyance and the other is a hospital.
#: Note what is *not* a separator: parentheses. "soy sauce (certified GF)" is one
#: thing described twice, the same way a note describes a name — splitting it would
#: flag a bottle the cook has already checked, and a warning that cries wolf is how
#: the one that matters gets ignored.
CLAUSE = re.compile(r"[,;/]|\bor\b|\bplus\b|\band\b", re.I)


def clauses(text: str) -> list[str]:
    """The parts of an ingredient line that describe different things."""
    return [part for part in (p.strip() for p in CLAUSE.split(text)) if part]


def scan_ingredients(ingredients: list[dict]) -> list[dict]:
    """Risky rows: [{ingredient, term, why}] — a cleared phrasing passes its own clause.

    A note qualifies the name, so it rides along with every clause of it: "soy sauce"
    noted "gluten-free" is cleared. But a note that offers an *alternative* is its own
    clause, so it clears only itself.
    """
    risks: list[dict] = []
    for ing in ingredients:
        name = str(ing.get("name", ""))
        note = str(ing.get("note") or "")
        seen: set[str] = set()
        for clause in clauses(strip_invisible(f"{name} {note}")):
            if CLEARED.search(clause):
                continue
            for rule in RULES:
                if re.search(rule.term, clause, re.I):
                    if rule.term not in seen:
                        seen.add(rule.term)
                        risks.append({"ingredient": name, "term": rule.term, "why": rule.why})
                    break
    return risks


def audit(recipes) -> list[dict]:
    """One row per recipe: verdict 'warning' (gf=true but risky), 'candidate'
    (not flagged gf and nothing risky), 'reference' (a card, not a meal), or 'ok'.

    A reference card is reported rather than skipped. `noscale` marks the notebook's
    reference pages — the hidden-gluten card itself is one, and scanning it would flag
    every term it exists to list — but dropping them silently meant any recipe marked
    `noscale` left the audit without saying so. A row that says "not audited, and why"
    is the difference between a decision and a disappearance.
    """
    out: list[dict] = []
    for recipe in recipes:
        current = next((v for v in recipe.versions if v.is_current), None)
        if current is None:
            continue
        if recipe.noscale:
            out.append({"slug": recipe.slug, "title": recipe.title, "gf": recipe.gf,
                        "risks": [], "verdict": "reference"})
            continue
        risks = scan_ingredients(current.ingredients)
        if recipe.gf and risks:
            verdict = "warning"
        elif not recipe.gf and not risks:
            verdict = "candidate"
        else:
            verdict = "ok"
        out.append(
            {
                "slug": recipe.slug,
                "title": recipe.title,
                "gf": recipe.gf,
                "risks": risks,
                "verdict": verdict,
            }
        )
    return out
