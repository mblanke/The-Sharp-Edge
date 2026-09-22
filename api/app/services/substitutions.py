"""The substitution engine: what to use instead, and for whom.

A small table answers the swaps a cook asks about mid-recipe — "no buttermilk", "out
of shallots", "make it dairy-free" — instantly and offline; the library and the model
handle the long tail. Every option carries the constraints it would break (`avoid`),
so `for_constraints` can hand a celiac or vegan diner only the swaps that are safe for
them. Equipment swaps live in a second table for "no Dutch oven".

Matching reuses the shopping merge key with whole-word terms, specific before general
("brown sugar" before "sugar"). Pure and fixture-pinned
(`shared/fixtures/substitutions.*.json`) with Swift and TypeScript ports
(CLAUDE.md §14): the iPad answers "what can I use instead" in local notebook mode.
"""

from __future__ import annotations

from .density import has_term
from .shopping import normalise_name


def _o(name: str, ratio: str, note: str = "", avoid: tuple[str, ...] = ()) -> dict:
    return {"name": name, "ratio": ratio, "note": note, "avoid": list(avoid)}


#: (term, options). Terms are in normalised form; order is specific-first.
TABLE: list[tuple[str, list[dict]]] = [
    ("brown sugar", [
        _o("white sugar + molasses", "1 cup + 1 tbsp", "per cup of brown sugar"),
        _o("coconut sugar", "1:1", "less moist"),
    ]),
    ("icing sugar", [_o("granulated sugar, blitzed", "1:1", "with 1 tsp cornstarch per cup")]),
    ("sugar", [
        _o("maple syrup", "¾ cup per cup", "reduce other liquid by 3 tbsp"),
        _o("honey", "¾ cup per cup", "reduce other liquid; browns faster", ("vegan",)),
        _o("coconut sugar", "1:1"),
    ]),
    ("buttermilk", [
        _o("milk + lemon juice", "1 cup + 1 tbsp", "rest 5 minutes", ("vegan", "dairy_free")),
        _o("plain yogurt, thinned", "1:1", "thin with milk", ("vegan", "dairy_free")),
        _o("kefir", "1:1", "", ("vegan", "dairy_free")),
        _o("oat milk + lemon juice", "1 cup + 1 tbsp", "rest 5 minutes"),
    ]),
    ("heavy cream", [
        _o("evaporated milk", "1:1", "will not whip", ("vegan", "dairy_free")),
        _o("milk + butter", "¾ cup + ¼ cup", "per cup; will not whip", ("vegan", "dairy_free")),
        _o("coconut cream", "1:1", "coconut flavour; whips when chilled"),
        _o("cashew cream", "1:1", "soak and blend", ("nut_free",)),
    ]),
    ("sour cream", [
        _o("Greek yogurt", "1:1", "", ("vegan", "dairy_free")),
        _o("crème fraîche", "1:1", "", ("vegan", "dairy_free")),
        _o("coconut yogurt", "1:1", "tangier"),
    ]),
    ("cream cheese", [
        _o("mascarpone", "1:1", "sweeter, softer", ("vegan", "dairy_free")),
        _o("strained Greek yogurt", "1:1", "for spreads and dips", ("vegan", "dairy_free")),
        _o("blended silken tofu", "1:1", "with a squeeze of lemon"),
    ]),
    ("cream", [
        _o("evaporated milk", "1:1", "", ("vegan", "dairy_free")),
        _o("coconut cream", "1:1", "coconut flavour"),
        _o("cashew cream", "1:1", "", ("nut_free",)),
    ]),
    ("peanut butter", [
        _o("almond butter", "1:1", "", ("nut_free",)),
        _o("sunflower seed butter", "1:1", "nut-free"),
        _o("tahini", "1:1", "more bitter"),
    ]),
    ("butter", [
        _o("ghee", "1:1", "for cooking; not for creaming", ("vegan", "dairy_free")),
        _o("olive oil", "¾ cup per cup", "for cooking and quick breads"),
        _o("coconut oil", "1:1", "solid when cold; use refined for no flavour"),
        _o("plant-based butter", "1:1"),
    ]),
    ("parmesan", [
        _o("pecorino romano", "1:1", "saltier", ("vegan", "dairy_free")),
        _o("grana padano", "1:1", "", ("vegan", "dairy_free")),
        _o("nutritional yeast", "½ the amount", "for a cheesy note"),
    ]),
    ("ricotta", [
        _o("cottage cheese, blended", "1:1", "", ("vegan", "dairy_free")),
        _o("tofu ricotta", "1:1", "crumbled firm tofu, lemon, salt"),
    ]),
    ("yogurt", [
        _o("sour cream", "1:1", "", ("vegan", "dairy_free")),
        _o("coconut yogurt", "1:1"),
        _o("soy yogurt", "1:1"),
    ]),
    ("milk", [
        _o("oat milk", "1:1", "creamiest plant milk"),
        _o("soy milk", "1:1", "best for baking"),
        _o("almond milk", "1:1", "thinner", ("nut_free",)),
    ]),
    ("egg", [
        _o("flax egg", "1 tbsp ground flax + 3 tbsp water", "per egg; binding only, rest 5 minutes"),
        _o("chia egg", "1 tbsp chia + 3 tbsp water", "per egg; binding only"),
        _o("applesauce", "¼ cup per egg", "baking; adds moisture"),
        _o("aquafaba", "3 tbsp per egg", "whips like whites"),
    ]),
    ("mayonnaise", [
        _o("Greek yogurt", "1:1", "tangier", ("vegan", "dairy_free")),
        _o("vegan mayonnaise", "1:1"),
        _o("mashed avocado", "1:1", "for sandwiches"),
    ]),
    ("bread flour", [
        _o("all-purpose flour", "1:1", "slightly less chew", ("celiac",)),
        _o("gluten-free bread flour blend", "1:1", "follow the blend's hydration"),
    ]),
    ("flour", [
        _o("gluten-free 1:1 flour blend", "1:1", "one with xanthan gum"),
        _o("oat flour", "1:1 by weight", "certified gluten-free; denser crumb"),
        _o("almond flour", "1:1 by weight", "moister; not for yeast breads", ("nut_free",)),
    ]),
    ("cornstarch", [
        _o("arrowroot", "1:1", "add at the end; not for dairy sauces"),
        _o("tapioca starch", "1:1", "glossy"),
        _o("all-purpose flour", "2:1", "cook out the raw taste", ("celiac",)),
    ]),
    ("baking powder", [
        _o("baking soda + cream of tartar", "¼ tsp + ½ tsp", "per tsp of baking powder; bake at once"),
    ]),
    ("panko", [
        _o("gluten-free breadcrumbs", "1:1"),
        _o("crushed gluten-free cornflakes", "1:1", "most brands carry barley malt"),
        _o("crushed rice crackers", "1:1"),
        _o("ground almonds", "1:1", "browns fast", ("nut_free",)),
    ]),
    ("breadcrumb", [
        _o("gluten-free breadcrumbs", "1:1"),
        _o("crushed gluten-free cornflakes", "1:1", "most brands carry barley malt"),
        _o("crushed rice crackers", "1:1"),
        _o("rolled oats, pulsed", "1:1", "certified gluten-free"),
    ]),
    ("soy sauce", [
        _o("tamari", "1:1", "gluten-free; check the label"),
        _o("coconut aminos", "1:1", "sweeter, less salt; soy-free"),
    ]),
    ("worcestershire", [
        _o("gluten-free Worcestershire", "1:1", "check the label; Lea & Perrins Canada is GF",
           ("vegetarian", "vegan")),
        _o("tamari + vinegar + pinch of sugar", "1:1", "no anchovy"),
    ]),
    ("hoisin", [_o("tamari + honey + rice vinegar", "2:1:1", "gluten-free", ("vegan",)),
                _o("tamari + maple syrup + rice vinegar", "2:1:1", "gluten-free, vegan")]),
    ("oyster sauce", [
        _o("gluten-free oyster sauce", "1:1", "check the label", ("vegetarian", "vegan", "shellfish_free")),
        _o("tamari + sugar", "1 tbsp + ½ tsp", "vegetarian"),
    ]),
    ("fish sauce", [
        _o("tamari + lime juice", "1:1", "vegetarian"),
        _o("anchovy paste, thinned", "½ tsp per tbsp", "", ("vegetarian", "vegan")),
    ]),
    ("mirin", [
        _o("rice vinegar + sugar", "1 tbsp + ½ tsp", "alcohol-free"),
        _o("sake + sugar", "1 tbsp + ½ tsp", "", ("alcohol_free",)),
    ]),
    ("white wine", [
        _o("chicken stock + white wine vinegar", "1 cup + 1 tbsp", "alcohol-free", ("vegetarian", "vegan")),
        _o("vegetable stock + white wine vinegar", "1 cup + 1 tbsp", "alcohol-free"),
        _o("verjus", "1:1", "alcohol-free"),
    ]),
    ("red wine", [
        _o("beef stock + red wine vinegar", "1 cup + 1 tbsp", "alcohol-free", ("vegetarian", "vegan")),
        _o("mushroom stock + red wine vinegar", "1 cup + 1 tbsp", "alcohol-free"),
        _o("pomegranate juice", "1:1", "sweeter"),
    ]),
    ("wine", [
        _o("stock + a splash of vinegar", "1 cup + 1 tbsp", "alcohol-free"),
        _o("verjus", "1:1", "alcohol-free"),
    ]),
    ("beer", [
        _o("gluten-free beer", "1:1", "", ("alcohol_free",)),
        _o("stock + sparkling water", "½ + ½", "alcohol-free; loses the malt note"),
    ]),
    ("honey", [
        _o("maple syrup", "1:1", "vegan"),
        _o("agave", "¾ per cup", "vegan; sweeter"),
    ]),
    ("shallot", [
        _o("onion + a little garlic", "½ small onion per shallot", "milder shallot note lost"),
        _o("red onion", "1:1", "sharper"),
    ]),
    ("onion", [
        _o("shallots", "2 per onion", "sweeter"),
        _o("leek, white part", "1:1", "milder"),
        _o("scallions", "4 per onion", "add late"),
    ]),
    ("garlic", [
        _o("garlic powder", "⅛ tsp per clove", "add with the liquids"),
        _o("shallot", "1 per 2 cloves", "milder"),
    ]),
    ("lemon juice", [
        _o("lime juice", "1:1"),
        _o("white wine vinegar", "½ the amount", "sharper"),
    ]),
    ("lime juice", [_o("lemon juice", "1:1")]),
    ("tomato paste", [
        _o("tomato sauce, reduced", "3:1", "simmer down"),
        _o("ketchup", "1:1", "sweeter"),
    ]),
    ("chicken stock", [
        _o("vegetable stock", "1:1", "vegetarian"),
        _o("water + gluten-free bouillon", "1 cup + 1 tsp", "most cubes hide wheat — check the label"),
    ]),
    ("beef stock", [
        _o("mushroom stock", "1:1", "vegetarian; deep"),
        _o("vegetable stock", "1:1", "lighter"),
    ]),
    ("bacon", [
        _o("turkey bacon", "1:1", "pork-free", ("vegetarian", "vegan")),
        _o("smoked tempeh", "1:1", "vegan"),
        _o("smoked paprika", "½ tsp per rasher", "for the smoke only"),
    ]),
    ("pasta", [
        _o("gluten-free pasta", "1:1", "cook a minute less"),
        _o("rice noodles", "1:1", "gluten-free"),
        _o("zucchini noodles", "1:1", "do not boil"),
    ]),
    ("couscous", [
        _o("quinoa", "1:1", "gluten-free"),
        _o("millet", "1:1", "gluten-free"),
        _o("rice", "1:1"),
    ]),
    ("almond", [
        _o("sunflower seeds", "1:1", "nut-free"),
        _o("pumpkin seeds", "1:1", "nut-free"),
    ]),
    ("shrimp", [
        _o("scallops", "1:1", "", ("vegetarian", "vegan", "shellfish_free")),
        _o("firm white fish, cubed", "1:1", "", ("vegetarian", "vegan")),
        _o("firm tofu, cubed", "1:1", "press first"),
    ]),
]

#: Equipment swaps: term → options with a note.
EQUIPMENT_TABLE: list[tuple[str, list[dict]]] = [
    ("dutch oven", [_o("heavy lidded pot", "", "add 15–20 minutes for a braise"),
                    _o("deep skillet + foil lid", "", "watch the liquid")]),
    ("stand mixer", [_o("hand mixer", "", "double the beating time"),
                     _o("wooden spoon and patience", "", "for doughs, knead by hand")]),
    ("food processor", [_o("blender", "", "in batches; do not over-process"),
                        _o("sharp knife", "", "finely chop by hand")]),
    ("mandoline", [_o("sharp knife", "", "slice as thinly and evenly as you can"),
                   _o("vegetable peeler", "", "for ribbons")]),
    ("springform", [_o("round cake tin, lined", "", "line with a parchment sling to lift out")]),
    ("cast iron", [_o("heavy stainless skillet", "", "preheat well")]),
    ("sous vide", [_o("oven at the lowest setting", "", "in a sealed bag in a water bath; less precise")]),
    ("thermometer", [_o("the touch test", "", "or cut and look; err on the side of longer")]),
    ("pizza stone", [_o("inverted baking sheet", "", "preheat 30 minutes")]),
    ("wok", [_o("large skillet", "", "cook in smaller batches to keep the heat")]),
    ("grill", [_o("grill pan", "", "or the broiler, close to the element")]),
]


def lookup(name: str) -> dict | None:
    """`{term, options}` for the first table term found in the ingredient name."""
    key = normalise_name(name)
    if not key:
        return None
    for term, options in TABLE:
        if has_term(key, term):
            return {"term": term, "options": [dict(o) for o in options]}
    return None


def for_constraints(name: str, constraints: list[str]) -> dict | None:
    """`lookup` keeping only the options safe for every constraint given."""
    found = lookup(name)
    if found is None:
        return None
    wanted = set(constraints)
    found["options"] = [o for o in found["options"] if not (set(o["avoid"]) & wanted)]
    return found


def equipment_lookup(name: str) -> dict | None:
    key = normalise_name(name)
    if not key:
        return None
    for term, options in EQUIPMENT_TABLE:
        if has_term(key, term):
            return {"term": term, "options": [dict(o) for o in options]}
    return None
