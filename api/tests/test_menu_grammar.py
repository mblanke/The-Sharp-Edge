"""The rules a proposed menu must satisfy (services/menu_grammar.py)."""

from __future__ import annotations

from app.services.menu_grammar import (
    MAKE_AHEAD_TARGETS,
    check,
    classify,
    fits_slot,
    protein_of,
    servings_for,
    technique_of,
)


def _dish(category, ingredients, steps, gf=True, **extra):
    return {"slug": "x", "title": "X", "category": category, "gf": gf,
            "ingredients": [{"amount": 1, "unit": "", "name": n} for n in ingredients],
            "steps": [{"text": t} for t in steps], **extra}


def test_protein_is_the_first_real_ingredient():
    assert protein_of([{"name": "chicken stock"}, {"name": "red lentils"}]) == "legume"
    assert protein_of([{"name": "beef chuck, cubed"}, {"name": "bacon"}]) == "beef"
    assert protein_of([{"name": "onions"}]) is None


def test_technique_counts_hits_and_breaks_ties_by_order():
    assert technique_of([{"text": "Sauté, then sear, then simmer."}]) == "fry"
    assert technique_of([{"text": "Roast."}, {"text": "Bake."}]) == "roast"
    assert technique_of([{"text": "Mix and serve."}]) is None
    assert technique_of([{"text": "Sauté à feu doux."}]) == "fry"


def test_classify_and_override():
    c = classify(_dish("Entrées", ["lamb"], ["Simmer 2 hours."]))
    assert c == {"protein": "lamb", "technique": "braise", "heat": "hob", "make_ahead": True}
    c = classify(_dish("Entrées", ["lamb"], ["Simmer 2 hours."], make_ahead=False))
    assert c["make_ahead"] is False


def test_fits_slot():
    # The names are the notebook's own; "Soups" once kept every soup out of a soup course.
    assert fits_slot("soup", "Soups & Stews", None)
    assert not fits_slot("soup", "Soups", None)
    assert not fits_slot("soup", "Baking & Desserts", None)
    assert fits_slot("fish", "Entrées", "shellfish")
    assert not fits_slot("fish", "Entrées", "beef")
    assert fits_slot("cheese", "Anything", None)
    assert not fits_slot("wine", "Drinks", None)


def test_check_scores_and_indexes():
    salmon = _dish("Entrées", ["salmon"], ["Roast 12 minutes."])
    chicken = _dish("Entrées", ["chicken"], ["Roast 75 minutes."])
    cake = _dish("Baking & Desserts", ["flour", "eggs"], ["Bake 40 minutes."], gf=False)
    r = check([{"slot": {"type": "fish", "portion": "small"}, "recipe": salmon},
               {"slot": {"type": "main", "portion": "half"}, "recipe": chicken},
               {"slot": {"type": "dessert", "portion": "small"}, "recipe": cake}],
              [{"name": "A", "constraints": ["celiac"]}], {"ovens": 1}, "none")
    codes = [(i["code"], i.get("index")) for i in r["issues"]]
    assert ("technique-repeat", 1) in codes
    assert ("oven-contention", 1) in codes
    assert ("constraint", 2) in codes
    assert r["score"] == 100 - 40 - 10 * (len(codes) - 1)
    assert [c["protein"] for c in r["courses"]] == ["fish", "poultry", "egg"]


def test_make_ahead_targets_and_servings():
    assert MAKE_AHEAD_TARGETS["mostly"] == 0.6
    steak = _dish("Entrées", ["steak"], ["Sear."])
    r = check([{"slot": {"type": "main", "portion": "full"}, "recipe": steak}], [], {}, "mostly")
    assert [i["code"] for i in r["issues"]] == ["make-ahead"]
    assert servings_for("bite", 8) == 1
    assert servings_for("half", 8) == 5
    assert servings_for("full", 0) == 0


def test_every_slot_category_is_one_the_notebook_actually_uses():
    """A name that is not in CATEGORY_ORDER silently matches nothing, which is how
    "Soups" kept every soup out of a soup course until someone tried to compose one."""
    from app.services.master_export import CATEGORY_ORDER
    from app.services.menu_grammar import SLOT_CATEGORIES

    known = set(CATEGORY_ORDER)
    for slot, categories in SLOT_CATEGORIES.items():
        unknown = [c for c in categories if c not in known]
        assert not unknown, f"{slot} names categories the notebook does not have: {unknown}"
