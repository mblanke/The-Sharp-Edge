"""The version service: numbering, the single current flag, labels."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Recipe
from app.services.versions import (
    NoCurrentVersion,
    append_version,
    apply_recipe_fields,
    current_version,
)
from tests.test_tags_pages import _recipe

BODY = {
    "ingredients": [{"amount": 1, "unit": "g", "name": "salt"}],
    "steps": [{"text": "Stir."}],
    "notes": [],
}


def _bare(slug: str = "probe") -> Recipe:
    return Recipe(slug=slug, title=slug.title(), category="Sides", base_yield=1)


def test_first_version_is_one_and_current():
    recipe = _bare()
    row = append_version(recipe, **BODY)
    assert row.version == 1
    assert row.is_current is True
    assert row.label is None
    assert recipe.versions == [row]
    assert current_version(recipe) is row


def test_numbering_continues_from_the_highest_existing_version():
    recipe = _bare()
    for _ in range(3):
        append_version(recipe, **BODY)
    row = append_version(recipe, **BODY)
    assert row.version == 4
    assert [v.version for v in recipe.versions] == [1, 2, 3, 4]


def test_only_the_newest_version_is_current():
    recipe = _bare()
    first = append_version(recipe, **BODY)
    second = append_version(recipe, **BODY)
    third = append_version(recipe, **BODY)
    assert [v.is_current for v in (first, second, third)] == [False, False, True]
    assert current_version(recipe) is third


def test_label_is_stored_as_given():
    recipe = _bare()
    assert append_version(recipe, **BODY, label="overnight").label == "overnight"
    assert append_version(recipe, **BODY).label is None


def test_body_is_stored_as_given():
    recipe = _bare()
    ingredients = [{"amount": 2, "unit": "cup", "name": "stock", "note": "GF"}]
    steps = [{"text": "Simmer.", "timer_seconds": 600}]
    row = append_version(recipe, ingredients=ingredients, steps=steps, notes=["Keep warm."])
    assert row.ingredients == ingredients
    assert row.steps == steps
    assert row.notes == ["Keep warm."]


def test_current_version_raises_when_nothing_is_flagged():
    recipe = _bare()
    with pytest.raises(NoCurrentVersion):
        current_version(recipe)
    row = append_version(recipe, **BODY)
    row.is_current = False
    with pytest.raises(NoCurrentVersion, match="probe"):
        current_version(recipe)


def test_apply_recipe_fields_skips_none():
    class Payload:
        title = "New Title"
        category = None
        meta = None
        base_yield = 4
        yield_word = None
        gf = False
        noscale = None
        source = None
        status = None

    recipe = _bare()
    recipe.gf = True
    recipe.meta = "keep me"
    apply_recipe_fields(recipe, Payload())
    assert recipe.title == "New Title"
    assert recipe.base_yield == 4
    assert recipe.gf is False  # False is a value, not an omission
    assert recipe.category == "Sides"
    assert recipe.meta == "keep me"


def test_apply_recipe_fields_honours_an_explicit_field_list():
    class Payload:
        title = "Renamed"
        status = "archived"

    recipe = _bare()
    recipe.status = "active"
    apply_recipe_fields(recipe, Payload(), fields=("title",))
    assert recipe.title == "Renamed"
    assert recipe.status == "active"


async def test_appended_versions_persist_through_the_relationship(session_factory):
    async with session_factory() as session:
        recipe = _bare("persisted")
        append_version(recipe, **BODY, label="v1")
        session.add(recipe)
        await session.commit()

    async with session_factory() as session:
        recipe = (
            await session.execute(
                select(Recipe)
                .where(Recipe.slug == "persisted")
                .options(selectinload(Recipe.versions))
            )
        ).scalar_one()
        append_version(recipe, **BODY, label="v2")
        await session.commit()

    async with session_factory() as session:
        recipe = (
            await session.execute(
                select(Recipe)
                .where(Recipe.slug == "persisted")
                .options(selectinload(Recipe.versions))
            )
        ).scalar_one()
        assert [(v.version, v.label, v.is_current) for v in recipe.versions] == [
            (1, "v1", False),
            (2, "v2", True),
        ]
        assert current_version(recipe).version == 2


async def test_restore_labels_the_new_version_after_its_source(client, auth):
    await client.post("/api/v1/recipes", json=_recipe("stew"), headers=auth)
    await client.put(
        "/api/v1/recipes/stew",
        json={**BODY, "label": "less salt"},
        headers=auth,
    )

    # v1 had no label → the restore names its source
    res = await client.post("/api/v1/recipes/stew/versions/1/restore", headers=auth)
    assert res.status_code == 200, res.text
    assert res.json()["current_version"]["version"] == 3
    assert res.json()["current_version"]["label"] == "restored v1"

    # v2 had a label → the label comes along unchanged
    res = await client.post("/api/v1/recipes/stew/versions/2/restore", headers=auth)
    assert res.json()["current_version"]["version"] == 4
    assert res.json()["current_version"]["label"] == "less salt"

    versions = (await client.get("/api/v1/recipes/stew/versions")).json()
    assert [v["is_current"] for v in versions] == [False, False, False, True]
