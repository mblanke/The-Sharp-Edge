"""/api/v1/menus — the structure of a menu over HTTP.

The arithmetic is pinned by test_menu_structure.py and shared/fixtures; these tests
cover the wire: shapes, bounds, and that nothing here needs a token.
"""

from app.services.menu_structure import COURSE_LABELS, COURSE_TYPES, MAX_COURSES, default_structure


def _problem(response, status):
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == status


async def test_course_types_in_service_order(client):
    r = await client.get("/api/v1/menus/course-types")
    assert r.status_code == 200
    body = r.json()
    assert [c["type"] for c in body] == list(COURSE_TYPES)
    assert all(c["label"] == COURSE_LABELS[c["type"]] for c in body)


async def test_default_structure_matches_the_service(client):
    r = await client.get("/api/v1/menus/structure", params={"n": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["n"] == 5
    assert body["issues"] == []
    assert body["slots"] == [s.to_dict() for s in default_structure(5)]
    assert body["slots"][0] == {"type": "amuse", "portion": "bite"}
    # a slot without a label carries no label key at all
    assert all("label" not in s for s in body["slots"])


async def test_structure_bounds_are_422_problems(client):
    _problem(await client.get("/api/v1/menus/structure", params={"n": 0}), 422)
    _problem(await client.get("/api/v1/menus/structure", params={"n": MAX_COURSES + 1}), 422)
    _problem(await client.get("/api/v1/menus/structure"), 422)
    _problem(
        await client.post(
            "/api/v1/menus/structure", json={"n": MAX_COURSES + 1, "counts": {"main": 1}}
        ),
        422,
    )
    _problem(
        await client.post("/api/v1/menus/structure", json={"n": 3, "counts": {"main": -1}}),
        422,
    )
    _problem(
        await client.post("/api/v1/menus/structure/validate", json={"n": 0, "slots": []}), 422
    )


async def test_compose_from_counts_with_labels(client):
    r = await client.post(
        "/api/v1/menus/structure",
        json={
            "n": 4,
            "counts": {"appetizer": 2, "main": 1, "dessert": 1},
            "labels": {"appetizer#1": "oysters", "dessert": "birthday cake"},
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["n"] == 4
    assert body["issues"] == []
    assert body["slots"] == [
        {"type": "appetizer", "portion": "full"},
        {"type": "appetizer", "portion": "full", "label": "oysters"},
        {"type": "main", "portion": "full"},
        {"type": "dessert", "portion": "full", "label": "birthday cake"},
    ]


async def test_compose_reports_issues_instead_of_refusing(client):
    r = await client.post(
        "/api/v1/menus/structure", json={"n": 5, "counts": {"main": 2, "appetizer": 1}}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["slots"]) == 3
    codes = [i["code"] for i in body["issues"]]
    assert "count" in codes
    assert "too-many-mains" in codes
    assert "no-dessert" in codes
    by_code = {i["code"]: i for i in body["issues"]}
    assert by_code["count"]["severity"] == "error"
    assert by_code["no-dessert"]["severity"] == "warning"
    # issues without a slot index carry no index key
    assert "index" not in by_code["count"]


async def test_portions_follow_the_course_count(client):
    seven = await client.post(
        "/api/v1/menus/structure", json={"n": 7, "counts": {"soup": 1, "main": 1}}
    )
    soup = next(s for s in seven.json()["slots"] if s["type"] == "soup")
    assert soup["portion"] == "cup"
    three = await client.post(
        "/api/v1/menus/structure", json={"n": 3, "counts": {"soup": 1, "main": 1}}
    )
    soup = next(s for s in three.json()["slots"] if s["type"] == "soup")
    assert soup["portion"] == "full"


async def test_validate_a_slot_list(client):
    ok = await client.post(
        "/api/v1/menus/structure/validate",
        json={
            "n": 3,
            "slots": [{"type": "appetizer"}, {"type": "main", "label": "goulash"}, {"type": "dessert"}],
        },
    )
    assert ok.status_code == 200, ok.text
    assert ok.json() == {"issues": []}

    bad = await client.post(
        "/api/v1/menus/structure/validate",
        json={
            "n": 3,
            "slots": [{"type": "dessert"}, {"type": "main"}, {"type": "sorbet"}],
        },
    )
    assert bad.status_code == 200, bad.text
    issues = bad.json()["issues"]
    unknown = next(i for i in issues if i["code"] == "unknown-type")
    assert unknown["index"] == 2
    order = next(i for i in issues if i["code"] == "order")
    assert order["index"] == 1
    assert "Main cannot follow Dessert" in order["message"]


async def test_menus_need_no_token(client):
    """Computations, not writes: a client in local notebook mode has no token to send."""
    assert (await client.get("/api/v1/menus/course-types")).status_code == 200
    assert (
        await client.post("/api/v1/menus/structure", json={"n": 1, "counts": {"main": 1}})
    ).status_code == 200
