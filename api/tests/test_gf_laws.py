"""Laws the gluten audit must obey, over generated input rather than curated cases.

CLAUDE.md §1 makes this the load-bearing constraint, and §14 pins three ports to the
same answers — which proves they agree, not that they are right. Twenty-one hand-written
fixture cases all tested a single clean phrase, so none of them found the bug where one
cleared term cleared the whole ingredient line. These are the properties that would have.

A law here is a statement about *every* input of a shape, checked over the real
vocabularies. When one fails it prints the exact line that broke it, which is the case
that then goes into `shared/fixtures/` for the other two ports.
"""

from __future__ import annotations

import itertools

import pytest

from app.services.gf_audit import CLEARED_CLAIM, CLEARED_PRODUCT, scan_ingredients

#: One literal phrase per rule in RULES — what a cook would actually write.
RISKY = [
    "soy sauce", "shoyu", "Worcestershire sauce", "malt vinegar", "pearl barley",
    "rye bread", "wheat berries", "all-purpose flour", "panko", "breadcrumbs",
    "couscous", "semolina", "farro", "spelt", "orzo", "hoisin sauce", "oyster sauce",
    "miso paste", "beer", "lager", "stout", "pale ale", "seitan", "chicken bouillon",
    "stock cube", "cajun spice mix", "wasabi paste",
]

#: The same laws in the other three languages the app captures in. These were added
#: after the rules stopped being English-only; before that every one of them scanned
#: clean, so the laws below had nothing to hold in a German or Romanian recipe.
RISKY += [
    "Sojasauce", "Weizenmehl", "Gerste", "Roggenbrot", "Paniermehl", "Bier", "Malzessig",
    "sauce soja", "farine de blé", "orge", "chapelure", "bière", "seigle", "épeautre",
    "sos de soia", "făină de grâu", "orz", "pesmet", "bere", "secară",
]

#: Phrases that legitimately clear a risk.
CLEARING = [
    "gluten-free", "GF", "certified GF", "tamari", "rice flour", "almond flour",
    "corn flour", "chickpea flour", "buckwheat", "potato flour", "oat flour",
    "glutenfrei", "sans gluten", "fără gluten", "Reismehl", "Buchweizen",
    "farine de riz", "făină de orez", "hrișcă",
]

#: Things a cook writes that carry no gluten and clear nothing.
BENIGN = [
    "finely chopped", "to taste", "at room temperature", "for dusting", "plus extra",
    "sifted", "warmed", "olive oil", "sweet paprika", "beef chuck", "cut into cubes",
]

#: How one ingredient line joins two thoughts. Parentheses are deliberately absent:
#: they punctuate a qualifier rather than joining two ingredients, which is why
#: `gf_audit.CLAUSE` does not split on them. A plain space is here because it is the
#: commonest join of all, and it must *not* separate — "gluten-free soy sauce" is one
#: ingredient described twice.
JOINERS = [", ", "; ", " or ", " plus ", " and ", " / ", " "]


def flagged(name: str, note: str | None = None) -> set[str]:
    """The rule terms that fired for one ingredient line."""
    row = {"name": name}
    if note is not None:
        row["note"] = note
    return {r["term"] for r in scan_ingredients([row])}


@pytest.mark.parametrize("risky", RISKY)
def test_law_1_adding_text_never_removes_a_risk(risky: str):
    """`scan(x) ⊆ scan(x + suffix)` when the suffix clears nothing.

    This is the law the clearing bug broke. A cook adding "for dusting" or ", sifted"
    to an ingredient must never make the warning disappear.
    """
    base = flagged(risky)
    assert base, f"{risky!r} should be flagged at all"

    lost = []
    for joiner, suffix in itertools.product(JOINERS, BENIGN):
        line = f"{risky}{joiner}{suffix}"
        assert not CLEARED_CLAIM.search(line) and not CLEARED_PRODUCT.search(line), (
            f"BENIGN leaked a cleared term: {line!r}")
        missing = base - flagged(line)
        if missing:
            lost.append((line, missing))
    assert not lost, "adding text removed a risk:\n  " + "\n  ".join(
        f"{line!r} lost {sorted(m)}" for line, m in lost
    )


@pytest.mark.parametrize("risky", RISKY)
def test_law_1_a_clearing_phrase_clears_only_its_own_clause(risky: str):
    """A cleared term joined on as a *separate* clause must not clear the risk beside it.

    "all-purpose flour, plus corn flour for dusting" is the case that was live in the
    notebook. The exception is a plain space and an opening paren, which do not start a
    new thought — "gluten-free soy sauce" and "soy sauce (certified GF)" are one
    ingredient described twice, and are meant to clear.
    """
    base = flagged(risky)
    separating = [j for j in JOINERS if j not in (" ", " (")]

    lost = []
    for joiner, clearing in itertools.product(separating, CLEARING):
        line = f"{risky}{joiner}{clearing}"
        missing = base - flagged(line)
        if missing:
            lost.append((line, missing))
    assert not lost, "a cleared term in another clause cleared this one:\n  " + "\n  ".join(
        f"{line!r} lost {sorted(m)}" for line, m in lost
    )


@pytest.mark.parametrize("risky", RISKY)
def test_law_1_a_risk_in_any_clause_is_found(risky: str):
    """Position must not matter: a risky term is found wherever it sits in the line."""
    missed = []
    for joiner, benign in itertools.product(JOINERS, BENIGN):
        if not flagged(f"{benign}{joiner}{risky}"):
            missed.append(f"{benign}{joiner}{risky}")
    assert not missed, "a risk was missed when it came second:\n  " + "\n  ".join(missed)
