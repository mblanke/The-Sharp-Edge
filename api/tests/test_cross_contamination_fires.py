"""The shared-gear warning, end to end.

`cross_contamination` has been correct and fixture-pinned since it was written, and it
had never run once against real data: no seeded recipe carried `recipe_version.equipment`,
so `needs` was always empty and the function always returned `[]`. A green test suite
over a feature that could not fire.

The chain has five links and all five must hold: the recipe names the gear, the kitchen
owns it, the kitchen's copy is not GF-dedicated, the gear is shared-risk, and a celiac is
at the table. This exercises all five, and the negative cases for the last three.
"""

from __future__ import annotations

import pytest

RECIPE = {
    "slug": "xc-cucumber-salad", "title": "Cucumber Salad", "category": "Salads",
    "base_yield": 4, "yield_word": "servings", "gf": True,
    "ingredients": [{"amount": 2, "unit": "", "name": "cucumbers"}],
    "steps": [{"text": "Slice the cucumbers."}, {"text": "Salt and drain in a colander."}],
    "notes": [],
    "equipment": [{"kind": "tool", "name": "colander", "step_index": 1}],
}


async def _kitchen(client, auth, *, gf_dedicated: bool):
    body = {"kind": "tool", "name": "colander", "count": 1, "gf_dedicated": gf_dedicated}
    r = await client.post("/api/v1/equipment", json=body, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _diner(client, auth, *, constraints: list[str]):
    r = await client.post("/api/v1/diners", json={"name": "A", "constraints": constraints},
                          headers=auth)
    assert r.status_code == 201, r.text
    return r.json()["id"]


@pytest.mark.anyio
async def test_a_celiac_is_warned_about_the_shared_colander(client, auth):
    await client.post("/api/v1/recipes", json=RECIPE, headers=auth)
    await _kitchen(client, auth, gf_dedicated=False)
    diner = await _diner(client, auth, constraints=["celiac"])

    r = await client.get(f"/api/v1/recipes/{RECIPE['slug']}/equipment-check?diners={diner}")
    assert r.status_code == 200, r.text
    xc = r.json()["cross_contamination"]
    assert [(x["name"], x["step_index"]) for x in xc] == [("colander", 1)]


@pytest.mark.anyio
async def test_a_gf_dedicated_colander_says_nothing(client, auth):
    await client.post("/api/v1/recipes", json=RECIPE, headers=auth)
    await _kitchen(client, auth, gf_dedicated=True)
    diner = await _diner(client, auth, constraints=["celiac"])

    r = await client.get(f"/api/v1/recipes/{RECIPE['slug']}/equipment-check?diners={diner}")
    assert r.json()["cross_contamination"] == []


@pytest.mark.anyio
async def test_a_table_with_no_celiac_is_not_told(client, auth):
    """Deliberate: a warning shown to a table without a celiac at it teaches cooks to
    ignore the one that matters."""
    await client.post("/api/v1/recipes", json=RECIPE, headers=auth)
    await _kitchen(client, auth, gf_dedicated=False)
    diner = await _diner(client, auth, constraints=["vegetarian"])

    r = await client.get(f"/api/v1/recipes/{RECIPE['slug']}/equipment-check?diners={diner}")
    assert r.json()["cross_contamination"] == []


@pytest.mark.anyio
async def test_the_warning_survives_an_edit_that_omits_equipment(client, auth):
    """The two halves together: the needs must survive the edit, or the warning that
    depends on them fires once and never again."""
    await client.post("/api/v1/recipes", json=RECIPE, headers=auth)
    await _kitchen(client, auth, gf_dedicated=False)
    diner = await _diner(client, auth, constraints=["celiac"])

    edit = {k: RECIPE[k] for k in ("title", "category", "base_yield", "yield_word", "gf",
                                    "ingredients", "steps", "notes")}
    await client.put(f"/api/v1/recipes/{RECIPE['slug']}", json=edit, headers=auth)

    r = await client.get(f"/api/v1/recipes/{RECIPE['slug']}/equipment-check?diners={diner}")
    assert [x["name"] for x in r.json()["cross_contamination"]] == ["colander"]
