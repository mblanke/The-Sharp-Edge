"""Gluten in the method reaches the cook, and the all-clear stops over-claiming.

The audit read ingredient rows and nothing else. A recipe that dredges beef in flour,
thickens with a roux or finishes with a splash of soy sauce — all written in the method,
where a cook writes what happens rather than what to buy — had a clean ingredient list,
and `scanned()` reported every rule run over every row and nothing found. A gluten-free
ingredient list is not a gluten-free dish (CLAUDE.md §1).
"""

from __future__ import annotations

import pytest

from app.services.gf_audit import scan_steps, scanned


def ing(name):
    return {"amount": 1, "unit": "", "name": name}


@pytest.mark.parametrize(
    "text",
    [
        "Dredge the beef in flour and brown it.",
        "Thicken with a roux.",
        "Finish with a splash of soy sauce.",
        "Toss the cutlets in panko.",
        "Serve with crusty bread.",
    ],
)
def test_gluten_in_a_step_is_found(text: str):
    assert scan_steps([{"text": text}]), f"{text!r} should be flagged"


def test_a_step_clears_the_way_an_ingredient_does():
    assert scan_steps([{"text": "Dust with rice flour."}]) == []
    assert scan_steps([{"text": "Use gluten-free breadcrumbs."}]) == []


def test_a_step_risk_says_which_step():
    risks = scan_steps([{"text": "Season and rest."}, {"text": "Dredge in flour."}])
    assert [r["step"] for r in risks] == [1]
    assert risks[0]["text"] == "Dredge in flour."


def test_the_all_clear_no_longer_covers_a_method_it_did_not_read():
    """The failing shape: a clean list over a method that is not."""
    result = scanned([ing("beef chuck"), ing("onions")],
                     [{"text": "Dredge the beef in flour and brown it."}])
    assert result["risks"] == [], "the ingredient list really is clean"
    assert result["checked"] == 2
    assert result["steps_checked"] == 1
    assert result["method_risks"], "and the dish is not"


def test_nothing_ran_is_still_not_nothing_found():
    empty = scanned([], [])
    assert empty == {"rules": empty["rules"], "checked": 0, "risks": [],
                     "steps_checked": 0, "method_risks": [], "label_checks": []}
