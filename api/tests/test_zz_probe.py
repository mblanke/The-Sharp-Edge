from __future__ import annotations
import pytest

BODY = {
    "slug": "probe-braise", "title": "Braise", "category": "Entrées",
    "base_yield": 4, "yield_word": "servings", "gf": True,
    "ingredients": [{"amount": 1, "unit": "", "name": "beef chuck"}],
    "steps": [{"text": "Brown."}, {"text": "Drain through the colander."}],
    "notes": [],
    "equipment": [{"kind": "tool", "name": "colander", "step_index": 1}],
}


async def setup_kit(client, auth):
    e = await client.post("/api/v1/equipment",
                      json={"kind": "tool", "name": "colander", "count": 1, "gf_dedicated": False},
                      headers=auth)
    assert e.status_code == 201, e.text
    d = await client.post("/api/v1/diners", json={"name": "H", "constraints": ["celiac"]}, headers=auth)
    assert d.status_code == 201, d.text
    return d.json()["id"]


@pytest.mark.anyio
async def test_restore_drops_equipment(client, auth):
    did = await setup_kit(client, auth)
    created = await client.post("/api/v1/recipes", json=BODY, headers=auth)
    assert created.status_code == 201, created.text
    slug = created.json()["slug"]

    check = await client.get(f"/api/v1/recipes/{slug}/equipment-check?diners={did}")
    print("BEFORE cross_contamination:", check.json())

    # an ordinary edit (equipment omitted — preserved by the PUT fix)
    edit = {k: BODY[k] for k in ("title", "category", "base_yield", "yield_word", "gf",
                                 "ingredients", "steps", "notes")}
    edit["steps"] = [{"text": "Brown well."}, {"text": "Drain through the colander."}]
    up = await client.put(f"/api/v1/recipes/{slug}", json=edit, headers=auth)
    assert up.status_code == 200, up.text
    print("AFTER PUT equipment:", up.json()["current_version"]["equipment"])

    # cook decides v2 was wrong, restores v1
    r = await client.post(f"/api/v1/recipes/{slug}/versions/1/restore", headers=auth)
    assert r.status_code == 200, r.text
    print("AFTER RESTORE equipment:", r.json()["current_version"]["equipment"])

    check2 = await client.get(f"/api/v1/recipes/{slug}/equipment-check?diners={did}")
    print("AFTER RESTORE cross_contamination:", check2.json())


@pytest.mark.anyio
async def test_promote_drops_equipment(client, auth):
    did = await setup_kit(client, auth)
    b = dict(BODY, slug="probe-promote")
    created = await client.post("/api/v1/recipes", json=b, headers=auth)
    assert created.status_code == 201, created.text
    slug = created.json()["slug"]
    s = await client.post(f"/api/v1/recipes/{slug}/sessions",
                          json={"scaled_yield": 4, "notes": "needed 10 more minutes"}, headers=auth)
    assert s.status_code == 201, s.text
    p = await client.post(f"/api/v1/recipes/{slug}/sessions/{s.json()['id']}/promote", headers=auth)
    assert p.status_code == 200, p.text
    print("AFTER PROMOTE equipment:", p.json()["current_version"]["equipment"])
    check = await client.get(f"/api/v1/recipes/{slug}/equipment-check?diners={did}")
    print("AFTER PROMOTE cross_contamination:", check.json())
