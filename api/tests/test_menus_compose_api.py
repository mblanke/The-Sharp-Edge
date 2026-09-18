"""/api/v1/menus/compose and /api/v1/events — the composer over HTTP.

The choosing is pinned by test_menu_compose.py; these tests cover the wire: the
brief in both its forms, the provider stubbed the way test_ask.py stubs it, what
needs a token and what does not, and the event a saved menu announces.
"""

import asyncio
import json
import uuid

import app.routers.menus as menus_module
from app.services import menu_compose
from app.services.events import bus

GOULASH = {
    "slug": "goulash", "title": "Hungarian Beef Goulash", "category": "Soups & Stews",
    "base_yield": 6, "yield_word": "servings", "gf": True,
    "ingredients": [
        {"amount": 2, "unit": "lb", "name": "beef chuck, cubed"},
        {"amount": 3, "unit": "tbsp", "name": "sweet Hungarian paprika"},
    ],
    "steps": [{"text": "Brown the beef."}, {"text": "Simmer two hours."}],
}

SALMON = {
    "slug": "salmon-mango", "title": "Salmon with Mango", "category": "Entrées",
    "base_yield": 4, "yield_word": "servings", "gf": True,
    "ingredients": [
        {"amount": 4, "unit": "", "name": "salmon fillets"},
        {"amount": 1, "unit": "", "name": "mango"},
    ],
    "steps": [{"text": "Roast 12 minutes."}],
}

SALAD = {
    "slug": "gurkensalat", "title": "Gurkensalat", "category": "Salads",
    "base_yield": 4, "yield_word": "servings", "gf": True,
    "ingredients": [
        {"amount": 2, "unit": "", "name": "cucumbers"},
        {"amount": 1, "unit": "cup", "name": "sour cream"},
    ],
    "steps": [{"text": "Chill before serving."}],
}

PAVLOVA = {
    "slug": "pavlova", "title": "Berry Pavlova", "category": "Baking & Desserts",
    "base_yield": 8, "yield_word": "servings", "gf": True,
    "ingredients": [
        {"amount": 4, "unit": "", "name": "eggs"},
        {"amount": 1, "unit": "cup", "name": "raspberries"},
    ],
    "steps": [{"text": "Bake low and slow."}],
}

CAKE = {
    "slug": "apple-cake", "title": "Apple Cake", "category": "Baking & Desserts",
    "base_yield": 8, "yield_word": "servings", "gf": False,
    "ingredients": [
        {"amount": 2, "unit": "cup", "name": "flour"},
        {"amount": 3, "unit": "", "name": "apples"},
    ],
    "steps": [{"text": "Bake 40 minutes."}],
}

SALSA = {
    "slug": "mango-salsa", "title": "Mango Salsa", "category": "Sauces & Salsas",
    "base_yield": 8, "yield_word": "servings", "gf": True,
    "ingredients": [{"amount": 1, "unit": "", "name": "mango"}],
    "steps": [{"text": "Chill for an hour."}],
}

REFERENCE = {
    "slug": "gf-reference", "title": "Hidden Gluten", "category": "Reference",
    "base_yield": 1, "yield_word": "card", "noscale": True,
    "ingredients": [{"amount": 1, "unit": "", "name": "soy sauce"}],
    "steps": [],
}

NOTEBOOK = [GOULASH, SALMON, SALAD, PAVLOVA, CAKE, SALSA, REFERENCE]


class FakeProvider:
    """One scripted JSON reply per slot, in call order (test_ask.py's shape)."""

    def __init__(self, *replies):
        self.replies = replies or ('[]',)
        self.calls: list[dict] = []

    async def stream_chat(self, messages, *, has_corpus_chunks=False):
        self.calls.append({"messages": messages, "has_corpus_chunks": has_corpus_chunks})
        index = min(len(self.calls) - 1, len(self.replies) - 1)
        yield self.replies[index]


def picks(*slugs):
    return json.dumps([{"slug": s, "reason": f"because {s}"} for s in slugs])


def stub(monkeypatch, provider):
    monkeypatch.setattr(menu_compose, "get_provider", lambda: provider)
    return provider


async def seed(client, auth, *recipes):
    for recipe in recipes or NOTEBOOK:
        res = await client.post("/api/v1/recipes", json=recipe, headers=auth)
        assert res.status_code == 201, res.text


async def diner(client, auth, name, *constraints):
    res = await client.post(
        "/api/v1/diners",
        json={"name": name, "constraints": list(constraints)},
        headers=auth,
    )
    assert res.status_code == 201, res.text
    return res.json()


def _problem(response, status):
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    return response.json()


# -------------------------------------------------------------------- compose


async def test_compose_from_counts(client, auth, monkeypatch):
    await seed(client, auth)
    stub(monkeypatch, FakeProvider(picks("goulash"), picks("salmon-mango"), picks("pavlova")))
    res = await client.post(
        "/api/v1/menus/compose",
        json={
            "occasion": "a birthday dinner",
            "date": "2026-10-17",
            "structure": {"n": 3, "counts": {"soup": 1, "fish": 1, "dessert": 1}},
            "diner_count": 8,
            "make_ahead": "some",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert [c["recipe_slug"] for c in body["courses"]] == ["goulash", "salmon-mango", "pavlova"]
    assert [c["slot"]["type"] for c in body["courses"]] == ["soup", "fish", "dessert"]
    assert body["courses"][0]["title"] == "Hungarian Beef Goulash"
    assert body["courses"][0]["reason"] == "because goulash"
    assert body["courses"][0]["facts"]["technique"] == "braise"
    # a menu of soup, fish and dessert really has no main course, and says so
    assert body["warnings"] == ["No main course."]
    assert body["check"]["score"] > 0
    assert body["context"] == {
        "diner_count": 8,
        "equipment": {"ovens": 1, "burners": 4},
        "occasion": "a birthday dinner",
        "date": "2026-10-17",
        "make_ahead": "some",
    }


async def test_compose_from_a_slot_list_with_a_named_slot(client, auth, monkeypatch):
    await seed(client, auth)
    stub(monkeypatch, FakeProvider(picks("gurkensalat"), picks("pavlova")))
    res = await client.post(
        "/api/v1/menus/compose",
        json={
            "structure": {
                "n": 2,
                "slots": [{"type": "salad"}, {"type": "dessert", "label": "birthday cake"}],
            },
            "diner_count": 8,
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["courses"][1]["slot"]["label"] == "birthday cake"
    # portions are recomputed from n, never taken from the client
    assert [c["portion"] for c in body["courses"]] == ["full", "full"]


async def test_compose_with_no_structure_detail_uses_the_classical_service(
    client, auth, monkeypatch
):
    await seed(client, auth)
    stub(monkeypatch, FakeProvider("[]"))
    res = await client.post(
        "/api/v1/menus/compose", json={"structure": {"n": 5}, "diner_count": 8}
    )
    assert res.status_code == 200, res.text
    assert [c["slot"]["type"] for c in res.json()["courses"]] == [
        "amuse", "appetizer", "salad", "main", "dessert"
    ]


async def test_the_diners_filter_the_menu(client, auth, monkeypatch):
    await seed(client, auth)
    a = await diner(client, auth, "A", "celiac")
    # the model asks for the cake both times; only the table changes
    stub(monkeypatch, FakeProvider(picks("apple-cake", "pavlova")))
    open_table = await client.post(
        "/api/v1/menus/compose",
        json={"structure": {"n": 1, "counts": {"dessert": 1}}, "diner_count": 8},
    )
    assert [c["recipe_slug"] for c in open_table.json()["courses"]] == ["apple-cake"]

    stub(monkeypatch, FakeProvider(picks("apple-cake", "pavlova")))
    celiac = await client.post(
        "/api/v1/menus/compose",
        json={"structure": {"n": 1, "counts": {"dessert": 1}}, "diners": [a["id"]]},
    )
    body = celiac.json()
    assert [c["recipe_slug"] for c in body["courses"]] == ["pavlova"]
    assert not [i for i in body["check"]["issues"] if i["severity"] == "fail"]
    # the head count comes from the table when no count was given
    assert body["context"]["diner_count"] == 1
    assert body["courses"][0]["servings"] == 1


async def test_an_empty_slot_is_visible_on_the_wire(client, auth, monkeypatch):
    await seed(client, auth, GOULASH, PAVLOVA)
    stub(monkeypatch, FakeProvider("[]"))
    res = await client.post(
        "/api/v1/menus/compose",
        json={"structure": {"n": 2, "counts": {"fish": 1, "dessert": 1}}, "diner_count": 4},
    )
    body = res.json()
    assert body["courses"][0]["recipe_slug"] is None
    assert body["courses"][0]["title"] is None
    # what is wrong with the shape first, then what the notebook could not fill
    assert body["warnings"] == [
        "No main course.",
        "Nothing in the notebook fits the Fish course.",
    ]


async def test_a_structure_that_does_not_add_up_is_reported_beside_the_dishes(
    client, auth, monkeypatch
):
    """The counts are validated again here: a client can edit them between laying
    out the structure and asking for dishes."""
    await seed(client, auth)
    stub(monkeypatch, FakeProvider(picks("goulash")))
    res = await client.post(
        "/api/v1/menus/compose",
        json={"structure": {"n": 5, "counts": {"soup": 1}}, "diner_count": 8},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert [c["recipe_slug"] for c in body["courses"]] == ["goulash"]
    assert "1 courses laid out for a 5-course menu." in body["warnings"]
    assert "No dessert." in body["warnings"]


async def test_reference_cards_and_drafts_never_reach_a_menu(client, auth, monkeypatch):
    await seed(client, auth, REFERENCE, PAVLOVA)
    await client.post(
        "/api/v1/recipes", json={**GOULASH, "status": "draft"}, headers=auth
    )
    provider = stub(monkeypatch, FakeProvider(picks("gf-reference", "goulash", "pavlova")))
    res = await client.post(
        "/api/v1/menus/compose",
        json={"structure": {"n": 1, "counts": {"dessert": 1}}, "diner_count": 4},
    )
    assert [c["recipe_slug"] for c in res.json()["courses"]] == ["pavlova"]
    assert "gf-reference" not in provider.calls[0]["messages"][-1]["content"]


async def test_compose_needs_no_token_but_refuses_a_nonsense_brief(client, auth, monkeypatch):
    await seed(client, auth, PAVLOVA)
    stub(monkeypatch, FakeProvider("[]"))
    ok = await client.post(
        "/api/v1/menus/compose", json={"structure": {"n": 1, "counts": {"dessert": 1}}}
    )
    assert ok.status_code == 200, ok.text

    # an unknown course type is refused, not composed around
    body = _problem(
        await client.post(
            "/api/v1/menus/compose", json={"structure": {"n": 1, "slots": [{"type": "sorbet"}]}}
        ),
        422,
    )
    assert "sorbet" in str(body["errors"])
    # the library is not a source yet — asking for it is a 422, never a silent notebook menu
    _problem(
        await client.post(
            "/api/v1/menus/compose",
            json={"structure": {"n": 1, "counts": {"dessert": 1}}, "from": ["library"]},
        ),
        422,
    )
    _problem(await client.post("/api/v1/menus/compose", json={"structure": {"n": 0}}), 422)
    _problem(
        await client.post(
            "/api/v1/menus/compose",
            json={"structure": {"n": 1}, "diners": ["not-an-id"]},
        ),
        422,
    )
    _problem(
        await client.post(
            "/api/v1/menus/compose",
            json={"structure": {"n": 1}, "diners": [str(uuid.uuid4())]},
        ),
        404,
    )


async def test_the_prompt_carries_the_brief_and_only_local_notebook_text(
    client, auth, monkeypatch
):
    await seed(client, auth)
    a = await diner(client, auth, "A", "celiac")
    provider = stub(monkeypatch, FakeProvider(picks("pavlova")))
    res = await client.post(
        "/api/v1/menus/compose",
        json={
            "occasion": "a birthday dinner",
            "date": "2026-10-17",
            "structure": {"n": 1, "counts": {"dessert": 1}},
            "diners": [a["id"]],
            "diner_count": 8,
            "equipment": {"ovens": 2, "burners": 6},
            "make_ahead": "mostly",
        },
    )
    assert res.status_code == 200, res.text
    call = provider.calls[0]
    brief = call["messages"][-1]["content"]
    assert "Course 1 of 1: Dessert" in brief
    assert "a birthday dinner" in brief
    assert "2026-10-17 (October)" in brief
    assert "8 eating — 1 celiac" in brief
    assert "Make-ahead: mostly" in brief
    assert "In season now:" in brief
    assert "pavlova · Berry Pavlova · Baking & Desserts" in brief
    assert call["has_corpus_chunks"] is False


# --------------------------------------------------------------------- events


async def compose_body(**overrides):
    body = {
        "title": "Birthday dinner",
        "at": "2026-10-17T19:30:00+00:00",
        "occasion": "a birthday",
        "structure": {"n": 3, "counts": {"soup": 1, "fish": 1, "dessert": 1}},
        "diner_count": 8,
        "make_ahead": "some",
    }
    body.update(overrides)
    return body


async def test_an_event_is_composed_saved_and_read_back(client, auth, monkeypatch):
    await seed(client, auth)
    stub(monkeypatch, FakeProvider(picks("goulash"), picks("salmon-mango"), picks("pavlova")))
    res = await client.post("/api/v1/events", json=await compose_body(), headers=auth)
    assert res.status_code == 201, res.text
    event = res.json()
    assert event["title"] == "Birthday dinner"
    assert [s["type"] for s in event["structure"]] == ["soup", "fish", "dessert"]
    assert [c["recipe_slug"] for c in event["courses"]] == [
        "goulash", "salmon-mango", "pavlova"
    ]
    assert event["menu_proposal"]["check"]["score"] > 0
    assert event["menu_proposal"]["context"]["diner_count"] == 8
    assert event["diners"] == []

    same = await client.get(f"/api/v1/events/{event['id']}")
    assert same.status_code == 200
    assert same.json()["courses"] == event["courses"]
    listed = await client.get("/api/v1/events")
    assert [e["id"] for e in listed.json()] == [event["id"]]


async def test_the_diners_are_kept_with_the_event(client, auth, monkeypatch):
    await seed(client, auth)
    a = await diner(client, auth, "A", "celiac")
    stub(monkeypatch, FakeProvider("[]"))
    res = await client.post(
        "/api/v1/events",
        json=await compose_body(diners=[a["id"]], structure={"n": 1, "counts": {"dessert": 1}}),
        headers=auth,
    )
    event = res.json()
    assert event["diners"] == [{"id": a["id"], "name": "A", "constraints": ["celiac"]}]
    # composed for the table, so the cake never made it on
    assert [c["recipe_slug"] for c in event["courses"]] == ["pavlova"]

    # the snapshot survives the diner being deleted
    await client.delete(f"/api/v1/diners/{a['id']}", headers=auth)
    again = await client.get(f"/api/v1/events/{event['id']}")
    assert again.json()["diners"][0]["name"] == "A"


async def test_a_proposal_the_client_already_holds_is_stored_as_it_is(
    client, auth, monkeypatch
):
    await seed(client, auth)
    stub(monkeypatch, FakeProvider(picks("pavlova")))
    proposal = (
        await client.post(
            "/api/v1/menus/compose",
            json={"structure": {"n": 1, "counts": {"dessert": 1}}, "diner_count": 8},
        )
    ).json()

    # a provider that would choose differently proves nothing was re-composed
    stub(monkeypatch, FakeProvider(picks("apple-cake")))
    res = await client.post(
        "/api/v1/events",
        json=await compose_body(
            structure={"n": 1, "counts": {"dessert": 1}}, proposal=proposal
        ),
        headers=auth,
    )
    assert res.status_code == 201, res.text
    assert [c["recipe_slug"] for c in res.json()["courses"]] == ["pavlova"]


async def test_swapping_one_course_leaves_the_others_alone(client, auth, monkeypatch):
    await seed(client, auth)
    stub(monkeypatch, FakeProvider(picks("goulash"), picks("salmon-mango"), picks("pavlova")))
    event = (
        await client.post("/api/v1/events", json=await compose_body(), headers=auth)
    ).json()

    stub(monkeypatch, FakeProvider(picks("pavlova", "apple-cake")))
    res = await client.post(
        f"/api/v1/events/{event['id']}/swap", json={"slot": 2}, headers=auth
    )
    assert res.status_code == 200, res.text
    swapped = res.json()
    assert [c["recipe_slug"] for c in swapped["courses"]] == [
        "goulash", "salmon-mango", "apple-cake"
    ]
    assert swapped["courses"][2]["reason"] == "because apple-cake"
    # the brief is remembered, so the swap composed for the same eight people
    assert swapped["menu_proposal"]["context"]["diner_count"] == 8
    assert swapped["courses"][2]["servings"] == 8  # a full portion at three courses

    _problem(
        await client.post(f"/api/v1/events/{event['id']}/swap", json={"slot": 9}, headers=auth),
        422,
    )
    _problem(
        await client.post(
            f"/api/v1/events/{uuid.uuid4()}/swap", json={"slot": 0}, headers=auth
        ),
        404,
    )


async def test_a_swap_honours_the_diners_the_menu_was_composed_for(
    client, auth, monkeypatch
):
    await seed(client, auth)
    a = await diner(client, auth, "A", "celiac")
    stub(monkeypatch, FakeProvider(picks("pavlova")))
    event = (
        await client.post(
            "/api/v1/events",
            json=await compose_body(
                diners=[a["id"]], structure={"n": 1, "counts": {"dessert": 1}}
            ),
            headers=auth,
        )
    ).json()

    stub(monkeypatch, FakeProvider(picks("apple-cake")))
    swapped = (
        await client.post(
            f"/api/v1/events/{event['id']}/swap", json={"slot": 0}, headers=auth
        )
    ).json()
    # the only other dessert would poison the celiac diner: the slot stays empty
    assert swapped["courses"][0]["recipe_slug"] is None
    assert swapped["menu_proposal"]["warnings"] == [
        "Nothing in the notebook fits the Dessert course."
    ]


async def test_writes_need_the_token_and_unknown_events_are_404(client, auth, monkeypatch):
    await seed(client, auth, PAVLOVA)
    stub(monkeypatch, FakeProvider("[]"))
    body = await compose_body(structure={"n": 1, "counts": {"dessert": 1}})
    assert (await client.post("/api/v1/events", json=body)).status_code == 401
    ghost = uuid.uuid4()
    assert (
        await client.post(f"/api/v1/events/{ghost}/swap", json={"slot": 0})
    ).status_code == 401
    assert (await client.delete(f"/api/v1/events/{ghost}")).status_code == 401
    _problem(await client.get(f"/api/v1/events/{ghost}"), 404)
    _problem(await client.delete(f"/api/v1/events/{ghost}", headers=auth), 404)
    _problem(
        await client.post("/api/v1/events", json={**body, "title": "   "}, headers=auth), 422
    )


async def test_an_event_can_be_deleted(client, auth, monkeypatch):
    await seed(client, auth, PAVLOVA)
    stub(monkeypatch, FakeProvider("[]"))
    event = (
        await client.post(
            "/api/v1/events",
            json=await compose_body(structure={"n": 1, "counts": {"dessert": 1}}),
            headers=auth,
        )
    ).json()
    assert (
        await client.delete(f"/api/v1/events/{event['id']}", headers=auth)
    ).status_code == 204
    assert (await client.get("/api/v1/events")).json() == []


async def test_saving_and_swapping_announce_the_change(client, auth, monkeypatch):
    await seed(client, auth)
    stub(monkeypatch, FakeProvider(picks("pavlova")))
    async with bus.subscribe(["event"]) as sub:
        event = (
            await client.post(
                "/api/v1/events",
                json=await compose_body(structure={"n": 1, "counts": {"dessert": 1}}),
                headers=auth,
            )
        ).json()
        announced = await asyncio.wait_for(sub.get(), 2)
    assert announced["kind"] == "event.changed"
    assert announced["topic"] == "event"
    assert announced["payload"] == {"id": event["id"], "action": "created"}

    stub(monkeypatch, FakeProvider(picks("apple-cake")))
    async with bus.subscribe(["event"]) as sub:
        await client.post(f"/api/v1/events/{event['id']}/swap", json={"slot": 0}, headers=auth)
        announced = await asyncio.wait_for(sub.get(), 2)
    assert announced["payload"] == {"id": event["id"], "action": "swapped", "slot": 0}

    async with bus.subscribe(["event"]) as sub:
        await client.delete(f"/api/v1/events/{event['id']}", headers=auth)
        announced = await asyncio.wait_for(sub.get(), 2)
    assert announced["payload"] == {"id": event["id"], "action": "deleted"}


async def test_dated_evenings_come_first(client, auth, monkeypatch):
    await seed(client, auth, PAVLOVA)
    stub(monkeypatch, FakeProvider("[]"))
    structure = {"n": 1, "counts": {"dessert": 1}}
    for title, at in (("Later", "2026-12-24T18:00:00+00:00"), ("Sooner", "2026-10-17T19:30:00+00:00"), ("Someday", None)):
        res = await client.post(
            "/api/v1/events",
            json=await compose_body(title=title, at=at, structure=structure),
            headers=auth,
        )
        assert res.status_code == 201, res.text
    assert [e["title"] for e in (await client.get("/api/v1/events")).json()] == [
        "Later", "Sooner", "Someday"
    ]


# ------------------------------------------------------------ the table's card


async def test_the_tasting_menu_card_is_one_page_of_courses(client, auth, monkeypatch):
    import io

    from pypdf import PdfReader

    await seed(client, auth)
    a = await diner(client, auth, "A", "celiac")
    stub(monkeypatch, FakeProvider(picks("goulash"), picks("salmon-mango"), picks("pavlova")))
    event = (
        await client.post(
            "/api/v1/events", json=await compose_body(diners=[a["id"]]), headers=auth
        )
    ).json()

    res = await client.get(f"/api/v1/events/{event['id']}/menu.pdf", headers=auth)
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/pdf"

    reader = PdfReader(io.BytesIO(res.content))
    assert len(reader.pages) == 1
    page = reader.pages[0]
    assert float(page.mediabox.width) == 4.5 * 72
    assert float(page.mediabox.height) == 6.75 * 72

    text = page.extract_text()
    assert "Birthday dinner" in text
    assert "a birthday" in text
    assert "17 October 2026" in text
    # the courses, in service order, under their slot labels
    for label, title in (
        ("SOUP", "Hungarian Beef Goulash"),
        ("FISH", "Salmon with Mango"),
        ("DESSERT", "Berry Pavlova"),
    ):
        assert label in text
        assert title in text
    assert text.index("Hungarian Beef Goulash") < text.index("Berry Pavlova")
    # the table's constraints, discreetly, at the foot
    assert "Cooked for: Celiac" in text
    # the cook's own notes are not the guests' business
    assert "because goulash" not in text
    assert "servings" not in text
    # never the owner's name (CLAUDE.md §1)
    assert "marc" not in text.lower()
    assert "blanke" not in text.lower()


async def test_an_unfilled_course_prints_as_an_em_dash(client, auth, monkeypatch):
    import io

    from pypdf import PdfReader

    await seed(client, auth, GOULASH, PAVLOVA)
    stub(monkeypatch, FakeProvider("[]"))
    event = (
        await client.post(
            "/api/v1/events",
            json=await compose_body(structure={"n": 2, "counts": {"fish": 1, "dessert": 1}}),
            headers=auth,
        )
    ).json()
    res = await client.get(f"/api/v1/events/{event['id']}/menu.pdf", headers=auth)
    text = PdfReader(io.BytesIO(res.content)).pages[0].extract_text()
    assert "FISH" in text
    assert "—" in text
    assert "Berry Pavlova" in text


async def test_the_menu_card_needs_the_token(client, auth, monkeypatch):
    await seed(client, auth, PAVLOVA)
    stub(monkeypatch, FakeProvider("[]"))
    event = (
        await client.post(
            "/api/v1/events",
            json=await compose_body(structure={"n": 1, "counts": {"dessert": 1}}),
            headers=auth,
        )
    ).json()
    assert (await client.get(f"/api/v1/events/{event['id']}/menu.pdf")).status_code == 401
    _problem(await client.get(f"/api/v1/events/{uuid.uuid4()}/menu.pdf", headers=auth), 404)


def test_the_router_reads_the_composer_it_stubs():
    """Guard against the stub drifting off the call path: the router must reach the
    model through the same `get_provider` these tests replace."""
    assert menus_module.menu_compose is menu_compose
