"""Everything the gf-reference card names is known to the code.

`gf_audit`'s own docstring says its rules are "curated from the gf-reference card…
Update both together." They had drifted: the card named shared grill grates and serving
utensils, which no gear list knew, and coleslaw dressing and BBQ sauces, which no list
knew at all. The card is not decoration — `routers/ask.py` injects it into the prompt
whenever a question mentions gluten, so it is the third gluten list in this repo and the
one the assistant reads.

This is the test that stops them drifting again. Each item is checked against the tier
it belongs to, and a new item on the card has to be placed somewhere on purpose.
"""

from __future__ import annotations

import pytest

from app.services.equipment import GF_SHARED_TERMS
from app.services.gf_audit import scan_ingredients
from app.services.shopping import ShoppingLine

#: Everything the card names, and where it is allowed to live.
#:
#: `rule`  — gluten by its nature, flagged in a recipe and on a list.
#: `shop`  — fine made from scratch, routinely hides wheat once jarred: the label is the
#:           question, so it is a shopping warning and not a recipe one.
#: `gear`  — a cross-contamination risk rather than an ingredient.
CARD = [
    ("wheat", "rule"),
    ("barley", "rule"),
    ("malt", "rule"),
    ("regular soy sauce", "rule"),
    ("Worcestershire sauce", "rule"),
    ("chicken bouillon", "rule"),
    ("wasabi oil", "rule"),
    ("sweet paprika", "shop"),
    ("beef broth", "shop"),
    ("tomato paste", "shop"),
    ("coleslaw dressing", "shop"),
    ("BBQ sauce", "shop"),
    ("shared grill grates", "gear"),
    ("serving utensils", "gear"),
]


def _in_recipe(name: str) -> bool:
    return bool(scan_ingredients([{"name": name}]))


def _in_shop(name: str) -> bool:
    return ShoppingLine(name=name, amount=1, unit="").check_gluten


def _is_gear(name: str) -> bool:
    low = name.lower()
    return any(term in low for term in GF_SHARED_TERMS)


@pytest.mark.parametrize("name,tier", CARD)
def test_the_card_is_known_to_the_code(name: str, tier: str):
    if tier == "rule":
        assert _in_recipe(name), f"the card names {name!r} and no rule finds it"
        assert _in_shop(name), f"{name!r} is a rule, so the shopping list must warn too"
    elif tier == "shop":
        assert _in_shop(name), f"the card names {name!r} and the shopping list is silent"
    elif tier == "gear":
        assert _is_gear(name), f"the card names {name!r} and no gear list knows it"
    else:
        pytest.fail(f"unknown tier {tier!r}")
