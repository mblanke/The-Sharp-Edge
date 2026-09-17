"""The shape of a menu before any dish is chosen (services/menu_structure.py)."""

from __future__ import annotations

import pytest

from app.services.menu_structure import (
    COURSE_TYPES,
    MAX_COURSES,
    PORTION_FACTORS,
    Slot,
    counts_of,
    default_structure,
    portion_factor,
    portion_for,
    quantify,
    slots_from,
    validate,
)


@pytest.mark.parametrize("n", range(1, MAX_COURSES + 1))
def test_default_structure_has_n_courses_and_is_valid(n):
    slots = default_structure(n)
    assert len(slots) == n
    assert validate(n, slots) == []


def test_default_structure_follows_service_order():
    rank = {t: i for i, t in enumerate(COURSE_TYPES)}
    for n in range(1, MAX_COURSES + 1):
        ranks = [rank[s.type] for s in default_structure(n)]
        assert ranks == sorted(ranks), n


@pytest.mark.parametrize("n", [0, -1, MAX_COURSES + 1])
def test_default_structure_rejects_out_of_range(n):
    with pytest.raises(ValueError):
        default_structure(n)


def test_three_courses_is_appetizer_main_dessert():
    assert [s.type for s in default_structure(3)] == ["appetizer", "main", "dessert"]


def test_seven_courses_adds_soup_and_fish():
    types = [s.type for s in default_structure(7)]
    assert "soup" in types and "fish" in types
    assert types.index("fish") < types.index("main")


def test_beyond_ten_repeats_appetizers_then_fish():
    assert counts_of(default_structure(11))["appetizer"] == 2
    c12 = counts_of(default_structure(12))
    assert (c12["appetizer"], c12["fish"]) == (2, 2)
    c13 = counts_of(default_structure(13))
    assert (c13["appetizer"], c13["fish"]) == (3, 2)


def test_every_portion_has_a_factor():
    for t in COURSE_TYPES:
        for n in (1, 3, 5, 7, 10):
            assert portion_for(t, n) in PORTION_FACTORS


def test_portion_scales_with_the_menu():
    assert portion_for("soup", 3) == "full"
    assert portion_for("soup", 5) == "cup"
    assert portion_for("main", 6) == "full"
    assert portion_for("main", 7) == "half"
    assert portion_for("amuse", 1) == "bite"
    assert portion_factor("bite") < portion_factor("small") < portion_factor("full")


def test_unknown_types_and_portions_raise():
    with pytest.raises(ValueError):
        portion_for("wine", 3)
    with pytest.raises(ValueError):
        portion_factor("heap")


def test_quantify_round_trips_the_default():
    for n in (3, 5, 7, 10, 12):
        base = default_structure(n)
        assert quantify(n, counts_of(base)) == base


def test_quantify_reshapes_a_seven_course_service():
    slots = quantify(7, {"amuse": 1, "appetizer": 2, "salad": 1, "fish": 1, "main": 1, "dessert": 1})
    assert [s.type for s in slots] == ["amuse", "appetizer", "appetizer", "salad", "fish", "main", "dessert"]
    assert validate(7, slots) == []


def test_labels_name_one_slot():
    slots = quantify(5, {"amuse": 1, "appetizer": 1, "salad": 1, "main": 1, "dessert": 1},
                     {"dessert": "Birthday cake"})
    assert slots[-1].label == "Birthday cake"
    assert all(s.label is None for s in slots[:-1])
    two = quantify(4, {"appetizer": 2, "main": 1, "dessert": 1},
                   {"appetizer": "Tartare", "appetizer#1": "Oysters"})
    assert [s.label for s in two] == [None, "Oysters", None, None]


def test_validate_names_the_first_order_break():
    issues = validate(4, slots_from([{"type": "appetizer"}, {"type": "dessert"},
                                     {"type": "main"}, {"type": "cheese"}]))
    codes = [(i.code, i.index) for i in issues]
    assert ("order", 2) in codes
    assert "cannot follow" in next(i.message for i in issues if i.code == "order")


def test_validate_count_and_mains():
    assert [i.code for i in validate(5, default_structure(3))] == ["count"]
    two_mains = slots_from([{"type": t} for t in ["amuse", "appetizer", "main", "main", "dessert"]])
    assert "too-many-mains" in [i.code for i in validate(5, two_mains)]
    nine = slots_from([{"type": t} for t in
                       ["amuse", "appetizer", "soup", "salad", "fish", "main", "main", "cheese", "dessert"]])
    assert validate(9, nine) == []


def test_validate_warnings_do_not_block():
    issues = validate(3, slots_from([{"type": "appetizer"}, {"type": "soup"}, {"type": "main"}]))
    assert [(i.code, i.severity) for i in issues] == [("no-dessert", "warning")]
    issues = validate(2, slots_from([{"type": "soup"}, {"type": "dessert"}]))
    assert [(i.code, i.severity) for i in issues] == [("no-main", "warning")]


def test_validate_range_and_unknown():
    assert [i.code for i in validate(0, [])] == ["count-range"]
    assert [i.code for i in validate(MAX_COURSES + 1, [])] == ["count-range", "count"]
    issues = validate(3, slots_from([{"type": "appetizer"}, {"type": "wine"}, {"type": "dessert"}]))
    assert [i.code for i in issues] == ["unknown-type", "no-main"]
    assert issues[0].index == 1


def test_slot_to_dict_omits_empty_label():
    assert Slot("main", "full").to_dict() == {"type": "main", "portion": "full"}
    assert Slot("dessert", "small", "Cake").to_dict() == {"type": "dessert", "portion": "small", "label": "Cake"}
