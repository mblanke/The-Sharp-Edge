"""/api/v1/diners and the verdicts on the recipe routes.

The rules are pinned by test_constraints.py and shared/fixtures; these tests cover
the wire: CRUD, the vocabulary check, and a table of diners against the recipe
list and one recipe.
"""

import uuid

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
    "base_yield": 4, "yield_word": "servings", "gf": False,
    "ingredients": [
        {"amount": 1, "unit": "cup", "name": "flour"},
        {"amount": 1, "unit": "cup", "name": "milk"},
        {"amount": 2, "unit": "", "name": "eggs"},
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


async def diner(client, auth, name, *constraints, household=True):
    r = await client.post(
        "/api/v1/diners",
        json={"name": name, "constraints": list(constraints), "household": household},
        headers=auth,
    )
    assert r.status_code == 201, r.text
    return r.json()


def _problem(response, status):
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    return response.json()


async def test_crud(client, auth):
    assert (await client.get("/api/v1/diners")).json() == []

    a = await diner(client, auth, "  A  ", "celiac")
    assert a["name"] == "A"
    assert a["constraints"] == ["celiac"]
    assert a["household"] is True
    assert a["created_at"]
    uuid.UUID(a["id"])

    r = await client.put(
        f"/api/v1/diners/{a['id']}",
        json={"name": "Anna", "constraints": ["celiac", "nut_free"], "household": False},
        headers=auth,
    )
    assert r.status_code == 200, r.text
    updated = r.json()
    assert updated.pop("created_at")  # SQLite hands it back naive; only its presence is checked
    a.pop("created_at")
    assert updated == {**a, "name": "Anna", "constraints": ["celiac", "nut_free"], "household": False}

    r = await client.delete(f"/api/v1/diners/{a['id']}", headers=auth)
    assert r.status_code == 204
    assert (await client.get("/api/v1/diners")).json() == []


async def test_household_first_then_guests_by_name(client, auth):
    await diner(client, auth, "Zed")
    await diner(client, auth, "aunt", household=False)
    await diner(client, auth, "Bea")
    assert [d["name"] for d in (await client.get("/api/v1/diners")).json()] == ["Bea", "Zed", "aunt"]


async def test_writes_need_the_token_and_unknown_ids_are_404(client, auth):
    body = {"name": "A", "constraints": []}
    assert (await client.post("/api/v1/diners", json=body)).status_code == 401
    ghost = uuid.uuid4()
    assert (await client.put(f"/api/v1/diners/{ghost}", json=body)).status_code == 401
    assert (await client.delete(f"/api/v1/diners/{ghost}")).status_code == 401
    _problem(await client.put(f"/api/v1/diners/{ghost}", json=body, headers=auth), 404)
    _problem(await client.delete(f"/api/v1/diners/{ghost}", headers=auth), 404)


async def test_constraint_vocabulary_is_checked(client, auth):
    """A misspelt "celiac" must not become a diner with no constraints."""
    body = _problem(
        await client.post("/api/v1/diners", json={"name": "A", "constraints": ["keto"]}, headers=auth),
        422,
    )
    assert "keto" in str(body["errors"])
    _problem(await client.post("/api/v1/diners", json={"name": "   ", "constraints": []}, headers=auth), 422)
    repeated = await diner(client, auth, "B", "vegan", "vegan", "celiac")
    assert repeated["constraints"] == ["vegan", "celiac"]


async def test_verdicts_on_the_recipe_list(client, auth):
    await seed(client, auth, GOULASH, PANCAKES, REFERENCE)
    a = await diner(client, auth, "A", "celiac")
    b = await diner(client, auth, "B", "celiac")
    c = await diner(client, auth, "C", "vegetarian")

    plain = (await client.get("/api/v1/recipes")).json()
    assert all(card["verdict"] is None and card["issues"] is None for card in plain)

    r = await client.get("/api/v1/recipes", params={"diners": f"{a['id']},{b['id']}"})
    assert r.status_code == 200, r.text
    cards = {card["slug"]: card for card in r.json()}
    assert cards["goulash"]["verdict"] == "ok"
    assert cards["goulash"]["issues"] == []
    assert cards["pancakes"]["verdict"] == "fail"
    flour = cards["pancakes"]["issues"][0]
    assert flour["constraint"] == "celiac"
    assert flour["ingredient"] == "flour"
    assert flour["severity"] == "fail"
    assert flour["diners"] == ["A", "B"]  # both names on the one issue
    assert cards["gf-reference"]["verdict"] is None  # not a meal

    r = await client.get("/api/v1/recipes", params={"diners": c["id"]})
    cards = {card["slug"]: card for card in r.json()}
    assert cards["pancakes"]["verdict"] == "ok"
    assert cards["goulash"]["verdict"] == "fail"
    assert [(i["ingredient"], i["diners"]) for i in cards["goulash"]["issues"]] == [
        ("beef chuck, cubed", ["C"]),
        ("beef broth", ["C"]),
    ]


async def test_diners_and_the_pantry_ranking_combine(client, auth):
    await seed(client, auth, GOULASH, PANCAKES)
    a = await diner(client, auth, "A", "celiac")
    await client.post("/api/v1/pantry", json={"names": ["flour", "milk", "eggs"]}, headers=auth)
    r = await client.get("/api/v1/recipes", params={"rank": "pantry", "diners": a["id"]})
    assert r.status_code == 200, r.text
    cards = r.json()
    assert [c["slug"] for c in cards] == ["pancakes", "goulash"]
    assert cards[0]["missing"] == 0 and cards[0]["verdict"] == "fail"
    assert cards[1]["missing"] == 3 and cards[1]["verdict"] == "ok"


async def test_unknown_diner_ids(client, auth):
    await seed(client, auth, GOULASH)
    _problem(await client.get("/api/v1/recipes", params={"diners": str(uuid.uuid4())}), 404)
    _problem(await client.get("/api/v1/recipes", params={"diners": "not-an-id"}), 422)
    _problem(await client.get("/api/v1/recipes/goulash/constraints", params={"diners": str(uuid.uuid4())}), 404)


async def test_one_recipe_against_diners_or_constraints(client, auth):
    await seed(client, auth, GOULASH, PANCAKES, REFERENCE)
    a = await diner(client, auth, "A", "celiac")

    r = await client.get("/api/v1/recipes/pancakes/constraints", params={"constraints": "celiac"})
    assert r.status_code == 200, r.text
    assert r.json()["verdict"] == "fail"
    assert r.json()["issues"][0]["diners"] == []  # an ad-hoc constraint has no diner

    r = await client.get("/api/v1/recipes/goulash/constraints", params={"constraints": "celiac"})
    assert r.json() == {"verdict": "ok", "issues": []}

    r = await client.get("/api/v1/recipes/pancakes/constraints", params={"diners": a["id"]})
    assert r.json()["verdict"] == "fail"
    assert r.json()["issues"][0]["diners"] == ["A"]

    # both: the union, with only real names on the issues
    r = await client.get(
        "/api/v1/recipes/goulash/constraints",
        params={"diners": a["id"], "constraints": "vegetarian"},
    )
    assert r.json()["verdict"] == "fail"
    assert {i["constraint"] for i in r.json()["issues"]} == {"vegetarian"}
    assert all(i["diners"] == [] for i in r.json()["issues"])

    _problem(await client.get("/api/v1/recipes/pancakes/constraints", params={"constraints": "celiac,keto"}), 422)
    _problem(await client.get("/api/v1/recipes/pancakes/constraints"), 422)
    _problem(await client.get("/api/v1/recipes/gf-reference/constraints", params={"constraints": "celiac"}), 400)
    _problem(await client.get("/api/v1/recipes/nope/constraints", params={"constraints": "celiac"}), 404)
