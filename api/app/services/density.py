"""Weight from volume, baker's percentages, and pan scaling.

"Give me everything in grams" needs a density per ingredient; a formula view for a
dough needs every ingredient as a percentage of the flour; moving a cake between tins
needs the ratio of their areas. All three are small tables and arithmetic, so they are
pinned by `shared/fixtures/density.*.json` and ported to Swift and TypeScript
(CLAUDE.md §14).

Ingredient matching reuses the shopping list's merge key (`shopping.normalise_name`),
and a table term matches when its words appear contiguously in that key, so
"all-purpose flour, sifted" finds "flour" and "olive oil" is found before "oil".
Household unit factors are the ones `scaling.convert_amount` already uses. Rounding
is half-up so the three ports agree to the digit.
"""

from __future__ import annotations

import math

from .scaling import _TO_G, _TO_ML, format_amount
from .shopping import normalise_name

#: g per ml, by term in normalised form. Specific terms come before general ones.
DENSITY_TABLE: list[tuple[str, float]] = [
    ("brown sugar", 0.85), ("icing sugar", 0.56), ("powdered sugar", 0.56), ("caster sugar", 0.85),
    ("sugar", 0.85),
    ("bread flour", 0.55), ("whole wheat flour", 0.55), ("almond flour", 0.4), ("rice flour", 0.6),
    ("cornstarch", 0.55), ("corn starch", 0.55), ("cornmeal", 0.65), ("flour", 0.53),
    ("cocoa", 0.5), ("rolled oat", 0.4), ("oats", 0.4), ("oat", 0.4),
    ("peanut butter", 1.05), ("butter", 0.96),
    ("olive oil", 0.92), ("vegetable oil", 0.92), ("canola oil", 0.92), ("sesame oil", 0.92),
    ("coconut oil", 0.92), ("oil", 0.92),
    ("honey", 1.42), ("maple syrup", 1.33), ("molasses", 1.4), ("golden syrup", 1.4),
    ("heavy cream", 1.0), ("sour cream", 1.0), ("creme fraiche", 1.0), ("cream", 1.0), ("buttermilk", 1.03),
    ("coconut milk", 0.97), ("milk", 1.03), ("yogurt", 1.03), ("yoghurt", 1.03),
    ("water", 1.0), ("stock", 1.0), ("broth", 1.0), ("wine", 0.99), ("beer", 1.0),
    ("vinegar", 1.0), ("soy sauce", 1.2), ("tamari", 1.2), ("fish sauce", 1.2),
    ("worcestershire", 1.1), ("juice", 1.04),
    ("rice", 0.8), ("lentil", 0.85), ("chickpea", 0.75), ("quinoa", 0.75), ("couscous", 0.7),
    ("kosher salt", 0.7), ("flaky salt", 0.5), ("sea salt", 1.1), ("salt", 1.2),
    ("baking soda", 0.9), ("baking powder", 0.9), ("yeast", 0.75),
    ("paprika", 0.45), ("cumin", 0.5), ("cinnamon", 0.5), ("black pepper", 0.5), ("pepper", 0.5),
    ("chili powder", 0.45), ("garlic powder", 0.6), ("onion powder", 0.6), ("curry powder", 0.5),
    ("breadcrumb", 0.4), ("panko", 0.25),
    ("chocolate chip", 0.65), ("chocolate", 0.65),
    ("almond", 0.6), ("walnut", 0.55), ("pecan", 0.5), ("cashew", 0.6), ("peanut", 0.65),
    ("raisin", 0.7), ("tomato paste", 1.1), ("ketchup", 1.15), ("mayonnaise", 0.95),
    ("mustard", 1.05), ("jam", 1.3),
]

#: g per piece for countables (unit ""), by term in normalised form.
PIECE_WEIGHTS: list[tuple[str, float]] = [
    ("egg white", 30), ("egg yolk", 18), ("egg", 50),
    ("garlic clove", 5), ("clove of garlic", 5), ("cloves of garlic", 5), ("clove garlic", 5),
    ("shallot", 30), ("red onion", 150), ("onion", 150),
    ("carrot", 70), ("sweet potato", 200), ("potato", 170),
    ("cherry tomato", 15), ("tomato", 120),
    ("lemon", 100), ("lime", 60), ("orange", 180), ("apple", 180),
    ("mango", 300), ("mangoe", 300), ("banana", 120), ("avocado", 170),
    ("jalapeno", 15), ("bell pepper", 150), ("cucumber", 300), ("zucchini", 200),
    ("chicken breast", 180), ("chicken thigh", 120), ("salmon fillet", 180),
    ("bay leaf", 0.2), ("bay leave", 0.2), ("cinnamon stick", 3),
    ("scallion", 15), ("green onion", 15), ("spring onion", 15),
    ("celery stalk", 40), ("celery rib", 40), ("celery", 40), ("leek", 200),
    ("corn tortilla", 30), ("tortilla", 45), ("slice of bread", 30), ("slice bread", 30),
]

#: Terms that count toward hydration in a baker's formula.
LIQUID_TERMS = ("water", "milk", "buttermilk", "beer", "juice", "stock", "broth")


def _round(x: float, places: int) -> float:
    f = 10 ** places
    return math.floor(x * f + 0.5) / f


def has_term(key: str, term: str) -> bool:
    words = key.split()
    tw = term.split()
    if not tw or len(tw) > len(words):
        return False
    return any(words[i:i + len(tw)] == tw for i in range(len(words) - len(tw) + 1))


def _lookup(table: list[tuple[str, float]], name: str) -> float | None:
    key = normalise_name(name)
    for term, value in table:
        if has_term(key, term):
            return value
    return None


def density_for(name: str) -> float | None:
    """g per ml for an ingredient, or None when the table does not know it."""
    return _lookup(DENSITY_TABLE, name)


def piece_weight(name: str) -> float | None:
    """g per piece for a countable ingredient, or None."""
    return _lookup(PIECE_WEIGHTS, name)


def to_grams(amount: float, unit: str, name: str) -> float | None:
    """The weight of `amount unit name`, or None when it cannot be known."""
    if not math.isfinite(amount) or amount < 0:
        return None
    if amount == 0:
        return 0.0
    if unit == "g":
        return float(amount)
    if unit in _TO_G:
        return amount * _TO_G[unit]
    if unit == "ml" or unit in _TO_ML:
        d = density_for(name)
        if d is None:
            return None
        ml = amount if unit == "ml" else amount * _TO_ML[unit]
        return ml * d
    if unit == "":
        w = piece_weight(name)
        return None if w is None else amount * w
    return None


def grams_display(amount: float, unit: str, name: str) -> str | None:
    """`to_grams` rendered the way every quantity in the app is rendered."""
    g = to_grams(amount, unit, name)
    return None if g is None else format_amount(g, "g")


def in_grams(ingredients: list[dict]) -> list[dict]:
    """Every ingredient with `grams` and `display` added (None where unknown)."""
    out = []
    for ing in ingredients:
        g = to_grams(float(ing.get("amount") or 0), str(ing.get("unit") or ""), str(ing.get("name") or ""))
        out.append({**ing, "grams": g, "display": None if g is None else format_amount(g, "g")})
    return out


def bakers_percent(ingredients: list[dict]) -> dict | None:
    """Every ingredient as a percentage of the flour, plus hydration.

    None when there is no flour or a flour weight cannot be known. Rows whose weight
    cannot be known carry `percent: None`.
    """
    rows = []
    flour_g = 0.0
    saw_flour = False
    for ing in ingredients:
        name = str(ing.get("name") or "")
        g = to_grams(float(ing.get("amount") or 0), str(ing.get("unit") or ""), name)
        key = normalise_name(name)
        is_flour = has_term(key, "flour")
        if is_flour:
            saw_flour = True
            if g is None:
                return None
            flour_g += g
        rows.append((name, key, g))
    if not saw_flour or flour_g <= 0:
        return None
    liquid = 0.0
    out_rows = []
    for name, key, g in rows:
        pct = None if g is None else _round(g / flour_g * 100, 1)
        if g is not None and any(has_term(key, t) for t in LIQUID_TERMS):
            liquid += g
        out_rows.append({"name": name, "grams": None if g is None else _round(g, 1), "percent": pct})
    return {"flour_g": _round(flour_g, 1), "hydration": _round(liquid / flour_g * 100, 1), "rows": out_rows}


def pan_area_cm2(pan: dict) -> float:
    """Area of a tin: round (`diameter_cm`), square (`side_cm`), rectangle (`width_cm`, `length_cm`)."""
    shape = str(pan.get("shape") or "")
    if shape == "round":
        r = float(pan["diameter_cm"]) / 2
        return math.pi * r * r
    if shape == "square":
        s = float(pan["side_cm"])
        return s * s
    if shape == "rectangle":
        return float(pan["width_cm"]) * float(pan["length_cm"])
    raise ValueError(f"unknown pan shape: {shape}")


def pan_factor(from_pan: dict, to_pan: dict) -> float:
    """Multiply a recipe by this to move it from one tin to another (area ratio, 2 dp)."""
    return _round(pan_area_cm2(to_pan) / pan_area_cm2(from_pan), 2)
