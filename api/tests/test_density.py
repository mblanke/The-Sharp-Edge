"""Weight from volume, baker's percentages, pan scaling (services/density.py)."""

from __future__ import annotations

import pytest

from app.services.density import (
    bakers_percent,
    density_for,
    grams_display,
    in_grams,
    pan_area_cm2,
    pan_factor,
    piece_weight,
    to_grams,
)


def test_specific_terms_win_over_general_ones():
    assert density_for("olive oil") == density_for("oil")
    assert density_for("peanut butter") != density_for("butter")
    assert density_for("bread flour") > density_for("flour")
    assert density_for("kosher salt") < density_for("salt")


def test_matching_is_by_whole_words_of_the_merge_key():
    assert density_for("boiled potatoes") is None          # "oil" is not inside "boiled"
    assert density_for("all-purpose flour, sifted") == 0.53
    assert piece_weight("Eggs") == 50
    assert piece_weight("egg whites") == 30


def test_to_grams_by_unit():
    assert to_grams(250, "g", "anything") == 250
    assert to_grams(2, "lb", "beef") == 900
    assert to_grams(1, "cup", "water") == 240
    assert to_grams(1, "tbsp", "honey") == pytest.approx(21.3)
    assert to_grams(3, "", "eggs") == 150
    assert to_grams(0, "cup", "flour") == 0
    assert to_grams(1, "cup", "elderflower cordial") is None
    assert to_grams(1, "", "rutabaga") is None
    assert to_grams(1, "pinch", "saffron") is None


def test_display_uses_the_kitchen_rendering():
    assert grams_display(1, "cup", "all-purpose flour") == "127 g"
    assert grams_display(2, "lb", "beef") == "900 g"
    assert grams_display(1, "", "rutabaga") is None
    rows = in_grams([{"amount": 1, "unit": "cup", "name": "water"}, {"amount": 1, "unit": "", "name": "rutabaga"}])
    assert rows[0]["display"] == "240 g" and rows[1]["grams"] is None


def test_bakers_percent_is_relative_to_flour():
    formula = bakers_percent([
        {"amount": 500, "unit": "g", "name": "bread flour"},
        {"amount": 350, "unit": "g", "name": "water"},
        {"amount": 10, "unit": "g", "name": "salt"},
    ])
    assert formula["flour_g"] == 500
    assert formula["hydration"] == 70
    assert [r["percent"] for r in formula["rows"]] == [100, 70, 2]


def test_bakers_percent_needs_a_known_flour():
    assert bakers_percent([{"amount": 2, "unit": "", "name": "eggs"}]) is None
    assert bakers_percent([{"amount": 1, "unit": "handful", "name": "flour"}]) is None
    formula = bakers_percent([
        {"amount": 400, "unit": "g", "name": "flour"},
        {"amount": 1, "unit": "cup", "name": "elderflower cordial"},
    ])
    assert formula["rows"][1]["percent"] is None


def test_pan_factor_is_an_area_ratio():
    assert pan_area_cm2({"shape": "square", "side_cm": 20}) == 400
    assert pan_factor({"shape": "round", "diameter_cm": 20}, {"shape": "round", "diameter_cm": 23}) == 1.32
    assert pan_factor({"shape": "round", "diameter_cm": 20}, {"shape": "round", "diameter_cm": 20}) == 1
    with pytest.raises(ValueError):
        pan_area_cm2({"shape": "heart"})
