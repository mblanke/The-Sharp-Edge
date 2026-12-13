"""/api/v1/equipment and the batterie's effect on the recipe routes.

The arithmetic is pinned by test_equipment.py and shared/fixtures; these tests
cover the wire: CRUD and its events, the kind vocabulary, the scale ceiling on
/ceiling and /scale, the equipment check and its celiac gate, and the
missing-equipment count on a pantry-ranked list.
"""

import asyncio
import uuid

import pytest

from app.services.events import bus
from tests.test_diners_api import diner

pytestmark = pytest.mark.usefixtures("rows_past_the_gate")

STEW = {
    "slug": "big-stew", "title": "Big Stew", "category": "Soups & Stews",
    "base_yield": 4, "yield_word": "servings", "gf": True,
    "ingredients": [
        {"amount": 2000, "unit": "ml", "name": "beef broth"},
        {"amount": 0, "unit": "", "name": "salt"},
    ],
    "steps": [{"text": "Brown."}, {"text": "Simmer."}, {"text": "Drain the pasta."}],
    "equipment": [
        {"kind": "pot", "name": "Dutch oven", "min_capacity_ml": 5000, "step_index": 1},
        {"kind": "tool", "name": "colander", "step_index": 2},
    ],
}


def _problem(response, status: int) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    return response.json()


async def gear(client, auth, kind: str, name: str, **extra) -> dict:
    res = await client.post(
        "/api/v1/equipment", json={"kind": kind, "name": name, **extra}, headers=auth
    )
    assert res.status_code == 201, res.text
    return res.json()


async def seed_recipe(client, auth, recipe=STEW) -> dict:
    res = await client.post("/api/v1/recipes", json=recipe, headers=auth)
    assert res.status_code == 201, res.text
    return res.json()


async def test_crud(client, auth):
    assert (await client.get("/api/v1/equipment")).json() == []

    item = await gear(
        client, auth, "pot", "  Dutch oven  ", capacity_ml=6000, count=1, notes="enamelled"
    )
    assert item["name"] == "Dutch oven"
    assert item["capacity_ml"] == 6000
    assert item["gf_dedicated"] is False
    assert item["count"] == 1
    assert item["created_at"]
    uuid.UUID(item["id"])

    res = await client.put(
        f"/api/v1/equipment/{item['id']}",
        json={"kind": "pot", "name": "Dutch oven", "capacity_ml": 5000, "count": 2,
              "gf_dedicated": True, "notes": None},
        headers=auth,
    )
    assert res.status_code == 200, res.text
    assert (res.json()["capacity_ml"], res.json()["count"], res.json()["gf_dedicated"]) == (5000, 2, True)
    assert res.json()["notes"] is None

    assert (await client.delete(f"/api/v1/equipment/{item['id']}", headers=auth)).status_code == 204
    assert (await client.get("/api/v1/equipment")).json() == []


async def test_listed_by_kind_then_name(client, auth):
    await gear(client, auth, "tool", "zester")
    await gear(client, auth, "pot", "stockpot", capacity_ml=12000)
    await gear(client, auth, "pot", "Milk pan", capacity_ml=800)
    await gear(client, auth, "appliance", "stand mixer")
    listed = (await client.get("/api/v1/equipment")).json()
    assert [(i["kind"], i["name"]) for i in listed] == [
        ("appliance", "stand mixer"),
        ("pot", "Milk pan"),
        ("pot", "stockpot"),
        ("tool", "zester"),
    ]


async def test_writes_need_the_token_and_unknown_ids_are_404(client, auth):
    body = {"kind": "pot", "name": "pan"}
    assert (await client.post("/api/v1/equipment", json=body)).status_code == 401
    ghost = uuid.uuid4()
    assert (await client.put(f"/api/v1/equipment/{ghost}", json=body)).status_code == 401
    assert (await client.delete(f"/api/v1/equipment/{ghost}")).status_code == 401
    _problem(await client.put(f"/api/v1/equipment/{ghost}", json=body, headers=auth), 404)
    _problem(await client.delete(f"/api/v1/equipment/{ghost}", headers=auth), 404)


async def test_the_kind_vocabulary_is_checked(client, auth):
    body = _problem(
        await client.post("/api/v1/equipment", json={"kind": "pott", "name": "x"}, headers=auth), 422
    )
    assert "pott" in str(body["errors"])
    _problem(await client.post("/api/v1/equipment", json={"kind": "pot", "name": " "}, headers=auth), 422)
    _problem(
        await client.post(
            "/api/v1/equipment", json={"kind": "pot", "name": "x", "capacity_ml": 0}, headers=auth
        ),
        422,
    )
    _problem(
        await client.post(
            "/api/v1/equipment", json={"kind": "pot", "name": "x", "count": -1}, headers=auth
        ),
        422,
    )


async def test_writes_announce_an_equipment_changed_event(client, auth):
    async with bus.subscribe(["equipment"]) as sub:
        item = await gear(client, auth, "pot", "stockpot", capacity_ml=12000)
        added = await asyncio.wait_for(sub.get(), 2)
        await client.put(
            f"/api/v1/equipment/{item['id']}",
            json={"kind": "pot", "name": "stockpot", "capacity_ml": 10000},
            headers=auth,
        )
        changed = await asyncio.wait_for(sub.get(), 2)
        await client.delete(f"/api/v1/equipment/{item['id']}", headers=auth)
        removed = await asyncio.wait_for(sub.get(), 2)

    assert [e["kind"] for e in (added, changed, removed)] == ["equipment.changed"] * 3
    assert added["topic"] == "equipment"
    assert added["payload"] == {"added": [item["id"]], "name": "stockpot"}
    assert changed["payload"] == {"changed": [item["id"]], "name": "stockpot"}
    assert removed["payload"] == {"removed": [item["id"]], "name": "stockpot"}


async def test_a_version_carries_what_it_needs(client, auth):
    created = await seed_recipe(client, auth)
    # needs keep their null fields, like every other nullable on the payload
    assert created["current_version"]["equipment"] == [
        {"kind": "pot", "name": "Dutch oven", "min_capacity_ml": 5000, "step_index": 1},
        {"kind": "tool", "name": "colander", "min_capacity_ml": None, "step_index": 2},
    ]

    # an edit carries its own list; a recipe saved without one has none
    res = await client.put(
        "/api/v1/recipes/big-stew",
        json={
            "ingredients": STEW["ingredients"],
            "steps": STEW["steps"],
            "equipment": [{"kind": "oven"}],
        },
        headers=auth,
    )
    assert res.json()["current_version"]["equipment"] == [
        {"kind": "oven", "name": None, "min_capacity_ml": None, "step_index": None}
    ]
    v1 = (await client.get("/api/v1/recipes/big-stew/versions/1")).json()
    assert [e["kind"] for e in v1["equipment"]] == ["pot", "tool"]

    plain = await client.post(
        "/api/v1/recipes",
        json={**STEW, "slug": "no-gear", "equipment": []},
        headers=auth,
    )
    assert plain.json()["current_version"]["equipment"] == []
    _problem(
        await client.post(
            "/api/v1/recipes",
            json={**STEW, "slug": "bad-gear", "equipment": [{"kind": "cauldron"}]},
            headers=auth,
        ),
        422,
    )


async def test_the_ceiling_is_the_largest_vessel(client, auth):
    await seed_recipe(client, auth)
    # nothing with a capacity yet: no ceiling to give
    empty = (await client.get("/api/v1/recipes/big-stew/ceiling")).json()
    assert empty["max_factor"] is None and empty["limiting"] is None
    assert empty["volume_ml"] == 2000 and empty["complete"] is True
    assert (await client.post("/api/v1/recipes/big-stew/scale", json={"target_yield": 8})).json()["ceiling"] is None

    await gear(client, auth, "pot", "milk pan", capacity_ml=800)
    await gear(client, auth, "pot", "stockpot", capacity_ml=12000)
    await gear(client, auth, "tool", "ladle")  # no capacity, never the limit

    ceiling = (await client.get("/api/v1/recipes/big-stew/ceiling")).json()
    assert ceiling["limiting"] == "stockpot"
    assert ceiling["capacity_ml"] == 12000
    assert ceiling["max_factor"] == 4.8  # 12000 × 0.8 headroom / 2000 ml
    assert ceiling["volume_ml"] == 2000

    scaled = await client.post("/api/v1/recipes/big-stew/scale", json={"target_yield": 8})
    assert scaled.status_code == 200
    assert scaled.json()["ceiling"] == ceiling

    _problem(await client.get("/api/v1/recipes/ghost/ceiling"), 404)


async def test_the_server_does_not_clamp_to_the_ceiling(client, auth):
    """A cook who knows they will use two pots is right; the clients clamp."""
    await seed_recipe(client, auth)
    await gear(client, auth, "pot", "milk pan", capacity_ml=800)
    res = await client.post("/api/v1/recipes/big-stew/scale", json={"target_yield": 16})
    assert res.status_code == 200, res.text
    assert res.json()["ceiling"]["max_factor"] == 0.3  # already does not fit
    assert res.json()["ingredients"][0]["display"] == "8000 ml"


async def test_equipment_check_lists_what_is_missing(client, auth):
    await seed_recipe(client, auth)
    check = (await client.get("/api/v1/recipes/big-stew/equipment-check")).json()
    assert check["missing"] == [
        {"kind": "pot", "name": "Dutch oven", "min_capacity_ml": 5000, "step_index": 1},
        {"kind": "tool", "name": "colander", "min_capacity_ml": None, "step_index": 2},
    ]
    assert check["cross_contamination"] == []

    await gear(client, auth, "pot", "Dutch oven", capacity_ml=6000)
    check = (await client.get("/api/v1/recipes/big-stew/equipment-check")).json()
    assert [n["kind"] for n in check["missing"]] == ["tool"]

    # a pot too small does not satisfy a minimum capacity
    await client.post("/api/v1/recipes", json={**STEW, "slug": "huge"}, headers=auth)
    small = await gear(client, auth, "tool", "colander")
    assert (await client.get("/api/v1/recipes/big-stew/equipment-check")).json()["missing"] == []
    await client.put(
        f"/api/v1/equipment/{small['id']}",
        json={"kind": "tool", "name": "colander", "count": 0},
        headers=auth,
    )
    assert [n["kind"] for n in (await client.get("/api/v1/recipes/big-stew/equipment-check")).json()["missing"]] == ["tool"]

    _problem(await client.get("/api/v1/recipes/ghost/equipment-check"), 404)


async def test_cross_contamination_is_only_computed_for_a_celiac_table(client, auth):
    await seed_recipe(client, auth)
    await gear(client, auth, "pot", "Dutch oven", capacity_ml=6000)
    await gear(client, auth, "tool", "colander")  # shared: keeps gluten

    anyone = await diner(client, auth, "Bea")
    celiac = await diner(client, auth, "Ann", "celiac")

    assert (await client.get("/api/v1/recipes/big-stew/equipment-check")).json()["cross_contamination"] == []
    without = await client.get(
        "/api/v1/recipes/big-stew/equipment-check", params={"diners": anyone["id"]}
    )
    assert without.json()["cross_contamination"] == []

    with_celiac = await client.get(
        "/api/v1/recipes/big-stew/equipment-check",
        params={"diners": f"{anyone['id']},{celiac['id']}"},
    )
    assert with_celiac.json()["cross_contamination"] == [
        {"step_index": 2, "kind": "tool", "name": "colander"}
    ]

    # gear kept gluten-free is not a risk
    listed = (await client.get("/api/v1/equipment")).json()
    colander = next(i for i in listed if i["name"] == "colander")
    await client.put(
        f"/api/v1/equipment/{colander['id']}",
        json={"kind": "tool", "name": "colander", "gf_dedicated": True},
        headers=auth,
    )
    safe = await client.get(
        "/api/v1/recipes/big-stew/equipment-check", params={"diners": celiac["id"]}
    )
    assert safe.json()["cross_contamination"] == []

    _problem(
        await client.get(
            "/api/v1/recipes/big-stew/equipment-check", params={"diners": str(uuid.uuid4())}
        ),
        404,
    )


async def test_the_ranked_list_counts_missing_gear(client, auth):
    await seed_recipe(client, auth)
    await client.post(
        "/api/v1/recipes",
        json={**STEW, "slug": "simple-soup", "equipment": []},
        headers=auth,
    )
    await client.post("/api/v1/pantry", json={"names": ["beef broth"]}, headers=auth)

    plain = (await client.get("/api/v1/recipes")).json()
    assert all(c["missing_equipment"] is None for c in plain)

    ranked = (await client.get("/api/v1/recipes", params={"rank": "pantry"})).json()
    by_slug = {c["slug"]: c for c in ranked}
    assert by_slug["big-stew"]["missing_equipment"] == 2
    assert by_slug["simple-soup"]["missing_equipment"] == 0

    await gear(client, auth, "pot", "Dutch oven", capacity_ml=6000)
    ranked = (await client.get("/api/v1/recipes", params={"rank": "pantry"})).json()
    assert {c["slug"]: c["missing_equipment"] for c in ranked} == {"big-stew": 1, "simple-soup": 0}
