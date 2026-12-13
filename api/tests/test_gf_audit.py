"""Hidden-gluten audit rules (F3) — celiac safety is load-bearing."""

import pytest

from app.services.gf_audit import scan_ingredients

pytestmark = pytest.mark.usefixtures("rows_past_the_gate")


def ing(name, note=None):
    return {"amount": 1, "unit": "", "name": name, **({"note": note} if note else {})}


def test_classic_hidden_gluten_terms_flag():
    for name in [
        "soy sauce",
        "Worcestershire sauce",
        "malt vinegar",
        "all-purpose flour",
        "panko",
        "hoisin sauce",
        "oyster sauce",
        "beer (for the batter)",
        "chicken bouillon cube",
        "wasabi oil",
    ]:
        assert scan_ingredients([ing(name)]), f"{name} should be flagged"


def test_cleared_phrasings_pass():
    for name in [
        "GF tamari",
        "gluten-free soy sauce",
        "soy sauce (certified GF)",
        "rice flour",
        "almond flour",
        "buckwheat flour",
        "sweet Hungarian paprika (certified GF)",
    ]:
        assert scan_ingredients([ing(name)]) == [], f"{name} should pass"


def test_a_note_clears_a_name_only_when_the_claim_is_about_the_name():
    """A claim needs a subject, and the default subject is the name beside it.

    "use GF tamari" claims gluten-free about the *tamari*. The soy sauce in the pot is
    still soy sauce and the note is an instruction to swap it, which is what `swap`
    exists to say (CLAUDE.md §1). This used to clear — while the same sentence written
    the notebook's own way, "soy sauce (or tamari for gluten-free)", a real seeded line,
    flagged. One of the two had to move, and silence was the wrong one to keep.
    """
    assert scan_ingredients([ing("soy sauce", note="gluten-free")]) == []
    assert scan_ingredients([ing("soy sauce", note="certified GF")]) == []
    assert scan_ingredients([ing("soy sauce", note="use GF tamari")])
    assert scan_ingredients([ing("soy sauce", note="out of tamari")])


def test_a_product_in_an_aside_does_not_clear_the_name():
    """The name is the pot; a note or a bracket beside it is a qualifier, not the pot.

    Both were folded into the name with a plain space — which `CLAUSE` does not split on
    — so one cleared product word anywhere in the row cleared every rule in it. Fourteen
    of fourteen realistic notes on all-purpose flour scanned clean, and `scanned()`
    reported twenty-five rules run and nothing found.
    """
    for name, note in [
        ("all-purpose flour", "rice flour for dusting"),
        ("all-purpose flour", "do not use rice flour"),
        ("soy sauce", "out of tamari"),
        ("all-purpose flour (rice flour also works)", None),
        ("panko breadcrumbs (rice flour ok)", None),
        ("soy sauce (tamari in the door)", None),
    ]:
        assert scan_ingredients([ing(name, note)]), f"{name!r} / {note!r} should be flagged"


def test_safe_ingredients_never_flag():
    for name in ["beef chuck, cubed", "sweet paprika", "yellow onions", "butter", "salt"]:
        assert scan_ingredients([ing(name)]) == [], name


def test_word_boundaries_avoid_false_positives():
    # 'ryegrass honey' shouldn't flag 'rye'? — it would ('rye' word)… but
    # 'cauliflower' must not flag 'flour', 'wheatgrass-free' edge left strict.
    assert scan_ingredients([ing("cauliflower florets")]) == []
    assert scan_ingredients([ing("maltodextrin-free cocoa")]) == []


async def test_audit_endpoint_reports_warning_and_candidate(client, auth):
    base = {
        "category": "Entrées",
        "base_yield": 4,
        "yield_word": "servings",
        "steps": [{"text": "Cook."}],
    }
    # flagged GF but contains soy sauce → warning
    await client.post(
        "/api/v1/recipes",
        json={**base, "slug": "bad-gf", "title": "Mislabeled Stirfry", "gf": True,
              "ingredients": [ing("soy sauce")]},
        headers=auth,
    )
    # not flagged GF and totally clean → candidate
    await client.post(
        "/api/v1/recipes",
        json={**base, "slug": "clean", "title": "Plain Roast", "gf": False,
              "ingredients": [ing("chicken thighs")]},
        headers=auth,
    )
    # correctly-GF recipe → ok
    await client.post(
        "/api/v1/recipes",
        json={**base, "slug": "good-gf", "title": "Tamari Stirfry", "gf": True,
              "ingredients": [ing("GF tamari")]},
        headers=auth,
    )

    assert (await client.get("/api/v1/admin/gf-audit")).status_code == 401
    res = await client.get("/api/v1/admin/gf-audit", headers=auth)
    body = res.json()
    assert [w["slug"] for w in body["warnings"]] == ["bad-gf"]
    assert "soy sauce" in body["warnings"][0]["risks"][0]["ingredient"]
    assert [c["slug"] for c in body["candidates"]] == ["clean"]
    assert body["ok"] == 1


@pytest.mark.anyio
async def test_reference_cards_are_reported_not_dropped(client, auth):
    """A `noscale` card leaves the sweep, and has to say so.

    The hidden-gluten card is `noscale` and must not be audited — it lists every term the
    rules look for, so scanning it flags all of them. But the skip was silent, so marking
    any recipe `noscale` removed it from the celiac sweep with no trace (CLAUDE.md §1).
    """
    body = {"slug": "audit-reference-card", "title": "A Reference", "category": "Reference",
            "base_yield": 1, "yield_word": "card", "noscale": True, "gf": False,
            "ingredients": [{"amount": 0, "unit": "", "name": "soy sauce"}],
            "steps": [{"text": "Read it."}], "notes": []}
    assert (await client.post("/api/v1/recipes", json=body, headers=auth)).status_code == 201

    r = await client.get("/api/v1/admin/gf-audit", headers=auth)
    assert r.status_code == 200, r.text
    data = r.json()

    slugs = {x["slug"] for x in data["reference"]}
    assert "audit-reference-card" in slugs, "a noscale card vanished from the sweep"
    # And it is not scanned: its own gluten terms must not become warnings.
    assert "audit-reference-card" not in {x["slug"] for x in data["warnings"]}
