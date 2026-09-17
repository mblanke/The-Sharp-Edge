"""Who is eating (services/constraints.py)."""

from __future__ import annotations

from app.services.constraints import CONSTRAINTS, LABELS, RULES, evaluate, evaluate_for_diners


def _n(name):
    return {"amount": 1, "unit": "", "name": name}


def test_every_constraint_has_a_label_and_rules_or_is_celiac():
    for c in CONSTRAINTS:
        assert c in LABELS
        assert c == "celiac" or c in RULES


def test_celiac_reuses_the_audit():
    ok = evaluate({"gf": True, "ingredients": [_n("beef"), _n("tamari")]}, ["celiac"])
    assert ok == {"verdict": "ok", "issues": []}
    warn = evaluate({"gf": True, "ingredients": [_n("soy sauce")]}, ["celiac"])
    assert warn["verdict"] == "warn" and warn["issues"][0]["ingredient"] == "soy sauce"
    fail = evaluate({"gf": False, "ingredients": [_n("flour")]}, ["celiac"])
    assert fail["verdict"] == "fail"
    unmarked = evaluate({"gf": False, "ingredients": [_n("beef")]}, ["celiac"])
    assert unmarked["verdict"] == "warn"
    assert unmarked["issues"][0]["reason"] == "not marked gluten-free"
    assert unmarked["issues"][0]["ingredient"] is None


def test_clearing_terms_are_checked_first():
    r = evaluate({"gf": True, "ingredients": [_n("coconut milk"), _n("oyster mushrooms"), _n("vegan sausage")]},
                 ["dairy_free", "shellfish_free", "vegetarian", "pork_free"])
    assert r == {"verdict": "ok", "issues": []}


def test_whole_words_only():
    r = evaluate({"gf": True, "ingredients": [_n("nutmeg"), _n("butternut squash"), _n("aleppo pepper"), _n("ginger")]},
                 ["nut_free", "alcohol_free"])
    assert r["verdict"] == "ok"
    r = evaluate({"gf": True, "ingredients": [_n("pine nuts"), _n("dry gin")]}, ["nut_free", "alcohol_free"])
    assert [(i["constraint"], i["term"]) for i in r["issues"]] == [("nut_free", "pine nut"), ("alcohol_free", "gin")]


def test_issues_follow_constraint_then_ingredient_order():
    r = evaluate({"gf": True, "ingredients": [_n("shrimp"), _n("chorizo")]}, ["pork_free", "shellfish_free"])
    assert [(i["constraint"], i["ingredient"]) for i in r["issues"]] == [
        ("pork_free", "chorizo"), ("shellfish_free", "shrimp")]


def test_unknown_and_repeated_constraints():
    r = evaluate({"gf": True, "ingredients": [_n("eggs")]}, ["keto", "egg_free", "egg_free"])
    assert len(r["issues"]) == 1


def test_for_diners_names_who_is_affected():
    r = evaluate_for_diners(
        {"gf": True, "ingredients": [_n("shrimp"), _n("beef")]},
        [{"name": "A", "constraints": ["shellfish_free"]},
         {"name": "B", "constraints": ["vegetarian"]},
         {"name": "C", "constraints": ["shellfish_free", "keto"]}],
    )
    assert r["verdict"] == "fail"
    by = {(i["constraint"], i["ingredient"]): i["diners"] for i in r["issues"]}
    assert by[("shellfish_free", "shrimp")] == ["A", "C"]
    assert by[("vegetarian", "beef")] == ["B"]
    assert by[("vegetarian", "shrimp")] == ["B"]
