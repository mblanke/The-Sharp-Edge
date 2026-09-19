"""The batterie: what the kitchen owns, and what that makes possible.

An inventory is a list of items — pots, pans, ovens, burners, appliances, tools,
knives — with a capacity where it matters and a flag for gear kept gluten-free. A
recipe version can list what it needs. From those two lists this module answers
three questions the rest of the app asks: how far a recipe can be scaled before it
outgrows the largest vessel, what a recipe needs that the kitchen does not have, and
which step touches shared gear that a celiac cook should not trust.

Pure and fixture-pinned (`shared/fixtures/equipment.*.json`) with Swift and
TypeScript ports (CLAUDE.md §14): the iPad clamps the scale stepper in local
notebook mode.
"""

from __future__ import annotations

import math

from .density import density_for, has_term, piece_weight
from .scaling import _TO_G, _TO_ML
from .shopping import normalise_name

EQUIPMENT_KINDS: tuple[str, ...] = ("pot", "pan", "oven", "burner", "appliance", "tool", "knife")

#: Kinds that hold a recipe's volume.
VESSEL_KINDS = ("pot", "pan", "appliance")

#: Gear that keeps crumbs and flour: shared use is a risk for a celiac diner.
#: `gf_audit`'s docstring says its rules are "curated from the gf-reference card" and to
#: update both together. They had diverged: the card names "Shared grill grates: scrub hot
#: or use foil if breaded/marinated gluten food was cooked on them" and "Serving utensils:
#: keep separate so gluten-eating guests don't double-dip GF dishes", and neither grill nor
#: serving gear appeared here at all.
#: Written the way a cook says them and stored the way `normalise_name` reads them —
#: the list is compared against a *normalised* key, so a term that does not survive
#: normalisation is dead. Exactly one did not: "tongs" singularises to "tong", so the
#: one term on this list that names the classic double-dip utensil never matched its own
#: name. "grill tongs" warned, because "grill" is also on the list, and bare "tongs"
#: did not. `test_equipment.py` now asserts every term matches itself.
GF_SHARED_TERMS = [
    "toaster", "colander", "strainer", "sieve", "sifter", "cutting board", "chopping board",
    "board", "wooden spoon", "fryer", "deep fryer", "waffle iron", "pasta pot", "bread machine",
    "baking stone", "pizza stone", "rolling pin", "pastry brush",
    "grill", "grate", "grater", "serving spoon", "serving utensil", "tongs",
]

#: Fraction of a vessel's capacity a recipe may fill.
HEADROOM = 0.8


def _round1(x: float) -> float:
    return math.floor(x * 10 + 0.5) / 10


def ingredient_volume_ml(amount: float, unit: str, name: str) -> tuple[float | None, bool]:
    """(millilitres, known). Weights with no density are taken as water and marked
    unknown; a countable with no piece weight is None."""
    if amount == 0:
        return 0.0, True
    if unit == "ml":
        return float(amount), True
    if unit in _TO_ML:
        return amount * _TO_ML[unit], True
    if unit == "g" or unit in _TO_G:
        grams = float(amount) if unit == "g" else amount * _TO_G[unit]
        d = density_for(name)
        if d is None:
            return grams, False
        return grams / d, True
    if unit == "":
        w = piece_weight(name)
        if w is None:
            return None, False
        return amount * w / (density_for(name) or 1.0), True
    return None, False


def recipe_volume_ml(ingredients: list[dict]) -> dict:
    """`{ml, complete}` — the volume a recipe occupies, and whether every row was known."""
    total = 0.0
    complete = True
    for ing in ingredients:
        ml, known = ingredient_volume_ml(float(ing.get("amount") or 0), str(ing.get("unit") or ""),
                                         str(ing.get("name") or ""))
        if ml is not None:
            total += ml
        if not known:
            complete = False
    return {"ml": _round1(total), "complete": complete}


def _capacity(item: dict) -> float:
    try:
        return float(item.get("capacity_ml") or 0)
    except (TypeError, ValueError):
        return 0.0


def scale_ceiling(ingredients: list[dict], inventory: list[dict], headroom: float = HEADROOM) -> dict:
    """How far a recipe can be scaled before it outgrows the largest vessel.

    `{max_factor, limiting, capacity_ml, volume_ml, complete}`; `max_factor` is None
    when there is no vessel with a capacity or the recipe has no measurable volume. It
    is rounded down to one decimal and may be below 1 when the recipe already does
    not fit.
    """
    vol = recipe_volume_ml(ingredients)
    vessels = [i for i in inventory if str(i.get("kind") or "") in VESSEL_KINDS and _capacity(i) > 0
               and int(i.get("count", 1) or 0) > 0]
    if not vessels or vol["ml"] <= 0:
        return {"max_factor": None, "limiting": None, "capacity_ml": None,
                "volume_ml": vol["ml"], "complete": vol["complete"]}
    best = vessels[0]
    for item in vessels[1:]:
        if _capacity(item) > _capacity(best):
            best = item
    raw = _capacity(best) * headroom / vol["ml"]
    return {"max_factor": math.floor(raw * 10 + 1e-9) / 10, "limiting": str(best.get("name") or ""),
            "capacity_ml": _capacity(best), "volume_ml": vol["ml"], "complete": vol["complete"]}


def _names_match(a: str, b: str) -> bool:
    ka, kb = normalise_name(a), normalise_name(b)
    if not ka or not kb:
        return False
    return has_term(ka, kb) or has_term(kb, ka)


def _satisfies(need: dict, item: dict) -> bool:
    if str(item.get("kind") or "") != str(need.get("kind") or ""):
        return False
    if int(item.get("count", 1) or 0) < 1:
        return False
    if need.get("name") and not _names_match(str(need["name"]), str(item.get("name") or "")):
        return False
    minimum = need.get("min_capacity_ml")
    if minimum is not None and _capacity(item) < float(minimum):
        return False
    return True


def missing_equipment(needs: list[dict], inventory: list[dict]) -> list[dict]:
    """The needs nothing in the inventory satisfies, in recipe order."""
    return [need for need in needs if not any(_satisfies(need, item) for item in inventory)]


#: The same terms as the key they will be compared against.
GF_SHARED_KEYS = [normalise_name(t) or t for t in GF_SHARED_TERMS]


def _shared_risk(name: str) -> bool:
    key = normalise_name(name)
    return bool(key) and any(has_term(key, t) for t in GF_SHARED_KEYS)


def cross_contamination(needs: list[dict], inventory: list[dict]) -> list[dict]:
    """Needs met only by shared gear that keeps gluten around: `[{step_index, kind, name}]`."""
    out: list[dict] = []
    for need in needs:
        matches = [item for item in inventory if _satisfies(need, item)]
        if not matches or any(bool(item.get("gf_dedicated")) for item in matches):
            continue
        name = str(need.get("name") or matches[0].get("name") or "")
        if _shared_risk(name) or any(_shared_risk(str(m.get("name") or "")) for m in matches):
            out.append({"step_index": need.get("step_index"), "kind": str(need.get("kind") or ""),
                        "name": name})
    return out
