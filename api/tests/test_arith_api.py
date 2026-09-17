"""Grams on /scale, the baker's formula, and pan scaling over HTTP.

The arithmetic is pinned by test_density.py, test_scaling.py and shared/fixtures;
these tests cover the wire: the additive fields, nulls where a weight cannot be
known, and the error shapes.
"""

STEW = {
    "slug": "stew", "title": "Stew", "category": "Soups & Stews",
    "base_yield": 6, "yield_word": "servings", "gf": True,
    "ingredients": [
        {"amount": 2, "unit": "lb", "name": "beef chuck, cubed"},
        {"amount": 3, "unit": "tbsp", "name": "sweet Hungarian paprika"},
        {"amount": 1, "unit": "", "name": "rutabaga"},
        {"amount": 0, "unit": "", "name": "salt, to taste"},
    ],
    "steps": [{"text": "Brown the beef."}],
}

BREAD = {
    "slug": "bread", "title": "Bread", "category": "Baking",
    "base_yield": 2, "yield_word": "loaves",
    "ingredients": [
        {"amount": 500, "unit": "g", "name": "bread flour"},
        {"amount": 350, "unit": "g", "name": "water"},
        {"amount": 10, "unit": "g", "name": "salt"},
        {"amount": 7, "unit": "g", "name": "instant yeast"},
        {"amount": 1, "unit": "", "name": "rosemary sprig"},
    ],
    "steps": [{"text": "Mix, prove, bake."}],
}

CAKE = {
    "slug": "cake", "title": "Cake", "category": "Baking",
    "base_yield": 8, "yield_word": "slices",
    "ingredients": [
        {"amount": 200, "unit": "g", "name": "flour"},
        {"amount": 2, "unit": "", "name": "eggs"},
        {"amount": 1, "unit": "cup", "name": "milk"},
        {"amount": 0, "unit": "", "name": "salt"},
    ],
    "steps": [{"text": "Bake."}],
}

REFERENCE = {
    "slug": "gf-reference", "title": "Hidden Gluten", "category": "Reference",
    "base_yield": 1, "yield_word": "card", "noscale": True,
    "ingredients": [{"amount": 1, "unit": "cup", "name": "flour"}],
    "steps": [],
}

ROUND_20 = {"shape": "round", "diameter_cm": 20}
ROUND_23 = {"shape": "round", "diameter_cm": 23}


async def seed(client, auth, *recipes):
    for r in recipes:
        assert (await client.post("/api/v1/recipes", json=r, headers=auth)).status_code == 201


def _problem(response, status):
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    return response.json()


# ------------------------------------------------------------------- grams


async def test_scale_carries_the_weight_of_the_scaled_amount(client, auth):
    await seed(client, auth, STEW)
    r = await client.post("/api/v1/recipes/stew/scale", json={"target_yield": 12})
    assert r.status_code == 200, r.text
    rows = {i["name"]: i for i in r.json()["ingredients"]}

    beef = rows["beef chuck, cubed"]
    assert beef["display"] == "4 lb"              # what was there before
    assert beef["grams"] == 1800                  # 4 lb × 450, the household factor
    assert beef["grams_display"] == "1800 g"

    paprika = rows["sweet Hungarian paprika"]
    assert paprika["display"] == "6 tbsp"
    assert paprika["grams"] == 40.5               # 90 ml × 0.45
    assert paprika["grams_display"] == "41 g"

    assert rows["rutabaga"]["grams"] is None      # not in the table: show the count
    assert rows["rutabaga"]["grams_display"] is None

    salt = rows["salt, to taste"]
    assert salt["display"] == "—"
    assert salt["grams"] == 0 and salt["grams_display"] == "—"


# ----------------------------------------------------------------- formula


async def test_formula_is_relative_to_the_flour(client, auth):
    await seed(client, auth, BREAD)
    r = await client.get("/api/v1/recipes/bread/formula")
    assert r.status_code == 200, r.text
    formula = r.json()["formula"]
    assert formula["flour_g"] == 500
    assert formula["hydration"] == 70
    rows = {row["name"]: row for row in formula["rows"]}
    assert rows["bread flour"] == {"name": "bread flour", "grams": 500, "percent": 100}
    assert rows["water"] == {"name": "water", "grams": 350, "percent": 70}
    assert rows["salt"]["percent"] == 2
    assert rows["instant yeast"]["percent"] == 1.4
    assert rows["rosemary sprig"] == {"name": "rosemary sprig", "grams": None, "percent": None}


async def test_formula_is_null_when_the_recipe_is_not_one(client, auth):
    await seed(client, auth, STEW, REFERENCE)
    assert (await client.get("/api/v1/recipes/stew/formula")).json() == {"formula": None}
    # a reference card lists "flour" among the things to watch; it is not a dough
    assert (await client.get("/api/v1/recipes/gf-reference/formula")).json() == {"formula": None}
    _problem(await client.get("/api/v1/recipes/nope/formula"), 404)


# --------------------------------------------------------------- pan scale


async def test_pan_scale_multiplies_by_the_area_ratio(client, auth):
    await seed(client, auth, CAKE)
    r = await client.post("/api/v1/recipes/cake/pan-scale", json={"from": ROUND_20, "to": ROUND_23})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["factor"] == 1.32
    rows = {i["name"]: i for i in body["ingredients"]}
    assert rows["flour"]["amount"] == 264
    assert rows["flour"]["display"] == "265 g"     # g ≥ 200 rounds to the nearest 5
    assert rows["eggs"]["display"] == "2 ⅝"        # kitchen fractions, never 2.64
    assert rows["milk"]["display"] == "1 ⅓ cup"
    assert rows["salt"]["amount"] == 0 and rows["salt"]["display"] == "—"


async def test_pan_scale_shapes(client, auth):
    await seed(client, auth, CAKE)
    same = await client.post("/api/v1/recipes/cake/pan-scale", json={"from": ROUND_20, "to": ROUND_20})
    assert same.json()["factor"] == 1
    assert {i["name"]: i["display"] for i in same.json()["ingredients"]}["flour"] == "200 g"

    r = await client.post(
        "/api/v1/recipes/cake/pan-scale",
        json={"from": {"shape": "square", "side_cm": 20},
              "to": {"shape": "rectangle", "width_cm": 20, "length_cm": 30}},
    )
    assert r.json()["factor"] == 1.5


async def test_pan_scale_refusals(client, auth):
    await seed(client, auth, CAKE, REFERENCE)
    body = _problem(
        await client.post("/api/v1/recipes/cake/pan-scale",
                          json={"from": {"shape": "heart", "diameter_cm": 20}, "to": ROUND_23}),
        422,
    )
    assert "heart" in body["detail"]
    body = _problem(
        await client.post("/api/v1/recipes/cake/pan-scale", json={"from": {"shape": "round"}, "to": ROUND_23}),
        422,
    )
    assert "diameter_cm" in body["detail"]
    _problem(
        await client.post("/api/v1/recipes/cake/pan-scale",
                          json={"from": {"shape": "round", "diameter_cm": 0}, "to": ROUND_23}),
        422,
    )
    _problem(await client.post("/api/v1/recipes/cake/pan-scale", json={"from": ROUND_20}), 422)
    _problem(
        await client.post("/api/v1/recipes/gf-reference/pan-scale", json={"from": ROUND_20, "to": ROUND_23}),
        400,
    )
    _problem(await client.post("/api/v1/recipes/nope/pan-scale", json={"from": ROUND_20, "to": ROUND_23}), 404)
