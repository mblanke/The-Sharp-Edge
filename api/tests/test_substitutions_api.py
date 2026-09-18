"""/api/v1/substitutions — the swap table over HTTP.

The table itself is pinned by test_substitutions.py and shared/fixtures; these
tests cover the wire: the two ways constraints arrive, the no-answer shape, and
that reading needs no token.
"""

import uuid

from tests.test_diners_api import diner


def _problem(response, status: int) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    return response.json()


async def get(client, name: str, **params) -> dict:
    res = await client.get("/api/v1/substitutions", params={"name": name, **params})
    assert res.status_code == 200, res.text
    return res.json()


async def test_a_swap_is_answered_without_a_token(client):
    body = await get(client, "buttermilk")
    assert body["term"] == "buttermilk"
    first = body["options"][0]
    assert first["name"] == "milk + lemon juice"
    assert first["ratio"] == "1 cup + 1 tbsp"
    assert first["note"] == "rest 5 minutes"
    assert first["avoid"] == ["vegan", "dairy_free"]

    # the specific term wins over the general one, as the table orders it
    assert (await get(client, "1 cup heavy cream, cold"))["term"] == "heavy cream"


async def test_no_table_answer_is_a_200_not_a_404(client):
    """A client shows "ask the library"; a 404 would read as a broken route."""
    assert await get(client, "rutabaga") == {"term": None, "options": []}
    res = await client.get("/api/v1/substitutions/equipment", params={"name": "salad spinner"})
    assert res.status_code == 200
    assert res.json() == {"term": None, "options": []}


async def test_constraints_drop_the_unsafe_options(client):
    plain = await get(client, "butter")
    vegan = await get(client, "butter", constraints="vegan")
    names = [o["name"] for o in vegan["options"]]
    assert "ghee" not in names  # dairy
    assert "olive oil" in names
    assert len(vegan["options"]) < len(plain["options"])

    celiac = await get(client, "cornstarch", constraints="celiac")
    assert [o["name"] for o in celiac["options"]] == ["arrowroot", "tapioca starch"]

    # several at once, and a repeat is harmless
    both = await get(client, "cream", constraints="vegan,nut_free,vegan")
    assert [o["name"] for o in both["options"]] == ["coconut cream"]


async def test_the_diners_at_the_table_are_the_constraints(client, auth):
    ann = await diner(client, auth, "Ann", "celiac")
    bea = await diner(client, auth, "Bea", "nut_free")

    assert [o["name"] for o in (await get(client, "cornstarch", diners=ann["id"]))["options"]] == [
        "arrowroot",
        "tapioca starch",
    ]

    # the union of the table, and diners combine with named constraints
    milk = await get(client, "milk", diners=f"{ann['id']},{bea['id']}")
    assert [o["name"] for o in milk["options"]] == ["oat milk", "soy milk"]
    both = await get(client, "cream", diners=bea["id"], constraints="vegan")
    assert [o["name"] for o in both["options"]] == ["coconut cream"]

    # a diner with no constraints filters nothing
    cal = await diner(client, auth, "Cal")
    assert (await get(client, "butter", diners=cal["id"]))["options"] == (
        await get(client, "butter")
    )["options"]


async def test_bad_input_is_refused(client):
    _problem(await client.get("/api/v1/substitutions", params={"name": "butter", "constraints": "keto"}), 422)
    _problem(await client.get("/api/v1/substitutions", params={"name": "butter", "diners": "not-an-id"}), 422)
    _problem(
        await client.get(
            "/api/v1/substitutions", params={"name": "butter", "diners": str(uuid.uuid4())}
        ),
        404,
    )
    _problem(await client.get("/api/v1/substitutions"), 422)
    _problem(await client.get("/api/v1/substitutions", params={"name": ""}), 422)
    _problem(await client.get("/api/v1/substitutions/equipment"), 422)


async def test_equipment_swaps(client):
    res = await client.get("/api/v1/substitutions/equipment", params={"name": "6 L Dutch oven"})
    assert res.status_code == 200
    body = res.json()
    assert body["term"] == "dutch oven"
    assert body["options"][0]["name"] == "heavy lidded pot"
    assert body["options"][0]["note"] == "add 15–20 minutes for a braise"
    # constraints are not a thing a pan can break, and are ignored here
    with_constraints = await client.get(
        "/api/v1/substitutions/equipment", params={"name": "dutch oven", "constraints": "vegan"}
    )
    assert with_constraints.json() == body
