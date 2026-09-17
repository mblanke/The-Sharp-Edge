"""What can I make (services/pantry.py)."""

from __future__ import annotations

from app.services.pantry import missing_ingredients, pantry_key, pantry_keys, rank_recipes


def _ing(amount, name, unit=""):
    return {"amount": amount, "unit": unit, "name": name}


def test_pantry_key_is_the_shopping_merge_key():
    assert pantry_key("Yellow Onions, diced") == "yellow onion"
    assert pantry_keys(["Eggs", "", "crème fraîche"]) == {"egg", "creme fraiche"}


def test_to_taste_is_on_hand_and_duplicates_collapse():
    ings = [_ing(0, "salt"), _ing(2, "garlic cloves, minced"), _ing(1, "garlic clove")]
    assert missing_ingredients(ings, []) == ["garlic clove"]


def test_pantry_matching_forgives_the_way_the_list_does():
    ings = [_ing(2, "yellow onions, diced"), _ing(1, "jalapeños")]
    assert missing_ingredients(ings, ["Yellow Onion", "jalapeno"]) == []


def test_rank_puts_the_nearest_meal_first_and_drops_references():
    recipes = [
        {"slug": "pancakes", "title": "Pancakes",
         "ingredients": [_ing(1, "flour", "cup"), _ing(1, "milk", "cup"), _ing(1, "egg")]},
        {"slug": "goulash", "title": "Goulash",
         "ingredients": [_ing(2, "beef chuck", "lb"), _ing(2, "onions"), _ing(3, "paprika", "tbsp")]},
        {"slug": "gf-reference", "title": "Hidden Gluten", "noscale": True,
         "ingredients": [_ing(1, "soy sauce")]},
    ]
    ranked = rank_recipes(recipes, ["onion", "beef chuck"])
    assert [r["slug"] for r in ranked] == ["goulash", "pancakes"]
    assert ranked[0] == {"slug": "goulash", "missing": 1, "missing_names": ["paprika"]}


def test_rank_ties_break_on_title_and_max_missing_filters():
    recipes = [
        {"slug": "b", "title": "Zucchini", "ingredients": [_ing(1, "zucchini")]},
        {"slug": "a", "title": "Apple", "ingredients": [_ing(1, "apple")]},
        {"slug": "c", "title": "Chowder", "ingredients": [_ing(1, "clam"), _ing(1, "cream")]},
    ]
    assert [r["slug"] for r in rank_recipes(recipes, [])] == ["a", "b", "c"]
    assert [r["slug"] for r in rank_recipes(recipes, [], max_missing=1)] == ["a", "b"]
    assert rank_recipes(recipes, ["clam", "cream"], max_missing=0) == [
        {"slug": "c", "missing": 0, "missing_names": []}]
