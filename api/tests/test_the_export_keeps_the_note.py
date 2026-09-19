"""An export and a re-import must not delete what the gluten audit reads.

`master_export`'s own docstring says content "re-parses identically through" the
importer. It dropped every ingredient note — and a note is half of what the audit reads.
"stock" noted "with a splash of soy sauce" came back as "stock" (CLAUDE.md §1).
"""

from __future__ import annotations

import pytest

from app.services.gf_audit import scan_ingredients
from app.services.ingredients import parse_ingredient
from app.services.master_export import _ingredient_line


def _round_trip(ing: dict) -> dict:
    """Out through the export and back in through the importer's own parser."""
    return parse_ingredient(_ingredient_line(ing).removeprefix("- "))


@pytest.mark.parametrize(
    "ing",
    [
        {"amount": 500, "unit": "ml", "name": "stock", "note": "with a splash of soy sauce"},
        {"amount": 1, "unit": "", "name": "onion", "note": "and a handful of breadcrumbs"},
        {"amount": 200, "unit": "g", "name": "beef", "note": "dredged in flour"},
    ],
)
def test_a_risk_carried_by_the_note_survives_the_round_trip(ing: dict):
    assert scan_ingredients([ing]), "the note is where the risk is"
    assert scan_ingredients([_round_trip(ing)]), (
        "and it has to still be there after an export and a re-import"
    )


def test_a_clearing_note_survives_too():
    ing = {"amount": 2, "unit": "tbsp", "name": "soy sauce", "note": "gluten-free"}
    assert scan_ingredients([ing]) == []
    assert scan_ingredients([_round_trip(ing)]) == [], "and does not become a false warning"


def test_a_row_with_no_note_is_written_exactly_as_before():
    assert _ingredient_line({"amount": 1, "unit": "", "name": "egg"}) == "- 1 egg"
    assert _ingredient_line({"amount": 2, "unit": "tbsp", "name": "olive oil"}) == "- 2 tbsp olive oil"


def test_a_note_already_in_the_name_is_not_written_twice():
    line = _ingredient_line({"amount": 0, "unit": "", "name": "salt (to taste)", "note": "to taste"})
    assert line.count("to taste") == 1, line
