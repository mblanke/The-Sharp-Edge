"""A recipe's equipment needs survive an edit by a client that has never heard of them.

`recipe_version.equipment` is what `cross_contamination` reads — the shared colander,
the shared toaster, the wooden board — and it is the only input that makes a celiac
warning possible at all (CLAUDE.md §1).

Neither client decodes the field today. `RecipeUpdate.equipment` defaulted to `[]`
rather than `None`, unlike `gf` beside it, so a `PUT` from either of them replaced the
needs with nothing. The data the warning depends on erased itself on the first edit,
silently, and no test noticed because no recipe had any needs to lose.
"""

from __future__ import annotations

import pytest


@pytest.mark.anyio
async def test_an_edit_that_omits_equipment_keeps_it(client, auth):
    body = {
        "slug": "equipment-braise", "title": "Braise", "category": "Entrées", "base_yield": 4, "yield_word": "servings",
        "gf": True,
        "ingredients": [{"amount": 1, "unit": "", "name": "beef chuck"}],
        "steps": [{"text": "Brown the beef."}, {"text": "Drain through the colander."}],
        "notes": [],
        "equipment": [{"kind": "pot", "name": "Dutch oven", "min_capacity_ml": 5000},
                      {"kind": "tool", "name": "colander", "step_index": 1}],
    }
    created = await client.post("/api/v1/recipes", json=body, headers=auth)
    assert created.status_code == 201, created.text
    slug = created.json()["slug"]
    assert len(created.json()["current_version"]["equipment"]) == 2

    # Exactly what a client that cannot decode the field sends back after an edit:
    # everything it *does* know about, and no `equipment` key at all.
    edit = {k: body[k] for k in ("title", "category", "base_yield", "yield_word", "gf",
                                 "ingredients", "steps", "notes")}
    edit["steps"] = [{"text": "Brown the beef well."}, {"text": "Drain through the colander."}]
    updated = await client.put(f"/api/v1/recipes/{slug}", json=edit, headers=auth)
    assert updated.status_code == 200, updated.text

    kept = updated.json()["current_version"]["equipment"]
    assert [e["name"] for e in kept] == ["Dutch oven", "colander"], (
        "an edit from an equipment-unaware client erased the needs the celiac "
        "cross-contamination check depends on"
    )


@pytest.mark.anyio
async def test_an_edit_that_sends_equipment_replaces_it(client, auth):
    """Omitting is 'leave it alone'; sending is 'this is the list now', including empty."""
    body = {
        "slug": "equipment-simple", "title": "Simple", "category": "Sides", "base_yield": 2, "yield_word": "servings",
        "ingredients": [{"amount": 1, "unit": "", "name": "potatoes"}],
        "steps": [{"text": "Boil."}], "notes": [],
        "equipment": [{"kind": "pot", "name": "saucepan"}],
    }
    slug = (await client.post("/api/v1/recipes", json=body, headers=auth)).json()["slug"]

    body["equipment"] = [{"kind": "tool", "name": "ricer"}]
    swapped = await client.put(f"/api/v1/recipes/{slug}", json=body, headers=auth)
    assert [e["name"] for e in swapped.json()["current_version"]["equipment"]] == ["ricer"]

    body["equipment"] = []
    cleared = await client.put(f"/api/v1/recipes/{slug}", json=body, headers=auth)
    assert cleared.json()["current_version"]["equipment"] == []


@pytest.mark.anyio
async def test_restoring_a_version_keeps_its_equipment(client, auth):
    """Bringing a recipe back is not the moment to drop what it is cooked in."""
    body = {
        "slug": "equipment-restore", "title": "Restore", "category": "Entrées",
        "base_yield": 2, "yield_word": "servings",
        "ingredients": [{"amount": 1, "unit": "", "name": "beef"}],
        "steps": [{"text": "Brown."}, {"text": "Drain in the colander."}], "notes": [],
        "equipment": [{"kind": "tool", "name": "colander", "step_index": 1}],
    }
    slug = (await client.post("/api/v1/recipes", json=body, headers=auth)).json()["slug"]

    body["steps"] = [{"text": "Brown well."}]
    body["equipment"] = []
    await client.put(f"/api/v1/recipes/{slug}", json=body, headers=auth)

    restored = await client.post(f"/api/v1/recipes/{slug}/versions/1/restore", headers=auth)
    assert restored.status_code == 200, restored.text
    kept = [e["name"] for e in restored.json()["current_version"]["equipment"]]
    assert kept == ["colander"], "restoring v1 lost the gear v1 needed"


@pytest.mark.anyio
async def test_promoting_a_cook_keeps_the_equipment(client, auth):
    """Promote carries the body over unchanged, and the gear is part of the body."""
    body = {
        "slug": "equipment-promote", "title": "Promote", "category": "Entrées",
        "base_yield": 2, "yield_word": "servings",
        "ingredients": [{"amount": 1, "unit": "", "name": "beef"}],
        "steps": [{"text": "Brown."}], "notes": [],
        "equipment": [{"kind": "pot", "name": "Dutch oven", "min_capacity_ml": 5000}],
    }
    slug = (await client.post("/api/v1/recipes", json=body, headers=auth)).json()["slug"]
    session = await client.post(f"/api/v1/recipes/{slug}/sessions",
                                json={"scaled_yield": 2, "notes": "needed longer"}, headers=auth)
    sid = session.json()["id"]

    promoted = await client.post(f"/api/v1/recipes/{slug}/sessions/{sid}/promote", headers=auth)
    assert promoted.status_code == 200, promoted.text
    kept = [e["name"] for e in promoted.json()["current_version"]["equipment"]]
    assert kept == ["Dutch oven"], "promoting a cook note dropped the gear"
