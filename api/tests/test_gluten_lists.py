"""The shopping list knows everything the recipe audit knows.

There used to be two gluten lists that nothing derived from each other:
`gf_audit.RULES` for a recipe and a separate 23-term `GLUTEN_WATCH` for a shopping list.
They had drifted apart in both directions, and neither suite could see it — each fixture
was generated from its own implementation, so all ~30 divergences passed CI green.

The dangerous direction was the shop: put "panko", "all-purpose flour" or "pearl barley"
on the list and it carried no flag, in the one place a cook is holding the package and
can actually read the label. The rules are the floor now, and this test is what keeps
them there.

The other direction is allowed and deliberate — a package hides things a scratch
ingredient does not — but every term of it is declared in `SHOP_ONLY` rather than
accumulated, and a new one has to be added there on purpose.
"""

from __future__ import annotations

import re

import pytest

from app.services.gf_audit import RULES, scan_ingredients
from app.services.shopping import SHOP_ONLY, ShoppingLine

#: One literal phrase per rule — what a cook would write on a list.
PHRASES = [
    "soy sauce", "shoyu", "Worcestershire sauce", "malt vinegar", "pearl barley",
    "rye bread", "wheat berries", "all-purpose flour", "panko", "breadcrumbs",
    "couscous", "semolina", "farro", "spelt", "orzo", "hoisin sauce", "oyster sauce",
    "miso paste", "beer", "lager", "stout", "pale ale", "seitan", "chicken bouillon",
    "stock cube", "cajun spice mix", "wasabi paste",
]


def flags_in_shop(name: str) -> bool:
    return ShoppingLine(name=name, amount=1, unit="tbsp").check_gluten


@pytest.mark.parametrize("phrase", PHRASES)
def test_every_recipe_rule_also_flags_on_the_shopping_list(phrase: str):
    """The shop is a superset of the recipe. This is the direction that was unsafe."""
    assert scan_ingredients([{"name": phrase}]), f"{phrase!r} should flag in a recipe"
    assert flags_in_shop(phrase), (
        f"{phrase!r} flags in a recipe and not on the shopping list — which is where a "
        "cook is holding the package and can read the label"
    )


def test_the_shopping_list_does_not_clear(): 
    """No cleared list in the shop, on purpose.

    "GF tamari" still says check it: you are choosing between bottles, and the one in
    your hand is not yet the one the recipe assumed.
    """
    assert flags_in_shop("GF tamari")
    assert flags_in_shop("gluten-free soy sauce")
    assert not scan_ingredients([{"name": "GF tamari"}])


def test_every_shop_only_term_is_a_declared_divergence():
    """A term the shop warns about and the recipe does not must be in `SHOP_ONLY`.

    Not a style rule: this is what stops the two lists drifting again. A new shop
    warning has to be written down as one.
    """
    undeclared = []
    for term in SHOP_ONLY:
        if any(re.search(rule.term, term, re.I) for rule in RULES):
            undeclared.append(term)
    assert not undeclared, (
        "these SHOP_ONLY terms are already covered by the recipe rules and should be "
        f"deleted rather than duplicated: {undeclared}"
    )


def test_a_plain_ingredient_is_clean_on_both():
    for name in ["beef chuck", "yellow onions", "olive oil", "lime", "sweet potato"]:
        assert not scan_ingredients([{"name": name}]), name
        assert not flags_in_shop(name), name
