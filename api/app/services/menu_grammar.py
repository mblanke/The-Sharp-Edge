"""The rules a proposed menu must satisfy, checked before a suggestion is shown.

The menu composer asks a local model for a dish per slot; this module is what sits
between that suggestion and the screen. It classifies each dish (protein, technique,
which heat it needs, whether it can be made ahead), then checks the menu as a whole:
does each dish fit its slot, does a protein or technique repeat, does every course
pass every diner, do adjacent courses fight over one oven, is enough of it
make-ahead. Issues are returned, not refusals, and a score lets candidates be
re-ranked.

Pure and fixture-pinned (`shared/fixtures/menu_grammar.*.json`) with Swift and
TypeScript ports (CLAUDE.md §14): the iPad composes a menu in local notebook mode.
"""

from __future__ import annotations

import math
import re
import unicodedata

from .constraints import evaluate_for_diners
from .density import has_term
from .menu_structure import portion_factor
from .shopping import normalise_name

#: Protein groups in match order; the first ingredient (in recipe order) matching a
#: group names the dish's protein. Stocks and sauces are skipped.
PROTEIN_GROUPS: list[tuple[str, list[str]]] = [
    ("beef", ["beef", "steak", "brisket", "oxtail", "short rib", "ground beef", "mince"]),
    ("veal", ["veal"]),
    ("pork", ["pork", "bacon", "ham", "prosciutto", "pancetta", "chorizo", "salami", "sausage",
              "pepperoni", "guanciale", "lardon"]),
    ("lamb", ["lamb", "mutton"]),
    ("poultry", ["chicken", "turkey", "duck", "goose", "poussin", "quail"]),
    ("game", ["venison", "rabbit", "boar", "pheasant", "partridge"]),
    ("fish", ["fish", "salmon", "tuna", "cod", "trout", "halibut", "haddock", "sardine",
              "mackerel", "anchovy", "anchovie", "sea bass", "bass", "snapper", "sole", "monkfish"]),
    ("shellfish", ["shrimp", "prawn", "crab", "lobster", "clam", "mussel", "oyster", "scallop",
                   "squid", "octopus", "calamari", "crayfish", "langoustine"]),
    ("egg", ["egg"]),
    ("cheese", ["cheese", "parmesan", "cheddar", "mozzarella", "feta", "ricotta", "gruyere",
                "brie", "goat cheese", "halloumi", "paneer", "burrata"]),
    ("legume", ["lentil", "chickpea", "bean", "tofu", "tempeh"]),
]
PROTEIN_SKIP = ["stock", "broth", "bouillon", "sauce", "worcestershire", "paste", "powder"]

#: (technique, terms on step text, heat, make-ahead friendly). Order breaks ties.
TECHNIQUES: list[tuple[str, list[str], str, bool]] = [
    ("braise", ["braise", "braised", "braising", "stew", "stewed", "stewing", "simmer", "simmered",
                "simmering"], "hob", True),
    ("roast", ["roast", "roasted", "roasting"], "oven", False),
    ("bake", ["bake", "baked", "baking"], "oven", True),
    ("grill", ["grill", "grilled", "grilling", "barbecue", "barbecued", "bbq", "broil", "broiled",
               "char"], "grill", False),
    ("fry", ["fry", "fried", "frying", "saute", "sauteed", "sauteing", "sear", "seared", "searing",
             "pan fry", "deep fry", "stir fry", "stir fried", "brown", "browned"], "hob", False),
    ("poach", ["poach", "poached", "poaching"], "hob", True),
    ("steam", ["steam", "steamed", "steaming"], "hob", False),
    ("boil", ["boil", "boiled", "boiling", "blanch", "blanched"], "hob", False),
    ("confit", ["confit"], "oven", True),
    ("sous vide", ["sous vide"], "hob", True),
    ("smoke", ["smoke", "smoked", "smoking"], "grill", True),
    ("raw", ["raw", "ceviche", "tartare", "carpaccio", "crudo", "marinate", "marinated", "chill",
             "chilled", "refrigerate"], "none", True),
]

#: Which recipe categories fit a slot. Empty means any. The names are the notebook's
#: own (`master_export.CATEGORY_ORDER`); a name that is not one of those silently
#: matches nothing, which is how "Soups" once kept every soup out of a soup course.
SLOT_CATEGORIES: dict[str, list[str]] = {
    "amuse": ["Appetizers & Preserves", "Sauces & Salsas", "Salads", "Sides", "Soups & Stews"],
    "appetizer": ["Appetizers & Preserves", "Salads", "Soups & Stews", "Sides", "Pasta", "Sandwiches"],
    "soup": ["Soups & Stews"],
    "salad": ["Salads"],
    "fish": ["Entrées", "Appetizers & Preserves", "Pasta"],
    "intermezzo": ["Drinks", "Baking & Desserts", "Sauces & Salsas"],
    "main": ["Entrées", "Pasta", "Sandwiches"],
    "cheese": [],
    "dessert": ["Baking & Desserts", "Breakfast"],
    "mignardises": ["Baking & Desserts"],
}

MAKE_AHEAD_TARGETS: dict[str, float] = {"none": 0.0, "some": 0.3, "mostly": 0.6, "all": 1.0}

_WORD = re.compile(r"[^a-z0-9]+")


def _step_key(text: str) -> str:
    """Lower-cased, accent-folded, punctuation-free step text for word matching."""
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return _WORD.sub(" ", t).strip()


def protein_of(ingredients: list[dict]) -> str | None:
    for ing in ingredients:
        key = normalise_name(str(ing.get("name") or ""))
        if not key or any(has_term(key, s) for s in PROTEIN_SKIP):
            continue
        for group, terms in PROTEIN_GROUPS:
            if any(has_term(key, t) for t in terms):
                return group
    return None


def technique_of(steps: list[dict]) -> str | None:
    counts = {name: 0 for name, _, _, _ in TECHNIQUES}
    for step in steps:
        key = _step_key(str(step.get("text") or ""))
        words = key.split()
        for name, terms, _, _ in TECHNIQUES:
            for term in terms:
                tw = term.split()
                n = len(tw)
                for i in range(len(words) - n + 1):
                    if words[i:i + n] == tw:
                        counts[name] += 1
    best, best_n = None, 0
    for name, _, _, _ in TECHNIQUES:
        if counts[name] > best_n:
            best, best_n = name, counts[name]
    return best


def classify(recipe: dict) -> dict:
    """`{protein, technique, heat, make_ahead}` for a recipe `{ingredients, steps, make_ahead?}`."""
    technique = technique_of(recipe.get("steps") or [])
    heat, ahead = "none", False
    for name, _, h, a in TECHNIQUES:
        if name == technique:
            heat, ahead = h, a
            break
    if recipe.get("make_ahead") is not None:
        ahead = bool(recipe["make_ahead"])
    return {"protein": protein_of(recipe.get("ingredients") or []), "technique": technique,
            "heat": heat, "make_ahead": ahead}


def fits_slot(slot_type: str, category: str, protein: str | None) -> bool:
    allowed = SLOT_CATEGORIES.get(slot_type)
    if allowed is None:
        return False
    if not allowed:
        return True
    if category not in allowed:
        return False
    if slot_type == "fish":
        return protein in ("fish", "shellfish")
    return True


def servings_for(portion: str, diners: int) -> int:
    """How many base servings a slot needs for this many diners."""
    if diners < 1:
        return 0
    return max(1, int(math.floor(diners * portion_factor(portion) + 0.5)))


def check(courses: list[dict], diners: list[dict] | None = None, equipment: dict | None = None,
          make_ahead: str = "none") -> dict:
    """Issues for a proposed menu and a 0–100 score.

    Each course is `{slot: {type, portion, label?}, recipe: {slug, title, category, gf,
    ingredients, steps, make_ahead?}}`. `equipment` is `{ovens, burners}`.
    """
    diners = diners or []
    equipment = equipment or {}
    ovens = int(equipment.get("ovens", 1))
    burners = int(equipment.get("burners", 4))
    issues: list[dict] = []
    facts = []
    for i, course in enumerate(courses):
        recipe = course.get("recipe") or {}
        slot = course.get("slot") or {}
        c = classify(recipe)
        facts.append(c)
        if not fits_slot(str(slot.get("type") or ""), str(recipe.get("category") or ""), c["protein"]):
            issues.append({"code": "slot-fit", "severity": "warn", "index": i,
                           "message": f"{recipe.get('title') or 'This dish'} is not a "
                                      f"{slot.get('type')} course."})
    seen_protein: dict[str, int] = {}
    for i, c in enumerate(facts):
        p = c["protein"]
        if p and p not in ("egg", "cheese", "legume"):
            if p in seen_protein:
                issues.append({"code": "protein-repeat", "severity": "warn", "index": i,
                               "message": f"{p} again after course {seen_protein[p] + 1}."})
            else:
                seen_protein[p] = i
    for i in range(1, len(facts)):
        t = facts[i]["technique"]
        if t and t == facts[i - 1]["technique"]:
            issues.append({"code": "technique-repeat", "severity": "warn", "index": i,
                           "message": f"Two {t} courses in a row."})
    if diners:
        for i, course in enumerate(courses):
            recipe = course.get("recipe") or {}
            # `steps` too: this rebuilt the recipe dict by hand and left the method
            # out, so a GF-ticked dish that dredges the beef in flour scored a clean
            # menu — while `evaluate_for_diners` on the very same dict said `swap`
            # (CLAUDE.md §1).
            result = evaluate_for_diners({"gf": recipe.get("gf"),
                                          "ingredients": recipe.get("ingredients") or [],
                                          "steps": recipe.get("steps") or []}, diners)
            for issue in result["issues"]:
                who = ", ".join(issue.get("diners") or [])
                issues.append({"code": "constraint", "severity": issue["severity"], "index": i,
                               "message": f"{issue['ingredient'] or 'This course'}: "
                                          f"{issue['reason']} ({who})."})
    for i in range(1, len(facts)):
        if facts[i]["heat"] == "oven" and facts[i - 1]["heat"] == "oven" and ovens < 2:
            issues.append({"code": "oven-contention", "severity": "warn", "index": i,
                           "message": "Two oven courses in a row with one oven."})
    run = 0
    for i, c in enumerate(facts):
        run = run + 1 if c["heat"] == "hob" else 0
        if run > burners:
            issues.append({"code": "hob-contention", "severity": "warn", "index": i,
                           "message": f"More consecutive hob courses than burners ({burners})."})
            run = 0
    target = MAKE_AHEAD_TARGETS.get(make_ahead, 0.0)
    if courses and target > 0:
        ratio = sum(1 for c in facts if c["make_ahead"]) / len(courses)
        if ratio + 1e-9 < target:
            issues.append({"code": "make-ahead", "severity": "warn",
                           "message": f"{int(round(ratio * 100))}% of the menu can be made ahead; "
                                      f"you asked for {make_ahead}."})
    fails = sum(1 for x in issues if x["severity"] == "fail")
    warns = len(issues) - fails
    score = max(0, 100 - 40 * fails - 10 * warns)
    return {"score": score, "issues": issues, "courses": facts}
