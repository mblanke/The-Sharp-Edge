"""What the assistant is told about gluten, before it says anything.

Two things the prompt did. It handed the model `"gf": true` from the owner's own flag
with nothing beside it — and the app's own audit may disagree with that flag, which is
the entire reason the audit exists — so the model was invited to repeat an unchecked
claim in its own words. And the hidden-gluten reference was attached on an English
keyword list, so a question in any of the other three languages this app captures in,
or one that simply does not use the words ("can my sister eat this?"), got none of it.

GF is load-bearing (CLAUDE.md §1).
"""

from __future__ import annotations

import pytest

from app.routers.ask import _GF_TRIGGERS, _gf_guard, _recipe_context

pytestmark = pytest.mark.usefixtures("rows_past_the_gate")

BASE = {
    "category": "Entrées",
    "base_yield": 4,
    "yield_word": "servings",
    "steps": [{"text": "Cook."}],
}


async def _make(client, auth, slug, ingredients, gf=True, steps=None):
    res = await client.post(
        "/api/v1/recipes",
        json={**BASE, "slug": slug, "title": slug.title(), "gf": gf,
              "ingredients": ingredients, **({"steps": steps} if steps else {})},
        headers=auth,
    )
    assert res.status_code == 201, res.text


async def test_the_risks_travel_with_the_flag(client, auth, session_factory):
    await _make(client, auth, "mislabelled", [{"amount": 2, "unit": "tbsp", "name": "soy sauce"}])
    async with session_factory() as session:
        ctx, _hint, _ref, risky, _risks = await _recipe_context(session, "mislabelled")

    assert '"gf": true' in ctx.lower(), "the flag is still passed, as context"
    assert "gf_risks" in ctx, "and the audit's disagreement with it goes too"
    assert "soy sauce" in ctx
    assert "Do not describe it as gluten-free without naming them" in ctx
    assert risky is True


async def test_gluten_in_the_method_counts_as_risky_too(client, auth, session_factory):
    await _make(client, auth, "dredged", [{"amount": 900, "unit": "g", "name": "beef chuck"}],
                steps=[{"text": "Dredge the beef in flour."}])
    async with session_factory() as session:
        ctx, _hint, _ref, risky, _risks = await _recipe_context(session, "dredged")
    assert risky is True
    assert "gf_method_risks" in ctx


async def test_a_clean_recipe_gets_no_warning_paragraph(client, auth, session_factory):
    await _make(client, auth, "plain-braise", [{"amount": 900, "unit": "g", "name": "beef chuck"}])
    async with session_factory() as session:
        ctx, _hint, _ref, risky, _risks = await _recipe_context(session, "plain-braise")
    assert risky is False
    assert "Do not describe it" not in ctx


@pytest.mark.parametrize(
    "question",
    [
        "Kann ich die Sojasauce ersetzen?",
        "Ist das glutenfrei?",
        "Par quoi remplacer la sauce soja ?",
        "C'est sans gluten ?",
        "Pot să înlocuiesc sosul de soia?",
        "Este fără gluten?",
    ],
)
def test_the_trigger_speaks_the_languages_the_app_captures_in(question: str):
    from app.services.gf_audit import strip_invisible

    assert _GF_TRIGGERS.search(strip_invisible(question)), question


async def test_a_risky_recipe_attaches_the_reference_whatever_the_question_says(
    client, auth, session_factory
):
    """A keyword list is a guess at how somebody will phrase a question."""
    question = "can my sister eat this?"
    assert not _GF_TRIGGERS.search(question), "the premise: nothing in it trips the list"

    # The reference card itself, which is what the guard attaches.
    res = await client.post(
        "/api/v1/recipes",
        json={**BASE, "slug": "gf-reference", "title": "Hidden Gluten",
              "category": "Reference", "gf": False, "ingredients": [],
              "steps": [{"text": "Soy sauce is usually wheat-brewed."}],
              "notes": ["Malt is barley."]},
        headers=auth,
    )
    assert res.status_code == 201, res.text

    async with session_factory() as session:
        assert await _gf_guard(session, question) == ""
        attached = await _gf_guard(session, question, risky=True)
    assert "celiac" in attached.lower(), "the recipe on screen has gluten in it"
