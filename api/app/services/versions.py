"""Append-only recipe versions.

Every write to a recipe body — create, edit, restore, batch import — mints a new
`recipe_version` row and marks it current. Four call sites each carried their own
copy of that rule, and the numbering and the current-flag flip are exactly the kind
of thing that drifts when copied. This is the one place they live.

The new row is appended through `recipe.versions`, not added to the session on its
own: a standalone row leaves the loaded relationship stale, and the response builder
then finds no current version.
"""

from __future__ import annotations

from collections.abc import Iterable

from app.models import Recipe, RecipeVersion

#: Scalar recipe fields an update may set in place (the slug never changes).
RECIPE_FIELDS: tuple[str, ...] = (
    "title",
    "category",
    "meta",
    "base_yield",
    "yield_word",
    "gf",
    "noscale",
    "source",
    "status",
)


class NoCurrentVersion(LookupError):
    """A recipe with no version flagged current — a data fault, never a request error."""


def current_version(recipe: Recipe) -> RecipeVersion:
    current = [v for v in recipe.versions if v.is_current]
    if not current:
        raise NoCurrentVersion(f"Recipe '{recipe.slug}' has no current version")
    return current[-1]


def append_version(
    recipe: Recipe,
    *,
    ingredients: list,
    steps: list,
    notes: list,
    label: str | None = None,
    equipment: list | None = None,
) -> RecipeVersion:
    """Add the next version to `recipe` and make it the only current one.

    Numbering is `max + 1`, or 1 for a recipe with no versions yet. The body is
    stored as given — callers serialise their own ingredient and step shapes.
    `equipment` is what the version needs from the batterie; a caller that does
    not know about equipment yet leaves it out and gets an empty list.
    """
    for existing in recipe.versions:
        existing.is_current = False
    number = max((v.version for v in recipe.versions), default=0) + 1
    row = RecipeVersion(
        version=number,
        label=label,
        ingredients=ingredients,
        steps=steps,
        notes=notes,
        equipment=list(equipment or []),
        is_current=True,
    )
    recipe.versions.append(row)
    return row


def apply_recipe_fields(
    recipe: Recipe, payload: object, fields: Iterable[str] = RECIPE_FIELDS
) -> None:
    """Copy the scalar fields of `payload` onto `recipe`, skipping those left None."""
    for field in fields:
        value = getattr(payload, field)
        if value is not None:
            setattr(recipe, field, value)
