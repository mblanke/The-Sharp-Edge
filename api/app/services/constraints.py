"""Who is eating, and whether a recipe is safe for them.

A diner carries constraints — celiac, vegetarian, vegan, nut-free, dairy-free,
egg-free, shellfish-free, pork-free, alcohol-free — and `evaluate` checks a recipe's
current ingredients against a set of them, returning issues rather than a bare
verdict so a screen can name the ingredient and the diner it concerns.

Celiac is the load-bearing one (CLAUDE.md §1) and reuses `gf_audit.scan_ingredients`
exactly, so a recipe that would fail the admin audit fails here for the same reason.
The other constraints are word tables on the shopping merge key, with clearing terms
("coconut milk" is not dairy, "oyster mushroom" is not shellfish) checked first.

Pure and fixture-pinned (`shared/fixtures/constraints.evaluate.json`,
`gf_audit.scan_ingredients.json`), with Swift and TypeScript ports (CLAUDE.md §14).
"""

from __future__ import annotations

from dataclasses import dataclass

from .density import has_term
from .gf_audit import blank, scan_ingredients, scan_steps
from .shopping import normalise_name

CONSTRAINTS: tuple[str, ...] = (
    "celiac", "vegetarian", "vegan", "nut_free", "dairy_free",
    "egg_free", "shellfish_free", "pork_free", "alcohol_free",
)

LABELS: dict[str, str] = {
    "celiac": "Celiac",
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "nut_free": "Nut-free",
    "dairy_free": "Dairy-free",
    "egg_free": "Egg-free",
    "shellfish_free": "Shellfish-free",
    "pork_free": "Pork-free",
    "alcohol_free": "Alcohol-free",
}

MEAT_TERMS = [
    "beef", "steak", "veal", "lamb", "mutton", "pork", "bacon", "ham", "prosciutto",
    "pancetta", "chorizo", "salami", "sausage", "pepperoni", "chicken", "turkey", "duck",
    "goose", "venison", "rabbit", "mince", "lard", "gelatin", "gelatine", "bone broth",
    "anchovy", "anchovie", "fish sauce", "oyster sauce", "worcestershire", "fish",
    "salmon", "tuna", "cod", "trout", "halibut", "haddock", "sardine", "mackerel",
    "shrimp", "prawn", "crab", "lobster", "clam", "mussel", "oyster", "scallop", "squid",
    "octopus", "calamari",
]
VEG_CLEARED = [
    "vegan", "vegetarian", "plant based", "veggie", "meat free", "meatless",
    "oyster mushroom", "king oyster mushroom", "crab apple",
]
DAIRY_TERMS = [
    "milk", "butter", "cream", "cheese", "yogurt", "yoghurt", "buttermilk", "ghee", "whey",
    "parmesan", "parmigiano", "cheddar", "mozzarella", "feta", "ricotta", "mascarpone",
    "creme fraiche", "gruyere", "gouda", "brie", "paneer", "kefir", "custard", "ice cream",
    "condensed milk",
]
DAIRY_CLEARED = [
    "coconut milk", "almond milk", "oat milk", "soy milk", "rice milk", "cashew milk",
    "nut milk", "coconut cream", "cashew cream", "cocoa butter", "peanut butter",
    "almond butter", "cashew butter", "apple butter", "vegan butter", "vegan cheese",
    "dairy free", "coconut yogurt", "soy yogurt",
    # Named after a dairy thing without being one. Without these the app tells a vegan
    # that cream of tartar is dairy, which is how a cook learns to ignore the warnings.
    "cream of tartar", "sunflower seed butter", "seed butter", "plant based butter",
    "tofu ricotta", "vegan ricotta", "cashew ricotta", "shea butter", "body butter",
    "vegan sour cream", "coconut butter",
]
EGG_TERMS = ["egg", "mayonnaise", "mayo", "meringue", "aioli", "custard"]
EGG_CLEARED = [
    "egg free", "vegan mayonnaise", "vegan mayo",
    # The standard egg replacers are named after the egg they replace.
    "flax egg", "chia egg", "egg replacer", "egg substitute", "vegan egg",
]
NUT_TERMS = [
    "almond", "walnut", "pecan", "cashew", "pistachio", "hazelnut", "macadamia", "pine nut",
    "peanut", "nut", "nuts", "marzipan", "praline", "nutella", "brazil nut", "frangipane",
]
NUT_CLEARED = ["nut free"]
SHELLFISH_TERMS = [
    "shrimp", "prawn", "crab", "lobster", "clam", "mussel", "oyster", "scallop", "crayfish",
    "crawfish", "langoustine", "squid", "calamari", "octopus", "surimi", "imitation crab",
    "shrimp paste",
]
SHELLFISH_CLEARED = ["oyster mushroom", "king oyster mushroom", "crab apple", "oyster plant"]
PORK_TERMS = [
    "pork", "bacon", "ham", "prosciutto", "pancetta", "chorizo", "salami", "lard", "sausage",
    "speck", "guanciale", "lardon", "pepperoni", "mortadella", "spam",
]
PORK_CLEARED = [
    "turkey bacon", "chicken sausage", "beef sausage", "vegan sausage", "veggie sausage",
    "turkey ham", "lamb sausage",
]
ALCOHOL_TERMS = [
    "wine", "beer", "bourbon", "whisky", "whiskey", "tequila", "rum", "vodka", "gin", "brandy",
    "cognac", "sherry", "port", "vermouth", "sake", "mirin", "kirsch", "marsala", "liqueur",
    "lager", "stout", "ale", "cider", "champagne", "prosecco", "grappa", "calvados", "amaretto",
    "cointreau", "triple sec", "madeira", "armagnac", "pastis", "ouzo", "absinthe",
]
ALCOHOL_CLEARED = ["vinegar", "ginger ale", "ginger beer", "root beer", "non alcoholic", "alcohol free"]
VEGAN_TERMS = MEAT_TERMS + DAIRY_TERMS + EGG_TERMS + ["honey", "beeswax"]
VEGAN_CLEARED = VEG_CLEARED + DAIRY_CLEARED + EGG_CLEARED

#: constraint → (flagging terms, clearing terms, reason)
RULES: dict[str, tuple[list[str], list[str], str]] = {
    "vegetarian": (MEAT_TERMS, VEG_CLEARED, "meat or fish"),
    "vegan": (VEGAN_TERMS, VEGAN_CLEARED, "animal product"),
    "nut_free": (NUT_TERMS, NUT_CLEARED, "tree nut or peanut"),
    "dairy_free": (DAIRY_TERMS, DAIRY_CLEARED, "dairy"),
    "egg_free": (EGG_TERMS, EGG_CLEARED, "egg"),
    "shellfish_free": (SHELLFISH_TERMS, SHELLFISH_CLEARED, "shellfish"),
    "pork_free": (PORK_TERMS, PORK_CLEARED, "pork"),
    "alcohol_free": (ALCOHOL_TERMS, ALCOHOL_CLEARED, "alcohol"),
}

NOT_MARKED_GF = "not marked gluten-free"

#: A recipe marked gluten-free with nothing to scan — no rows, no method, or only
#: blanks — got the same `ok` as one where thirty-one rules ran over eleven rows, and
#: the menu card printed "Cooked for: Celiac" over a title. Zero rows checked is not a
#: scan; it is a doubt (CLAUDE.md §1).
NOTHING_TO_CHECK = "nothing to check yet"

#: A recipe marked gluten-free that still names a risky ingredient is not a doubt — it
#: is an instruction. The owner ticked the box because the dish *can* be gluten-free,
#: and four of this notebook's sixteen GF recipes say so in the line itself ("tamari or
#: soy sauce", "soy sauce (or tamari for gluten-free)"). Scoring that the same as "nobody
#: ticked the box on this clean roast chicken" told a celiac the same thing about two
#: states that need opposite actions. `swap` names the one thing to do, and the rule's
#: own `why` already carries which product to reach for.
SWAP_REQUIRED = "swap"


@dataclass(frozen=True)
class Issue:
    constraint: str
    reason: str
    #: "fail" cannot be served as written · "swap" can, using the gluten-free version
    #: of the named ingredient · "warn" is a doubt rather than an instruction.
    severity: str  # "fail" | "swap" | "warn"
    ingredient: str | None = None
    term: str | None = None

    def to_dict(self) -> dict:
        return {"constraint": self.constraint, "ingredient": self.ingredient,
                "term": self.term, "reason": self.reason, "severity": self.severity}


def _wanted(constraints: list[str]) -> list[str]:
    out: list[str] = []
    for c in constraints:
        if c in CONSTRAINTS and c not in out:
            out.append(c)
    return out


def evaluate(recipe: dict, constraints: list[str]) -> dict:
    """`{verdict: ok|warn|fail, issues: [...]}` for a recipe `{gf, ingredients}`.

    Constraints are checked in the order given (unknown ones ignored); issues are in
    constraint order, then ingredient order.

    Celiac has three outcomes, not two. A risky ingredient in a recipe nobody marked
    gluten-free is a `fail` — it cannot be served as written. The same ingredient in a
    recipe that *is* marked is a `swap`: the dish is gluten-free with the GF version of
    that one thing, and the rule's `why` names it. A recipe nobody marked, with nothing
    risky found, is a `warn` — a doubt, not an instruction.
    """
    ingredients = recipe.get("ingredients") or []
    # The method counts. `scan_steps` was added so a dish that dredges the beef in flour
    # stops reading as gluten-free, and this — the answer every diner check, every menu
    # card and `GET /recipes/{slug}/constraints` is built on — still read the ingredient
    # rows alone, so it returned "ok" for a celiac on exactly that dish (CLAUDE.md §1).
    steps = recipe.get("steps") or []
    issues: list[Issue] = []
    for c in _wanted(constraints):
        if c == "celiac":
            gf = bool(recipe.get("gf"))
            risks = scan_ingredients(ingredients)
            severity = SWAP_REQUIRED if gf else "fail"
            for r in risks:
                issues.append(Issue("celiac", r["why"], severity,
                                    ingredient=r["ingredient"], term=r["term"]))
            method = scan_steps(steps)
            for r in method:
                # Named by the step it is in: there is no ingredient row to point at.
                issues.append(Issue("celiac", r["why"], severity,
                                    ingredient=f"step {r['step'] + 1}", term=r["term"]))
            if not gf and not risks and not method:
                issues.append(Issue("celiac", NOT_MARKED_GF, "warn"))
            rows = sum(1 for i in ingredients if not blank(str(i.get("name") or "")))
            lines = sum(1 for s in steps if not blank(str(s.get("text") or "")))
            if gf and not rows and not lines:
                issues.append(Issue("celiac", NOTHING_TO_CHECK, "warn"))
            continue
        terms, cleared, reason = RULES[c]
        for ing in ingredients:
            name = str(ing.get("name") or "")
            key = normalise_name(name)
            if not key or any(has_term(key, t) for t in cleared):
                continue
            hit = next((t for t in terms if has_term(key, t)), None)
            if hit is not None:
                issues.append(Issue(c, reason, "fail", ingredient=name, term=hit))
    # Loudest wins: fail > swap > warn > ok.
    if any(i.severity == "fail" for i in issues):
        verdict = "fail"
    elif any(i.severity == SWAP_REQUIRED for i in issues):
        verdict = SWAP_REQUIRED
    elif issues:
        verdict = "warn"
    else:
        verdict = "ok"
    return {"verdict": verdict, "issues": [i.to_dict() for i in issues]}


def evaluate_for_diners(recipe: dict, diners: list[dict]) -> dict:
    """`evaluate` over the union of the diners' constraints, each issue naming the
    diners it concerns. Diners are `{name, constraints}`."""
    union: list[str] = []
    who: dict[str, list[str]] = {}
    for d in diners:
        for c in d.get("constraints") or []:
            if c in CONSTRAINTS:
                if c not in union:
                    union.append(c)
                who.setdefault(c, []).append(str(d.get("name") or ""))
    result = evaluate(recipe, union)
    for issue in result["issues"]:
        issue["diners"] = who.get(issue["constraint"], [])
    return result
