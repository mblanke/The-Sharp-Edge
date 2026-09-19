"""Hidden-gluten audit (F3): scan every recipe's current ingredients against
the celiac watch-out list. GF status is load-bearing — this catches a soy-sauce
slip before it reaches a plate.

Rules live here (curated from the gf-reference card) rather than being parsed
out of its prose — prose parsing would silently weaken when the card is
reworded. Update both together; test_gf_audit.py pins the load-bearing terms.
"""

import re
import unicodedata
from dataclasses import dataclass

from app.services.ingredients import strip_diacritics


@dataclass(frozen=True)
class Rule:
    term: str  # regex, case-insensitive
    why: str


# An ingredient matching a rule is risky unless it also matches CLEARED.
#: The rules speak the four languages the app captures in.
#:
#: `services/ingredients.py` parses en, fr, de and ro — dictation, photo import, the
#: whole capture path — and these rules were English only. Every German, French and
#: Romanian ingredient scanned clean: Sojasauce, Weizenmehl, Gerste, Paniermehl, Bier,
#: sauce soja, farine de blé, orge, chapelure, sos de soia, făină de grâu. This notebook
#: already holds a German recipe and a Romanian one. A recipe captured in the language
#: the household actually cooks in was the one guaranteed to pass (CLAUDE.md §1).
#:
#: Two things the other languages force that English did not. German compounds, so the
#: stems match without a trailing boundary — `weizen` has to find *Weizenmehl* — which
#: is why `buchweizen` (buckwheat) and `reismehl` (rice flour) are in `CLEARED`: the
#: cleared list is checked first, per clause, and catches the compound that is fine.
#: And diacritics, spelled as character classes (`bl[ée]`, `f[ăa]in[ăa]`, `bi[èe]re`)
#: rather than folded, so nothing about how the existing English rules match changes.
RULES: list[Rule] = [
    Rule(r"soy sauce|soya sauce|sojaso(ss|s)e|sojasauce|sauce soja|sos de soia",
         "usually wheat-brewed — use GF tamari"),
    Rule(r"\bshoyu\b", "wheat-brewed soy sauce"),
    Rule(r"worcesters?(hire)? sauce|worcestershire",
         "often contains malt vinegar (US); Lea & Perrins Canada is GF"),
    Rule(r"\bmalt(ed)?\b|malt vinegar|malt extract|\bmalz",
         "malt is barley"),
    Rule(r"\bbarley\b|\bgerste|\borge\b|\borz\b", "gluten grain"),
    Rule(r"\brye\b|\broggen|\bseigle\b|\bsecara\b", "gluten grain"),
    Rule(r"\bwheat\b|\bweizen|\bble\b|\bgrau\b", "gluten grain"),
    Rule(r"\bflour\b|mehl\b|\bfarine\b|\bfaina\b", "wheat unless explicitly GF"),
    Rule(r"\bpanko\b|breadcrumbs?|bread crumbs?|paniermehl|semmelbrosel|"
         r"\bchapelure\b|\bpesmet\b",
         "wheat bread"),
    Rule(r"\bcouscous\b|\bsemolina\b|\bfarro\b|\bspelt\b|\borzo\b|"
         r"\bgriess\b|\bsemoule\b|\bgris\b|\bdinkel|\bepeautre\b",
         "wheat product"),
    Rule(r"hoisin", "commonly thickened with wheat"),
    Rule(r"oyster sauce|austernso(ss|s)e|sauce d.huitre", "often contains wheat"),
    Rule(r"\bmiso\b", "some miso is barley-based"),
    Rule(r"\bbeer\b|\blager\b|\bstout\b|\bale\b|\bbier\b|\bbiere\b|\bbere\b",
         "barley malt"),
    Rule(r"\bseitan\b", "is wheat gluten"),
    Rule(r"bouillon|broth base|stock cube|bruhwurfel|\bbruhe\b",
         "cheap bases can hide wheat"),
    Rule(r"\bpaprika blend\b|spice mix|seasoning mix|gewurzmischung|"
         r"melange d.epices",
         "anti-caking agents can be wheat"),
    Rule(r"wasabi (oil|paste|powder)", "often contains wheat — check the label"),
    # Wheat foods under their own names. The rules knew "all-purpose flour" and not
    # "bread", so an ingredient list naming the finished thing rather than the flour it
    # was made from scanned clean — which is how most of them are written.
    Rule(r"\bbread\b|breadstick|\bbrioche\b|\bbaguette\b|\bcrouton|\bcrumpet|"
         r"\bbrot\b|\bpain\b|\bpaine\b",
         "wheat bread unless explicitly GF"),
    # `sauce` after the shape means the jar, not the pasta: "spaghetti sauce" and
    # "pasta sauce" are sauces. And Romanian pasta is "paste fainoase" — bare
    # `paste` collides with tomato paste, curry paste and wasabi paste.
    Rule(r"\bpasta\b(?!\s*sauce)|\bspaghetti\b(?!\s*sauce)|linguine|fettuccin|"
         r"\bpenne\b|macaroni|lasagn|ravioli|tortellini|\bnoodle|\budon\b|\bramen\b|"
         r"\bnudel|paste fainoase",
         "wheat pasta unless explicitly GF"),
    Rule(r"\bpastry\b|\bphyllo\b|\bfilo\b|pie crust|\bdough\b|\bcroissant|\bteig\b",
         "wheat pastry unless explicitly GF"),
    Rule(r"\broux\b", "a roux is flour and fat"),
    Rule(r"\bcracker|\bpretzel|\bmatzo|\bmatzah\b|\brusk\b", "wheat"),
    Rule(r"\bpita\b|\bnaan\b|chapati|\bflour tortilla|\bwrap\b|\bdumpling|"
         r"\bwonton|\bgyoza\b",
         "wheat flatbread or wrapper unless explicitly GF"),
    Rule(r"\bbulgur\b|\bfreekeh\b|\beinkorn\b|\bemmer\b|\bkamut\b|triticale|"
         r"\bdurum\b|\bgraham\b|\bvollkorn",
         "wheat grain"),
]

#: Clearing has two tiers, because one of them can be negated and the other cannot.
#:
#: `CLEARED_PRODUCT` names a thing in the pot — tamari, rice flour, buckwheat. Nobody
#: writes "not tamari" as a warning, so these clear outright.
#:
#: `CLEARED_CLAIM` is an assertion *about* the ingredient, and an assertion can be
#: reversed. The whole cleared list used to be one bare substring alternation tested
#: before any rule ran, so every one of these scanned clean:
#:
#:     "all-purpose flour"  note "not gluten free"
#:     "soy sauce"          note "need a GF sub"
#:     "soy sauce (not GF)"
#:     "Weizenmehl"         note "nicht glutenfrei"
#:
#: The note a celiac household writes to mark the dangerous bottle was the thing that
#: suppressed the warning, and `constraints.evaluate` then returned "ok" (CLAUDE.md §1).
#:
#: A negator blocklist alone leaks — "GF version TBD" contains no negation — so the test
#: is wider than negation: the claim is removed from the clause and whatever is left is
#: checked for doubt. "gluten-free tamari" leaves "tamari" and clears; "pas sans gluten"
#: leaves "pas" and does not. Removing the claim first is what lets `sans` and `fara`
#: count as doubt without breaking the French and Romanian clearings that contain them.
CLEARED_PRODUCT = re.compile(
    r"tamari|"
    r"rice flour|almond flour|corn flour|chickpea flour|potato flour|oat flour|"
    r"reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|"
    r"farine de riz|farine d.amande|farine de mais|farine de pois chiche|"
    r"faina de orez|faina de porumb|"
    r"buckwheat|buchweizen|sarrasin|hrisca|"
    # The wheat-food rules above name a shape, not a grain, so the versions of that
    # shape made from something else have to be named here or every one of them
    # becomes a false warning.
    r"rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|"
    r"corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|"
    r"rice cracker|seed cracker|zucchini noodle|courgette noodle|veggie noodle|"
    r"\bzoodle|spiralized|palmini",
    re.I,
)

CLEARED_CLAIM = re.compile(
    r"certified gf|gluten[- ]?free|glutenfrei|sans gluten|fara gluten|\bgf\b",
    re.I,
)

#: Words that turn a gluten-free claim into a question, a want, or its opposite. Checked
#: against the clause with the claim itself removed, so "sans" and "fara" can appear here
#: without disarming the clearings they are part of.
DOUBT = re.compile(
    r"\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|"
    r"\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|"
    r"\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|"
    r"\bnicht\b|\bkein|\bohne\b|\bpas\b|\baucun|\bnu\b|\bfara\b",
    re.I,
)


#: A literal space in a rule also matches a hyphen: "soy sauce" finds "soy-sauce".
#: Only spaces *inside* a term, never the regex's own syntax.
def hyphenated(term: str) -> str:
    return term.replace(" ", "[ -]")


def clears(clause: str) -> bool:
    """Whether this clause takes a risk off the table.

    Read with the hyphen as a space as well, for the same reason the rules are: a cook
    writes "rice-flour" and a line break writes "gluten-free". Clearing has to tolerate
    the hyphen exactly as far as the rules do, or reading it both ways turns a cleared
    ingredient into a warning.
    """
    for text in ({clause, clause.replace("-", " ")}):
        if CLEARED_PRODUCT.search(text):
            return True
        claim = CLEARED_CLAIM.search(text)
        if claim is None:
            continue
        rest = text[: claim.start()] + " " + text[claim.end() :]
        if DOUBT.search(rest) is None:
            return True
    return False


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
#: Every Unicode *format* character, not the seven somebody listed. There are 170,
#: and the seven covered missed U+180E, which hid "soy sauce" outright. The ports
#: use their own category test rather than this class — `\p{Cf}` in JavaScript,
#: `generalCategory == .format` in Swift — because Python's `re` has no `\p{}`.
#: Same set, three spellings, proved identical by the fixtures.
def _is_format(ch: str) -> bool:
    return unicodedata.category(ch) == "Cf"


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
    """Everything that must happen before a rule can match: invisibles, whitespace runs,
    and diacritics.

    Folding is the third thing the three engines forced. JavaScript's `\\b` and `\\w` are
    ASCII-only, so `\\bbl[ee]\\b` with an accent matches in Python and in ICU and *not* in
    the browser — the same shape as the ICU-versus-Python boundary bug that hid gluten on
    the iPad once already. Rather than write seven regexes that three engines happen to
    agree on, the text is folded and the rules are ASCII. `strip_diacritics` is the
    notebook's existing folder, pinned by its own fixture and ported to both clients.
    """
    text = strip_diacritics(SOFT_HYPHEN.sub("", text))
    text = "".join(" " if _is_format(c) else c for c in text)
    return SPACES.sub(" ", text)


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
#: The conjunctions of all four languages. The splitter spoke English only, so
#: "Mehl und Reismehl" was one clause and the cleared "reismehl" cleared the wheat
#: flour beside it — the exact defect this whole module was rewritten for, still
#: live in German, French and Romanian because the joining word was not English.
CLAUSE = re.compile(
    r"[,;/]|\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b",
    re.I,
)


def clauses(text: str) -> list[str]:
    """The parts of an ingredient line that describe different things."""
    return [part for part in (p.strip() for p in CLAUSE.split(text)) if part]


def scan_ingredients(ingredients: list[dict]) -> list[dict]:
    """Risky rows: [{ingredient, term, why}] — a cleared phrasing passes its own clause.

    A hyphen is read both ways, because it means both things. "soy-sauce" is two words a
    cook joined and "bar-ley" is one word a line break split, and a rule that only knows
    a literal space found neither: `soy-sauce`, `oyster-sauce`, `bread-crumbs` and
    `stock-cube` all scanned clean. Rule spaces match a hyphen now, and the joined
    reading is scanned as well, which is the same "both readings must find the gluten"
    rule the soft hyphen already follows.

    A note qualifies the name, so it rides along with every clause of it: "soy sauce"
    noted "gluten-free" is cleared. But a note that offers an *alternative* is its own
    clause, so it clears only itself.
    """
    risks: list[dict] = []
    for ing in ingredients:
        name = str(ing.get("name", ""))
        note = str(ing.get("note") or "")
        seen: set[str] = set()
        text = strip_invisible(f"{name} {note}")
        # A hyphen and a zero-width character are the same ambiguity: "soy-sauce" and
        # "soy<ZWSP>sauce" are two words joined, "bar-ley" and "bar<ZWSP>ley" are one
        # word split. `strip_invisible` renders both as a space, which finds the first
        # and loses the second — "bar<ZWSP>ley" became "bar ley" and matched nothing.
        # Both readings, as the soft hyphen has always had.
        readings = [text]
        if "-" in text:
            readings.append(text.replace("-", ""))
        if text != f"{name} {note}":
            # Something invisible was folded to a space; try it closed up as well.
            closed = SPACES.sub("", strip_invisible(f"{name}{note}"))
            if closed and closed not in readings:
                readings.append(closed)
        for clause in [c for reading in readings for c in clauses(reading)]:
            if clears(clause):
                continue
            for rule in RULES:
                if re.search(hyphenated(rule.term), clause, re.I):
                    if rule.term not in seen:
                        seen.add(rule.term)
                        risks.append({"ingredient": name, "term": rule.term, "why": rule.why})
                    break
    return risks


def scanned(ingredients: list[dict]) -> dict:
    """`{rules, checked, risks}` — what ran, over how much, and what it found.

    `scan_ingredients` returns `[]` for a clean recipe and `[]` for no recipe at all, so
    a screen cannot tell "eighteen rules ran over eleven rows and found nothing" from
    "nothing ran". Those are not the same statement and a cook with celiac should not be
    shown the same thing for both (CLAUDE.md §1).

    It is additive on purpose: `scan_ingredients` keeps its shape and its callers, and
    the surfaces that want to say what they checked ask for this instead.
    """
    rows = [i for i in ingredients if str(i.get("name") or "").strip()]
    return {"rules": len(RULES), "checked": len(rows), "risks": scan_ingredients(rows)}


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
