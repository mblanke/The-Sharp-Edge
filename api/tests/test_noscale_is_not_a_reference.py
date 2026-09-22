"""Ticking "Doesn't scale" must not take a dinner out of the celiac sweep.

The audit skipped any recipe marked `noscale`, treating the flag as "this is a reference
card". It is not: "Reference" is a category — the hidden-gluten card is one, and scanning
it would flag every term it exists to list — while `noscale` says the arithmetic does not
apply, which is true of a single omelette and of a bake that cannot be doubled. A cook who
ticked the box on a real dinner got the all-clear tick beside it (CLAUDE.md §1).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.services.gf_audit import audit


@dataclass
class _Version:
    ingredients: list[dict]
    steps: list[dict] = field(default_factory=list)
    is_current: bool = True


@dataclass
class _Recipe:
    slug: str
    title: str
    category: str
    gf: bool = False
    noscale: bool = False
    versions: list[_Version] = field(default_factory=list)


def _risky(**kw):
    return _Recipe(versions=[_Version([{"amount": 1, "unit": "", "name": "soy sauce"}])], **kw)


def test_a_noscale_dinner_is_still_audited():
    row, = audit([_risky(slug="one-omelette", title="One Omelette",
                         category="Breakfast", gf=True, noscale=True)])
    assert row["verdict"] == "warning", "marked GF, contains soy sauce, and does not scale"
    assert row["risks"], "the soy sauce has to reach the sweep"


def test_a_reference_card_is_reported_and_not_scanned():
    row, = audit([_risky(slug="gf-reference", title="Hidden Gluten",
                         category="Reference", noscale=True)])
    assert row["verdict"] == "reference"
    assert row["risks"] == [], "a card that lists the terms must not be flagged for them"


def test_a_reference_card_is_reported_even_when_it_scales():
    row, = audit([_risky(slug="knife-care", title="Knife Care", category="Reference")])
    assert row["verdict"] == "reference"
