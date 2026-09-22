"""A printed menu may not claim a constraint nobody checked.

"Cooked for: Celiac" was printed from the guest list alone. Two ways that went wrong:
compose a menu without saying who is coming, then save the proposal naming a celiac,
and the card claimed it over wheat-flour cake; and an event's grammar check is a
snapshot taken when the menu was composed, so editing a dish afterwards left it saying
score 100 / issues [] forever while the card kept printing the claim. Paper outlives the
software (CLAUDE.md §1, §10).
"""

from __future__ import annotations

import io

from pypdf import PdfReader

BASE = {
    "category": "Entrées",
    "base_yield": 4,
    "yield_word": "servings",
    "steps": [{"text": "Cook."}],
}


async def _card_text(client, auth, event_id) -> str:
    res = await client.get(f"/api/v1/events/{event_id}/menu.pdf", headers=auth)
    assert res.status_code == 200, res.text
    reader = PdfReader(io.BytesIO(res.content))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


async def _event_with(client, auth, *, slug, ingredients, gf):
    """A recipe, a celiac guest, and a menu saved as a proposal naming that guest.

    Composing without diners and then saving the proposal is the shape the sweep found:
    the menu was never chosen for anyone, and the guest list is attached afterwards.
    """
    await client.post(
        "/api/v1/recipes",
        json={**BASE, "slug": slug, "title": slug.replace("-", " ").title(),
              "gf": gf, "ingredients": ingredients},
        headers=auth,
    )
    guest = await client.post(
        "/api/v1/diners", json={"name": "A guest", "constraints": ["celiac"]}, headers=auth
    )
    assert guest.status_code == 201, guest.text

    created = await client.post(
        "/api/v1/events",
        json={
            "title": "An Evening",
            "structure": {"n": 1, "counts": {"main": 1}},
            "diners": [guest.json()["id"]],
            "proposal": {
                "courses": [
                    {"slot": {"type": "main", "label": "Main", "portion": "main"},
                     "recipe_slug": slug,
                     "title": "The Dish", "reason": None, "portion": "main",
                     "servings": 2, "facts": None}
                ],
                "warnings": [],
                "check": {"score": 100, "issues": [], "courses": []},
            },
        },
        headers=auth,
    )
    assert created.status_code == 201, created.text
    return created.json()["id"]


async def test_the_card_does_not_claim_celiac_over_wheat_flour(client, auth):
    event_id = await _event_with(
        client, auth, slug="flour-cake", gf=False,
        ingredients=[{"amount": 200, "unit": "g", "name": "all-purpose flour"}])

    text = await _card_text(client, auth, event_id)
    assert "Cooked for: Celiac" not in text, "nothing had checked the courses"
    assert "Check before serving" in text
    assert "Celiac" in text, "and it has to name which one"


async def test_the_card_still_claims_a_constraint_the_courses_do_meet(client, auth):
    event_id = await _event_with(
        client, auth, slug="clean-braise", gf=True,
        ingredients=[{"amount": 900, "unit": "g", "name": "beef chuck"}])

    text = await _card_text(client, auth, event_id)
    assert "Cooked for: Celiac" in text
    assert "Check before serving" not in text


async def test_editing_the_dish_afterwards_changes_the_card(client, auth):
    """The frozen-snapshot half: the check is computed at print time, not stored.

    The event keeps `score 100 / issues []` from the moment it was composed. Edit a
    dish and the stored check never moves — so the card has to ask again.
    """
    event_id = await _event_with(
        client, auth, slug="was-clean", gf=True,
        ingredients=[{"amount": 900, "unit": "g", "name": "beef chuck"}])
    assert "Cooked for: Celiac" in await _card_text(client, auth, event_id)

    await client.put(
        "/api/v1/recipes/was-clean",
        json={**BASE, "title": "Was Clean", "gf": True,
              "ingredients": [{"amount": 2, "unit": "tbsp", "name": "soy sauce"}]},
        headers=auth,
    )

    text = await _card_text(client, auth, event_id)
    assert "Cooked for: Celiac" not in text, "the dish changed and the card must follow"
    assert "Check before serving" in text


async def test_an_unfilled_course_vouches_for_nothing(client, auth):
    """A proposal nobody has filled in yet printed "Cooked for: Celiac" on a card.

    `_unmet` looked at the courses that *have* a recipe and answered from those alone,
    so a menu of empty slots came back "all constraints met" (CLAUDE.md §1, §10).
    """
    guest = await client.post(
        "/api/v1/diners", json={"name": "A guest", "constraints": ["celiac"]}, headers=auth
    )
    created = await client.post(
        "/api/v1/events",
        json={
            "title": "An Empty Evening",
            "structure": {"n": 1, "counts": {"main": 1}},
            "diners": [guest.json()["id"]],
            "proposal": {
                "courses": [
                    {"slot": {"type": "main", "label": "Main", "portion": "main"},
                     "recipe_slug": None, "title": None, "reason": None,
                     "portion": "main", "servings": 2, "facts": None}
                ],
                "warnings": [],
                "check": {"score": 100, "issues": [], "courses": []},
            },
        },
        headers=auth,
    )
    assert created.status_code == 201, created.text

    text = await _card_text(client, auth, created.json()["id"])
    assert "Cooked for: Celiac" not in text, "nothing has been chosen yet"
    assert "Check before serving" in text
