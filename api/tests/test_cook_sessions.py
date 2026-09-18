"""Cook-session log endpoints (E1) — app-only history.

A session records which version it was cooked from, and a cook's notes can be
promoted into the next version (Act 3.1).
"""

import uuid

from tests.test_tags_pages import _recipe


def _problem(response, status: int) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    return response.json()


async def test_log_and_list_sessions(client, auth):
    await client.post("/api/v1/recipes", json=_recipe("weeknight-stew"), headers=auth)

    res = await client.post(
        "/api/v1/recipes/weeknight-stew/sessions",
        json={"scaled_yield": 4, "notes": "  doubled the paprika  "},
        headers=auth,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["scaled_yield"] == 4
    assert body["notes"] == "doubled the paprika"
    assert body["started_at"] == body["finished_at"]  # untimed log

    res = await client.post(
        "/api/v1/recipes/weeknight-stew/sessions",
        json={"scaled_yield": 8, "started_at": "2026-08-24T17:00:00Z"},
        headers=auth,
    )
    assert res.status_code == 201
    assert res.json()["notes"] is None

    res = await client.get("/api/v1/recipes/weeknight-stew/sessions")
    sessions = res.json()
    assert len(sessions) == 2
    # newest first
    assert sessions[0]["scaled_yield"] == 8
    assert sessions[1]["notes"] == "doubled the paprika"


async def test_log_requires_auth_and_known_slug(client, auth):
    await client.post("/api/v1/recipes", json=_recipe("auth-stew"), headers=auth)
    res = await client.post("/api/v1/recipes/auth-stew/sessions", json={"scaled_yield": 2})
    assert res.status_code == 401
    res = await client.post(
        "/api/v1/recipes/ghost/sessions", json={"scaled_yield": 2}, headers=auth
    )
    assert res.status_code == 404


async def test_a_session_is_stamped_with_the_version_it_cooked(client, auth):
    created = await client.post("/api/v1/recipes", json=_recipe("stamped"), headers=auth)
    body = created.json()["current_version"]

    first = await client.post(
        "/api/v1/recipes/stamped/sessions", json={"scaled_yield": 2}, headers=auth
    )
    assert first.json()["version"] == 1
    assert first.json()["promoted_version"] is None

    # an edit mints v2; the next cook is stamped with it, the old one keeps v1
    edited = await client.put(
        "/api/v1/recipes/stamped",
        json={"ingredients": body["ingredients"], "steps": [{"text": "Stir well."}]},
        headers=auth,
    )
    assert edited.json()["current_version"]["version"] == 2
    second = await client.post(
        "/api/v1/recipes/stamped/sessions", json={"scaled_yield": 4}, headers=auth
    )
    assert second.json()["version"] == 2

    listed = (await client.get("/api/v1/recipes/stamped/sessions")).json()
    assert [s["version"] for s in listed] == [2, 1]


async def test_the_history_is_newest_first_and_the_limit_is_capped(client, auth):
    await client.post("/api/v1/recipes", json=_recipe("often-cooked"), headers=auth)
    for n in range(1, 7):
        res = await client.post(
            "/api/v1/recipes/often-cooked/sessions",
            json={"scaled_yield": n, "started_at": f"2026-0{n}-01T17:00:00Z"},
            headers=auth,
        )
        assert res.status_code == 201

    listed = (await client.get("/api/v1/recipes/often-cooked/sessions")).json()
    assert len(listed) == 6
    assert listed == sorted(listed, key=lambda s: s["finished_at"], reverse=True)

    assert len((await client.get("/api/v1/recipes/often-cooked/sessions?limit=2")).json()) == 2
    # out-of-range limits are clamped, not refused
    assert len((await client.get("/api/v1/recipes/often-cooked/sessions?limit=500")).json()) == 6
    assert len((await client.get("/api/v1/recipes/often-cooked/sessions?limit=0")).json()) == 1


async def test_a_cooks_notes_become_the_next_version(client, auth):
    created = await client.post(
        "/api/v1/recipes",
        json=_recipe("promotable", notes=["Rest it."]),
        headers=auth,
    )
    v1 = created.json()["current_version"]
    logged = await client.post(
        "/api/v1/recipes/promotable/sessions",
        json={"scaled_yield": 4, "notes": "needed 10 more minutes", "started_at": "2026-05-04T17:00:00Z"},
        headers=auth,
    )
    session_id = logged.json()["id"]

    res = await client.post(
        f"/api/v1/recipes/promotable/sessions/{session_id}/promote", headers=auth
    )
    assert res.status_code == 200, res.text
    current = res.json()["current_version"]
    assert current["version"] == 2
    assert current["label"].startswith("from cook ")
    assert current["notes"] == ["Rest it.", "needed 10 more minutes"]
    # the body is carried over untouched — the note is the change
    assert current["ingredients"] == v1["ingredients"]
    assert current["steps"] == v1["steps"]
    assert current["is_current"] is True

    # the session now points at what it became, and v1 is intact
    listed = (await client.get("/api/v1/recipes/promotable/sessions")).json()
    assert listed[0]["version"] == 1
    assert listed[0]["promoted_version"] == 2
    old = (await client.get("/api/v1/recipes/promotable/versions/1")).json()
    assert old["notes"] == ["Rest it."]
    assert old["is_current"] is False


async def test_promote_is_refused_twice_and_without_notes(client, auth):
    await client.post("/api/v1/recipes", json=_recipe("once-only"), headers=auth)
    with_notes = (
        await client.post(
            "/api/v1/recipes/once-only/sessions",
            json={"scaled_yield": 2, "notes": "less salt"},
            headers=auth,
        )
    ).json()["id"]
    silent = (
        await client.post(
            "/api/v1/recipes/once-only/sessions", json={"scaled_yield": 2}, headers=auth
        )
    ).json()["id"]

    body = _problem(
        await client.post(f"/api/v1/recipes/once-only/sessions/{silent}/promote", headers=auth), 409
    )
    assert "no notes" in body["detail"]

    assert (
        await client.post(f"/api/v1/recipes/once-only/sessions/{with_notes}/promote", headers=auth)
    ).status_code == 200
    body = _problem(
        await client.post(
            f"/api/v1/recipes/once-only/sessions/{with_notes}/promote", headers=auth
        ),
        409,
    )
    assert "already version 2" in body["detail"]
    # and no third version was minted by the refusal
    assert [v["version"] for v in (await client.get("/api/v1/recipes/once-only/versions")).json()] == [1, 2]


async def test_promote_needs_the_token_and_this_recipes_session(client, auth):
    await client.post("/api/v1/recipes", json=_recipe("mine"), headers=auth)
    await client.post("/api/v1/recipes", json=_recipe("yours"), headers=auth)
    session_id = (
        await client.post(
            "/api/v1/recipes/mine/sessions",
            json={"scaled_yield": 2, "notes": "note"},
            headers=auth,
        )
    ).json()["id"]

    assert (
        await client.post(f"/api/v1/recipes/mine/sessions/{session_id}/promote")
    ).status_code == 401
    _problem(
        await client.post(f"/api/v1/recipes/yours/sessions/{session_id}/promote", headers=auth), 404
    )
    _problem(
        await client.post(
            f"/api/v1/recipes/mine/sessions/{uuid.uuid4()}/promote", headers=auth
        ),
        404,
    )
    _problem(
        await client.post(f"/api/v1/recipes/ghost/sessions/{session_id}/promote", headers=auth), 404
    )
