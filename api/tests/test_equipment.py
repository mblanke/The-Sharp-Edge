"""The batterie (services/equipment.py)."""

from __future__ import annotations

from app.services.equipment import (
    cross_contamination,
    ingredient_volume_ml,
    missing_equipment,
    recipe_volume_ml,
    scale_ceiling,
)


def _ing(amount, unit, name):
    return {"amount": amount, "unit": unit, "name": name}


def test_volume_by_unit():
    assert ingredient_volume_ml(250, "ml", "stock") == (250, True)
    assert ingredient_volume_ml(1, "cup", "flour") == (240, True)
    assert ingredient_volume_ml(142, "g", "honey") == (100, True)
    assert ingredient_volume_ml(450, "g", "beef") == (450, False)      # water, and says so
    assert ingredient_volume_ml(2, "", "onions") == (300, True)
    assert ingredient_volume_ml(1, "", "rutabaga") == (None, False)
    assert ingredient_volume_ml(1, "pinch", "saffron") == (None, False)
    assert ingredient_volume_ml(0, "cup", "anything") == (0, True)


def test_recipe_volume_sums_and_reports_completeness():
    assert recipe_volume_ml([_ing(1000, "ml", "stock"), _ing(2, "", "carrots")]) == {"ml": 1140, "complete": True}
    assert recipe_volume_ml([_ing(1, "lb", "beef")])["complete"] is False
    assert recipe_volume_ml([]) == {"ml": 0, "complete": True}


def test_scale_ceiling_uses_the_largest_counted_vessel():
    rows = [_ing(1000, "ml", "stock")]
    kit = [{"kind": "pot", "name": "small", "capacity_ml": 2000},
           {"kind": "pot", "name": "big", "capacity_ml": 12000, "count": 0},
           {"kind": "appliance", "name": "Instant Pot", "capacity_ml": 5700}]
    c = scale_ceiling(rows, kit)
    assert (c["max_factor"], c["limiting"], c["capacity_ml"]) == (4.5, "Instant Pot", 5700)
    assert scale_ceiling(rows, [])["max_factor"] is None
    assert scale_ceiling([_ing(0, "", "salt")], kit)["max_factor"] is None
    assert scale_ceiling(rows, [{"kind": "pan", "name": "crepe pan", "capacity_ml": 500}])["max_factor"] == 0.4


def test_missing_equipment_matches_kind_name_count_and_capacity():
    kit = [{"kind": "pot", "name": "Dutch oven", "capacity_ml": 6000},
           {"kind": "tool", "name": "bamboo cutting board"},
           {"kind": "appliance", "name": "stand mixer", "count": 0}]
    needs = [{"kind": "pot", "min_capacity_ml": 5000}, {"kind": "pot", "min_capacity_ml": 8000},
             {"kind": "tool", "name": "board"}, {"kind": "appliance", "name": "mixer"}, {"kind": "oven"}]
    assert missing_equipment(needs, kit) == [needs[1], needs[3], needs[4]]


def test_cross_contamination_flags_shared_crumb_keepers_only():
    kit = [{"kind": "appliance", "name": "toaster"}, {"kind": "tool", "name": "colander", "gf_dedicated": True},
           {"kind": "pot", "name": "Dutch oven", "capacity_ml": 6000}]
    needs = [{"kind": "appliance", "name": "toaster", "step_index": 2},
             {"kind": "tool", "name": "colander", "step_index": 4},
             {"kind": "pot", "name": "dutch oven", "step_index": 3},
             {"kind": "tool", "name": "sieve", "step_index": 5}]
    assert cross_contamination(needs, kit) == [{"step_index": 2, "kind": "appliance", "name": "toaster"}]


def test_every_shared_gear_term_matches_its_own_name():
    """A list compared against a normalised key has to be normalised itself.

    `_shared_risk` normalises the gear's name — which singularises it — and then looks
    for a term in it. The terms were written as a cook says them, so "tongs" was stored
    as a plural and the key was always "tong": the one term on this list that names the
    classic double-dip utensil could never match its own name. "grill tongs" warned,
    because "grill" is also on the list, so the gap only showed on the bare word.
    """
    from app.services.equipment import GF_SHARED_TERMS, _shared_risk

    dead = [term for term in GF_SHARED_TERMS if not _shared_risk(term)]
    assert not dead, f"these shared-gear terms cannot match their own name: {dead}"
