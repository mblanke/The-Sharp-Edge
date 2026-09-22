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


def test_a_multi_line_step_survives_the_round_trip():
    """The importer reads numbered lines, and a two-line step wrote its second unnumbered.

    So an export and a re-import dropped everything after the first line of a step, and
    took the gluten with it (CLAUDE.md §1).
    """
    from types import SimpleNamespace

    from app.services.gf_audit import scan_steps
    from app.services.master_export import render_master

    step = {"text": "Brown the beef in batches.\nDredge it in flour first so it browns."}
    assert scan_steps([step]), "the gluten is on the second line"

    version = SimpleNamespace(ingredients=[{"amount": 900, "unit": "g", "name": "beef chuck"}],
                              steps=[step, {"text": "Simmer."}], notes=[], is_current=True,
                              label=None, equipment=[])
    recipe = SimpleNamespace(slug="braise", title="Braise", category="Entrées", meta=None,
                             base_yield=4, yield_word="servings", gf=True, noscale=False,
                             status="active", source=None, pages=[], versions=[version], tags=[])

    numbered = [ln for ln in render_master([recipe]).splitlines() if ln[:2] in ("1.", "2.")]
    assert len(numbered) == 2, numbered
    assert "Dredge it in flour" in numbered[0], "the second line stays on the first step"
    assert scan_steps([{"text": numbered[0][3:]}]), "and the gluten survives with it"
