"""Four silences the fourth sweep found, each of which read as an all-clear.

A GF-ticked recipe with nothing to scan got the same `ok` as a fully scanned one, and the
menu card printed "Cooked for: Celiac" over a bare title. The diner-check route refused a
`noscale` dinner as "a reference card" while the list flagged it `swap`. A JSON-LD row
named `soy&nbsp;sauce` imported as exactly that, cut at the ampersand, seen by no rule.
And a shopping line that absorbed "beef chuck, dredged in flour" behind "beef chuck,
cubed" lost the flour with the name. GF is load-bearing (CLAUDE.md §1).
"""

from __future__ import annotations

import io

from pypdf import PdfReader

from app.services.constraints import NOTHING_TO_CHECK, evaluate
from app.services.gf_audit import risks_for
from app.services.import_url import draft_from_jsonld
from app.services.shopping import ShoppingLine, as_text, merge_lines

import pytest

pytestmark = pytest.mark.usefixtures("rows_past_the_gate")

BASE = {"category": "Entrées", "base_yield": 4, "yield_word": "servings"}


# --- nothing to check is a doubt, not an ok ---------------------------------------------

def test_a_gf_tick_over_nothing_scannable_is_a_warn():
    for recipe in ({"gf": True, "ingredients": [], "steps": []},
                   {"gf": True, "ingredients": [{"name": "  "}], "steps": [{"text": "\n"}]}):
        verdict = evaluate(recipe, ["celiac"])
        assert verdict["verdict"] == "warn"
        assert [i["reason"] for i in verdict["issues"]] == [NOTHING_TO_CHECK]
    # A method alone is still a scan.
    assert evaluate({"gf": True, "ingredients": [], "steps": [{"text": "Boil water."}]},
                    ["celiac"])["verdict"] == "ok"


async def _menu_card_for(client, auth, slug: str) -> str:
    guest = await client.post("/api/v1/diners", json={"name": "A guest", "constraints": ["celiac"]},
                              headers=auth)
    assert guest.status_code == 201, guest.text
    created = await client.post(
        "/api/v1/events",
        json={
            "title": "An Evening",
            "structure": {"n": 1, "counts": {"main": 1}},
            "diners": [guest.json()["id"]],
            "proposal": {
                "courses": [{"slot": {"type": "main", "label": "Main", "portion": "main"},
                             "recipe_slug": slug, "title": "The Dish", "reason": None,
                             "portion": "main", "servings": 2, "facts": None}],
                "warnings": [],
                "check": {"score": 100, "issues": [], "courses": []},
            },
        },
        headers=auth,
    )
    assert created.status_code == 201, created.text
    res = await client.get(f"/api/v1/events/{created.json()['id']}/menu.pdf", headers=auth)
    assert res.status_code == 200, res.text
    reader = PdfReader(io.BytesIO(res.content))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


async def test_the_menu_card_does_not_claim_celiac_over_a_bare_title(client, auth):
    res = await client.post("/api/v1/recipes", json={**BASE, "slug": "title-only", "title": "Just A Title",
                                                    "gf": True, "ingredients": [], "steps": []},
                            headers=auth)
    assert res.status_code == 201, res.text
    text = await _menu_card_for(client, auth, "title-only")
    assert "Cooked for: Celiac" not in text, "nothing was checked, so nothing is claimed"
    assert "Check before serving" in text and "Celiac" in text


# --- the diner-check route reads the category, as the list and the audit do -------------

async def test_a_noscale_dinner_gets_a_verdict_and_a_reference_card_does_not(client, auth):
    for slug, category, noscale in (("single-omelette", "Breakfast", True),
                                    ("a-card", "Reference", False)):
        res = await client.post("/api/v1/recipes",
                                json={**BASE, "slug": slug, "title": slug, "category": category,
                                      "noscale": noscale, "gf": True,
                                      "ingredients": [{"amount": 1, "unit": "tbsp", "name": "soy sauce"}],
                                      "steps": [{"text": "Cook."}]},
                                headers=auth)
        assert res.status_code == 201, res.text
    dinner = await client.get("/api/v1/recipes/single-omelette/constraints?constraints=celiac")
    assert dinner.status_code == 200, dinner.text
    assert dinner.json()["verdict"] == "swap", "a dish that does not double is still a dish"
    card = await client.get("/api/v1/recipes/a-card/constraints?constraints=celiac")
    assert card.status_code == 400, "a reference card is not a meal"


# --- an HTML entity is not a word -------------------------------------------------------

def test_json_ld_entities_are_decoded_before_the_rules_read_the_row():
    node = {"@type": "Recipe", "name": "Stir-fry",
            "recipeIngredient": ["2 tbsp soy&nbsp;sauce", "1 tsp Worcester&shy;shire sauce",
                                 "salt &amp; pepper"],
            "recipeInstructions": [{"@type": "HowToStep", "text": "Add the soy&#160;sauce."}]}
    draft = draft_from_jsonld(node)
    names = [i.name for i in draft.ingredients]
    assert names[0] == "soy sauce"
    assert names[1] == "Worcestershire sauce"
    assert names[2] == "salt & pepper"
    flagged = {r["ingredient"] for r in risks_for([i.model_dump() for i in draft.ingredients],
                                                  [s.model_dump() for s in draft.steps])}
    assert flagged == {"soy sauce", "Worcestershire sauce", "step 1"}


# --- a merged line keeps every flag it was merged from ----------------------------------

def test_the_gluten_flag_survives_a_merge_in_either_order():
    cubed = ShoppingLine(name="beef chuck, cubed", amount=500, unit="g", recipes=["a"])
    dredged = ShoppingLine(name="beef chuck, dredged in flour", amount=500, unit="g", recipes=["b"])
    for order in ((cubed, dredged), (dredged, cubed)):
        merged = merge_lines([ShoppingLine(**vars(l)) for l in order])
        assert len(merged) == 1
        assert merged[0].check_gluten, [l.name for l in order]
        assert "(check GF)" in as_text(merged), "and the shared text says so"
