"""What is in season: a produce calendar the planner and the composer consult.

One table of produce terms and the months they are at their best in a northern
temperate year (the household's), with a southern-temperate mirror six months out and
a tropical region where everything is always in. Matching reuses the shopping merge
key with whole-word terms, specific before general. Produce the table does not know
is neither in nor out of season — it is unknown, and scoring says so.

Pure and fixture-pinned (`shared/fixtures/season.*.json`) with Swift and TypeScript
ports (CLAUDE.md §14).
"""

from __future__ import annotations

from .density import has_term
from .shopping import normalise_name

REGIONS: tuple[str, ...] = ("northern-temperate", "southern-temperate", "tropical")
DEFAULT_REGION = "northern-temperate"

#: (term in normalised form, months 1–12 in season, northern temperate). Order is
#: specific-first.
CALENDAR: list[tuple[str, list[int]]] = [
    ("wild leek", [4, 5]), ("ramp", [4, 5]), ("fiddlehead", [5]), ("nettle", [4, 5]),
    ("garlic scape", [6, 7]), ("morel", [5, 6]), ("chanterelle", [8, 9, 10]),
    ("squash blossom", [6, 7, 8]), ("new potato", [6, 7]), ("sweet potato", [9, 10, 11, 12]),
    ("winter squash", [9, 10, 11, 12]), ("summer squash", [6, 7, 8, 9]),
    ("green bean", [7, 8, 9]), ("fava bean", [5, 6]), ("brussels sprout", [9, 10, 11, 12]),
    ("sweet corn", [7, 8, 9]), ("cherry tomato", [7, 8, 9, 10]),
    ("asparagus", [4, 5, 6]), ("rhubarb", [4, 5, 6]), ("pea", [5, 6, 7]), ("sorrel", [4, 5, 6]),
    ("radish", [4, 5, 6, 7, 8, 9, 10]), ("spinach", [4, 5, 6, 9, 10]), ("lettuce", [5, 6, 7, 8, 9, 10]),
    ("artichoke", [3, 4, 5, 9, 10]), ("strawberry", [5, 6, 7]), ("cherry", [6, 7]),
    ("apricot", [7]), ("raspberry", [7, 8]), ("blueberry", [7, 8]), ("currant", [7]),
    ("blackberry", [8, 9]), ("peach", [7, 8]), ("nectarine", [7, 8]), ("plum", [8, 9]),
    ("melon", [8, 9]), ("watermelon", [7, 8, 9]), ("corn", [7, 8, 9]),
    ("tomato", [7, 8, 9, 10]), ("cucumber", [6, 7, 8, 9]), ("zucchini", [6, 7, 8, 9]),
    ("eggplant", [7, 8, 9]), ("pepper", [7, 8, 9, 10]), ("basil", [6, 7, 8, 9]),
    ("beet", [7, 8, 9, 10, 11]), ("carrot", [7, 8, 9, 10, 11]), ("potato", [7, 8, 9, 10, 11, 12]),
    ("cauliflower", [6, 7, 8, 9, 10, 11]), ("broccoli", [6, 7, 8, 9, 10, 11]),
    ("fennel", [9, 10, 11]), ("fig", [8, 9, 10]), ("grape", [9, 10]), ("apple", [8, 9, 10, 11]),
    ("pear", [9, 10, 11]), ("quince", [10, 11]), ("cranberry", [9, 10, 11]),
    ("pumpkin", [9, 10, 11]), ("butternut", [9, 10, 11, 12]), ("squash", [9, 10, 11, 12]),
    ("kale", [9, 10, 11, 12]), ("cabbage", [9, 10, 11, 12, 1, 2]), ("leek", [9, 10, 11, 12, 1, 2, 3]),
    ("parsnip", [10, 11, 12, 1, 2, 3]), ("celeriac", [10, 11, 12, 1, 2, 3]), ("turnip", [9, 10, 11, 12]),
    ("persimmon", [10, 11, 12]), ("pomegranate", [10, 11, 12, 1]), ("chestnut", [10, 11, 12]),
    ("hazelnut", [9, 10]), ("maple syrup", [3, 4]), ("oyster", [9, 10, 11, 12, 1, 2, 3, 4]),
    ("mussel", [9, 10, 11, 12, 1, 2, 3, 4]), ("mackerel", [5, 6, 7, 8, 9]), ("wild salmon", [6, 7, 8, 9]),
    ("halibut", [3, 4, 5, 6, 7, 8, 9, 10, 11]), ("lamb", [4, 5, 6]), ("game", [10, 11, 12, 1]),
    ("venison", [10, 11, 12, 1]),
]


def _shift(months: list[int], by: int) -> list[int]:
    return sorted(((m - 1 + by) % 12) + 1 for m in months)


def months_for(term: str, region: str = DEFAULT_REGION) -> list[int] | None:
    """The months a table term is in season in a region; None for an unknown term."""
    for t, months in CALENDAR:
        if t == term:
            if region == "tropical":
                return list(range(1, 13))
            if region == "southern-temperate":
                return _shift(months, 6)
            return list(months)
    return None


def _repair(key: str) -> str:
    """The merge key drops one trailing "s", so "tomatoes" is "tomatoe" and
    "strawberries" is "strawberrie"; put the last word back into a form the calendar
    lists. Only the season lookup does this — the merge key itself stays as it is."""
    words = key.split()
    if not words:
        return key
    last = words[-1]
    if len(last) > 3 and last.endswith("ie"):
        last = last[:-2] + "y"
    elif last.endswith("oe"):
        last = last[:-1]
    elif last.endswith(("she", "che")):
        last = last[:-1]
    words[-1] = last
    return " ".join(words)


def season_term(name: str) -> str | None:
    """The first table term found in an ingredient name, or None."""
    key = _repair(normalise_name(name))
    if not key:
        return None
    for term, _ in CALENDAR:
        if has_term(key, term):
            return term
    return None


def in_season(name: str, month: int, region: str = DEFAULT_REGION) -> bool | None:
    """True/False for known produce, None for anything the calendar does not know."""
    term = season_term(name)
    if term is None or month < 1 or month > 12:
        return None
    return month in (months_for(term, region) or [])


def score(ingredients: list[dict], month: int, region: str = DEFAULT_REGION) -> dict:
    """`{in, out, unknown, out_names}` over a recipe's ingredients, recipe order."""
    n_in = n_out = n_unknown = 0
    out_names: list[str] = []
    for ing in ingredients:
        name = str(ing.get("name") or "")
        verdict = in_season(name, month, region)
        if verdict is None:
            n_unknown += 1
        elif verdict:
            n_in += 1
        else:
            n_out += 1
            out_names.append(name)
    return {"in": n_in, "out": n_out, "unknown": n_unknown, "out_names": out_names}


def whats_good(month: int, region: str = DEFAULT_REGION) -> list[str]:
    """Table terms in season this month, in table order."""
    if month < 1 or month > 12:
        return []
    return [term for term, _ in CALENDAR if month in (months_for(term, region) or [])]
