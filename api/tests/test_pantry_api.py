"""/api/v1/pantry — what is in the house, and what it lets you make.

The ranking itself is pinned by test_pantry.py and shared/fixtures; these tests
cover the wire: the merge-key upsert, the events, from-shopping, and the ranked
recipe list.
"""

import asyncio

from app.services.events import bus

GOULASH = {
    "slug": "goulash", "title": "Goulash", "category": "Soups & Stews",
    "base_yield": 6, "yield_word": "servings", "gf": True,
    "ingredients": [
        {"amount": 2, "unit": "lb", "name": "beef chuck, cubed"},
        {"amount": 3, "unit": "tbsp", "name": "sweet Hungarian paprika"},
        {"amount": 3, "unit": "cup", "name": "beef broth"},
        {"amount": 0, "unit": "", "name": "salt and pepper, to taste"},
    ],
    "steps": [{"text": "Brown the beef."}],
}

PANCAKES = {
    "slug": "pancakes", "title": "Pancakes", "category": "Breakfast",
    "base_yield": 4, "yield_word": "servings",
    "ingredients": [
        {"amount": 1, "unit": "cup", "name": "flour"},
        {"amount": 1, "unit": "cup", "name": "milk"},
        {"amount": 2, "unit": "", "name": "eggs"},
        {"amount": 0, "unit": "", "name": "salt"},
    ],
    "steps": [{"text": "Mix and fry."}],
}

REFERENCE = {
    "slug": "gf-reference", "title": "Hidden Gluten", "category": "Reference",
    "base_yield": 1, "yield_word": "card", "noscale": True,
    "ingredients": [{"amount": 1, "unit": "", "name": "soy sauce"}],
    "steps": [],
}


async def seed(client, auth, *recipes):
    for r in recipes:
        assert (await client.post("/api/v1/recipes", json=r, headers=auth)).status_code == 201


def _problem(response, status):
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")


async def test_pantry_starts_empty_and_reads_without_a_token(client):
    r = await client.get("/api/v1/pantry")
    assert r.status_code == 200
    assert r.json() == []


async def test_writes_need_the_token(client):
    assert (await client.post("/api/v1/pantry", json={"names": ["eggs"]})).status_code == 401
    assert (await client.delete("/api/v1/pantry/egg")).status_code == 401
    assert (await client.post("/api/v1/pantry/from-shopping")).status_code == 401


async def test_upsert_merges_on_the_shopping_key(client, auth):
    """"Yellow Onions" and "yellow onion" are one item; the first spelling stays."""
    r = await client.post(
        "/api/v1/pantry",
        json={"names": ["Yellow Onions", "yellow onion", "   ", "Eggs", "yellow onion, diced"]},
        headers=auth,
    )
    assert r.status_code == 200, r.text
    items = r.json()
    assert [i["key"] for i in items] == ["egg", "yellow onion"]  # ordered by name
    assert [i["name"] for i in items] == ["Eggs", "Yellow Onions"]
    assert all(i["added_at"] for i in items)

    again = await client.post("/api/v1/pantry", json={"names": ["yellow onion"]}, headers=auth)
    assert [(i["key"], i["name"]) for i in again.json()] == [("egg", "Eggs"), ("yellow onion", "Yellow Onions")]


async def test_add_announces_a_pantry_changed_event(client, auth):
    async with bus.subscribe(["pantry"]) as sub:
        await client.post("/api/v1/pantry", json={"names": ["Yellow Onions"]}, headers=auth)
        event = await asyncio.wait_for(sub.get(), 2)
    assert event["kind"] == "pantry.changed"
    assert event["topic"] == "pantry"
    assert event["payload"] == {"added": ["yellow onion"]}


async def test_re_adding_what_is_already_there_is_silent(client, auth):
    await client.post("/api/v1/pantry", json={"names": ["eggs"]}, headers=auth)
    async with bus.subscribe(["pantry"]) as sub:
        r = await client.post("/api/v1/pantry", json={"names": ["Egg"]}, headers=auth)
        assert r.status_code == 200
        assert sub._queue.empty()


async def test_delete_by_key_or_by_name(client, auth):
    await client.post("/api/v1/pantry", json={"names": ["Yellow Onions", "Eggs"]}, headers=auth)
    async with bus.subscribe(["pantry"]) as sub:
        r = await client.delete("/api/v1/pantry/yellow%20onion", headers=auth)
        assert r.status_code == 204
        event = await asyncio.wait_for(sub.get(), 2)
    assert event["payload"] == {"removed": ["yellow onion"]}

    # a display name finds its key too
    assert (await client.delete("/api/v1/pantry/Eggs", headers=auth)).status_code == 204
    assert (await client.get("/api/v1/pantry")).json() == []

    _problem(await client.delete("/api/v1/pantry/nothing-here", headers=auth), 404)


async def test_checked_shopping_lines_move_into_the_pantry(client, auth):
    await seed(client, auth, GOULASH)
    added = await client.post("/api/v1/shopping/add", json={"slug": "goulash"}, headers=auth)
    items = added.json()["items"]
    beef = next(i for i in items if "beef chuck" in i["name"])
    r = await client.patch(f"/api/v1/shopping/{beef['id']}", json={"checked": True}, headers=auth)
    assert r.status_code == 200

    r = await client.post("/api/v1/pantry/from-shopping", headers=auth)
    assert r.status_code == 200, r.text
    assert [i["key"] for i in r.json()] == ["beef chuck"]
    assert r.json()[0]["name"] == "beef chuck, cubed"
    # the list itself is left alone
    left = (await client.get("/api/v1/shopping")).json()["items"]
    assert any("beef chuck" in i["name"] and i["checked"] for i in left)


async def test_ranked_list_puts_the_nearest_meal_first(client, auth):
    await seed(client, auth, GOULASH, PANCAKES, REFERENCE)
    await client.post(
        "/api/v1/pantry",
        json={"names": ["Beef chuck, cubed", "Sweet Hungarian Paprika", "eggs"]},
        headers=auth,
    )

    plain = (await client.get("/api/v1/recipes")).json()
    assert {c["slug"] for c in plain} == {"goulash", "pancakes", "gf-reference"}
    assert all(c["missing"] is None and c["missing_names"] is None for c in plain)

    r = await client.get("/api/v1/recipes", params={"rank": "pantry"})
    assert r.status_code == 200, r.text
    ranked = r.json()
    assert [c["slug"] for c in ranked] == ["goulash", "pancakes"]  # the reference card is not a meal
    assert ranked[0]["missing"] == 1
    assert ranked[0]["missing_names"] == ["beef broth"]
    assert ranked[1]["missing"] == 2
    assert ranked[1]["missing_names"] == ["flour", "milk"]

    r = await client.get("/api/v1/recipes", params={"rank": "pantry", "max_missing": 1})
    assert [c["slug"] for c in r.json()] == ["goulash"]

    # the other filters still apply first
    r = await client.get("/api/v1/recipes", params={"rank": "pantry", "category": "Breakfast"})
    assert [c["slug"] for c in r.json()] == ["pancakes"]


async def test_rank_vocabulary_is_checked(client):
    _problem(await client.get("/api/v1/recipes", params={"rank": "alphabet"}), 422)
    _problem(await client.get("/api/v1/recipes", params={"rank": "pantry", "max_missing": -1}), 422)
