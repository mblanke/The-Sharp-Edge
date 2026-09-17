"""What can I make? Ranking recipes by what the pantry is missing.

The pantry is a set of ingredient names the household has on hand. Matching uses
the shopping list's merge key (`shopping.normalise_name`), so "Yellow Onions" in the
pantry covers "yellow onion, diced" in a recipe exactly the way two recipes' onions
merge onto one shopping line. To-taste ingredients (amount 0) are assumed on hand,
as the shopping list already assumes when it drops them.

Pure and fixture-pinned (`shared/fixtures/pantry.*.json`), with a Swift port for local
notebook mode (CLAUDE.md §14). The web does not port it: the server ranks.
"""

from __future__ import annotations

from collections.abc import Iterable

from .shopping import normalise_name


def pantry_key(name: str) -> str:
    """The key a pantry item is stored and matched under."""
    return normalise_name(name)


def pantry_keys(names: Iterable[str]) -> set[str]:
    return {k for k in (normalise_name(n) for n in names) if k}


def missing_ingredients(ingredients: list[dict], pantry: Iterable[str]) -> list[str]:
    """Keys of the measured ingredients the pantry does not cover, in recipe order,
    each listed once."""
    have = pantry_keys(pantry)
    out: list[str] = []
    seen: set[str] = set()
    for ing in ingredients:
        if float(ing.get("amount") or 0) == 0:
            continue
        key = normalise_name(str(ing.get("name") or ""))
        if not key or key in have or key in seen:
            continue
        seen.add(key)
        out.append(key)
    return out


def rank_recipes(recipes: list[dict], pantry: Iterable[str],
                 max_missing: int | None = None) -> list[dict]:
    """Recipes ordered by how few ingredients they are missing, then by title.

    Each recipe is `{slug, title, noscale?, ingredients}`; reference cards
    (`noscale`) are not meals and are left out. Returns
    `[{slug, missing, missing_names}]`.
    """
    rows: list[tuple[tuple, dict]] = []
    for r in recipes:
        if r.get("noscale"):
            continue
        missing = missing_ingredients(r.get("ingredients") or [], pantry)
        if max_missing is not None and len(missing) > max_missing:
            continue
        title = str(r.get("title") or "")
        rows.append(((len(missing), title.casefold(), str(r.get("slug") or "")),
                     {"slug": r["slug"], "missing": len(missing), "missing_names": missing}))
    rows.sort(key=lambda x: x[0])
    return [row for _, row in rows]
