"""The substitution engine (services/substitutions.py)."""

from __future__ import annotations

from app.services.constraints import CONSTRAINTS
from app.services.substitutions import EQUIPMENT_TABLE, TABLE, equipment_lookup, for_constraints, lookup


def test_every_avoid_is_a_known_constraint_and_every_option_has_a_ratio():
    for term, options in TABLE:
        assert term == term.lower().strip()
        for o in options:
            assert set(o["avoid"]) <= set(CONSTRAINTS), (term, o["name"])
            assert o["ratio"], (term, o["name"])
    for term, options in EQUIPMENT_TABLE:
        assert options, term


def test_specific_terms_come_first():
    assert lookup("buttermilk")["term"] == "buttermilk"
    assert lookup("heavy cream")["term"] == "heavy cream"
    assert lookup("cream cheese")["term"] == "cream cheese"
    assert lookup("peanut butter")["term"] == "peanut butter"
    assert lookup("dry red wine")["term"] == "red wine"
    assert lookup("rutabaga") is None
    assert lookup("") is None


def test_constraints_drop_unsafe_options_only():
    names = [o["name"] for o in for_constraints("butter", ["vegan"])["options"]]
    assert "ghee" not in names and "olive oil" in names
    celiac = [o["name"] for o in for_constraints("cornstarch", ["celiac"])["options"]]
    assert "all-purpose flour" not in celiac and "arrowroot" in celiac
    assert for_constraints("butter", [])["options"] == lookup("butter")["options"]
    assert for_constraints("rutabaga", ["vegan"]) is None


def test_equipment_swaps():
    assert equipment_lookup("6 L Dutch oven")["term"] == "dutch oven"
    assert equipment_lookup("salad spinner") is None
