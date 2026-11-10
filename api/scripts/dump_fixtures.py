#!/usr/bin/env python3
"""Generate the cross-language parity fixtures in shared/fixtures/.

The Sharp Edge runs the same kitchen arithmetic in three languages: Python on the
server, Swift on the iPad, TypeScript on the web. Until now the rule was a comment
("the server is canonical", CLAUDE.md §8) and it did not hold — the iOS gluten-watch
list drifted to 14 terms against the server's 23, and AISLE_ORDER exists in four
hand-copied places.

Local notebook mode makes that dangerous rather than untidy: with no server in the
loop, the Swift copy *is* the answer a cook acts on, and GF is load-bearing (§1).

So: **inputs are hand-curated here, expectations are generated from the live Python.**
That asymmetry is the point. Hand-typed expectations only pin what someone remembered
to type; generated ones mean changing shopping.py and regenerating turns the Swift
suite red on the exact case that changed.

    python api/scripts/dump_fixtures.py           # rewrite shared/fixtures/
    python api/scripts/dump_fixtures.py --check   # fail if stale (used by CI)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.aisles import aisle_rank, classify_aisle  # noqa: E402
from app.services.ingredients import (  # noqa: E402
    match_category,
    normalise_spoken,
    parse_ingredient,
    slugify,
    split_run_on,
    strip_diacritics,
)
from app.services.menu_structure import (  # noqa: E402
    default_structure,
    portion_factor,
    portion_for,
    quantify,
    slots_from,
    validate,
)
from app.services.constraints import evaluate as evaluate_constraints  # noqa: E402
from app.services.density import bakers_percent, grams_display, pan_factor, to_grams  # noqa: E402
from app.services.equipment import (  # noqa: E402
    cross_contamination,
    missing_equipment,
    recipe_volume_ml,
    scale_ceiling,
)
from app.services.gf_audit import IGNORABLE, is_separator, scan_ingredients, scanned  # noqa: E402
from app.services.knives import status as knife_status, steel_family  # noqa: E402
from app.services.orchestrate import current_entry, orchestrate  # noqa: E402
from app.services.menu_grammar import check as check_menu  # noqa: E402
from app.services.menu_grammar import classify, servings_for  # noqa: E402
from app.services.passage_import import parse_passage  # noqa: E402
from app.services.pantry import missing_ingredients, rank_recipes  # noqa: E402
from app.services.scaling import convert_amount, convert_display, format_amount  # noqa: E402
from app.services.season import in_season, score as season_score, whats_good  # noqa: E402
from app.services.shopping import ShoppingLine, as_text, merge_lines, normalise_name  # noqa: E402
from app.services.substitutions import equipment_lookup, for_constraints, lookup as sub_lookup  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[2] / "shared" / "fixtures"


# --------------------------------------------------------------- curated inputs

# Every boundary in CLAUDE.md §8: the metric integer rule, the ≥200 round-to-5 rule,
# the nine kitchen fractions, and the em dash for "to taste".
FORMAT_AMOUNT_INPUTS = [
    ("zero-is-an-em-dash", 0, ""),
    ("zero-with-a-unit-is-still-an-em-dash", 0, "g"),
    ("grams-are-integers", 12.4, "g"),
    ("grams-round-half-up", 12.5, "g"),
    ("ml-are-integers", 7.6, "ml"),
    ("metric-just-below-the-rounding-boundary", 199, "g"),
    ("metric-at-the-rounding-boundary", 200, "g"),
    ("metric-above-the-boundary-rounds-to-5", 203, "g"),
    ("metric-above-the-boundary-rounds-down", 202, "g"),
    ("metric-large", 953.592, "g"),
    ("ml-above-the-boundary", 237, "ml"),
    ("eighth", 0.125, "cup"),
    ("quarter", 0.25, "cup"),
    ("third", 1 / 3, "cup"),
    ("three-eighths", 0.375, "cup"),
    ("half", 0.5, "tbsp"),
    ("five-eighths", 0.625, "cup"),
    ("two-thirds", 2 / 3, "cup"),
    ("three-quarters", 0.75, "cup"),
    ("seven-eighths", 0.875, "cup"),
    ("whole-number-keeps-no-fraction", 2, "cup"),
    ("mixed-number", 1.125, "cup"),
    ("mixed-number-two-and-a-half", 2.5, "tsp"),
    ("countable-has-no-unit", 3, ""),
    ("countable-fraction", 1.5, ""),
    ("nearest-fraction-rounds", 0.24, "cup"),
    ("nearest-fraction-rounds-up", 0.76, "cup"),
    ("tiny-amount-does-not-vanish", 0.05, "tsp"),
    ("lb-uses-fractions-not-decimals", 2.25, "lb"),
    ("oz-uses-fractions", 1.75, "oz"),
    # There is no such thing as minus a cup of flour. Before the bound on
    # `schemas.amount.Amount` one could be stored, and it rendered as garbage.
    ("negative-is-not-a-quantity", -1, "cup"),
    ("negative-metric-is-not-a-quantity", -250, "g"),
]

#: NaN and ±Infinity cannot be written as JSON numbers — Python would emit bare
#: `NaN`, which `JSON.parse` and `JSONSerialization` both reject — so the value
#: travels as a token each port maps to its own constant. These are the inputs
#: that made the three languages disagree in three different ways: Python raised
#: (500, and one bad row hid every recipe in both exports), Swift trapped on
#: `Int(Double.nan)`, and TypeScript rendered `"0"` for a NaN cup — a plausible
#: quantity, which is the only one of the three a cook could act on.
FORMAT_AMOUNT_NONFINITE_INPUTS = [
    ("nan-grams", "nan", "g"),
    ("nan-cup", "nan", "cup"),
    ("nan-countable", "nan", ""),
    ("infinity-grams", "inf", "g"),
    ("infinity-cup", "inf", "cup"),
    ("negative-infinity-cup", "-inf", "cup"),
]

NONFINITE = {"nan": float("nan"), "inf": float("inf"), "-inf": float("-inf")}

# The merge key. "You buy beef chuck; how it gets cut is not a separate item."
NORMALISE_NAME_INPUTS = [
    ("preparation-after-a-comma-is-dropped", "beef chuck, cut into 1-inch cubes"),
    ("case-is-folded", "Sweet Hungarian Paprika"),
    ("parentheticals-are-dropped", "sweet Hungarian paprika (certified GF)"),
    ("accents-are-folded", "jalapeño"),
    ("accents-in-french", "crème fraîche"),
    ("plural-is-stripped", "yellow onions"),
    ("singular-is-left-alone", "yellow onion"),
    ("asparagus-is-not-a-plural", "asparagus"),
    ("molasses-is-not-a-plural", "molasses"),
    ("swiss-chard-is-not-a-plural", "Swiss chard"),
    ("couscous-is-not-a-plural", "couscous"),
    ("hummus-is-not-a-plural", "hummus"),
    ("capers-stay-capers", "capers"),
    ("oats-stay-oats", "oats"),
    ("four-letters-is-long-enough-to-depluralise", "figs"),
    ("three-letter-words-keep-their-s", "gas"),
    ("double-s-is-kept", "watercress"),
    ("us-ending-is-kept", "citrus"),
    ("is-ending-is-kept", "orzo is"),
    ("punctuation-is-stripped", "all-purpose flour"),
    ("digits-survive", "00 flour"),
    ("whitespace-is-collapsed", "  olive    oil  "),
    ("empty-string", ""),
    ("comma-first", ", diced"),
    ("romanian-diacritics", "vișinată"),
    ("german-sharp-s", "Weißwein"),
]

CHECK_GLUTEN_INPUTS = [
    ("paprika-hides-gluten", "sweet Hungarian paprika (certified GF)"),
    ("broth-hides-gluten", "beef broth"),
    ("stock-hides-gluten", "chicken stock"),
    ("bouillon-hides-gluten", "chicken bouillon"),
    ("tomato-paste-hides-gluten", "tomato paste"),
    ("soy-sauce-hides-gluten", "soy sauce"),
    ("tamari-hides-gluten", "GF tamari"),
    ("worcestershire-hides-gluten", "Worcestershire sauce"),
    ("hoisin-hides-gluten", "hoisin sauce"),
    ("oyster-sauce-hides-gluten", "oyster sauce"),
    ("miso-hides-gluten", "white miso"),
    ("malt-hides-gluten", "malt vinegar"),
    ("vinegar-hides-gluten", "red wine vinegar"),
    ("mustard-hides-gluten", "Dijon mustard"),
    ("curry-powder-hides-gluten", "curry powder"),
    ("spice-blend-hides-gluten", "cajun spice blend"),
    ("seasoning-hides-gluten", "italian seasoning"),
    ("gravy-hides-gluten", "gravy granules"),
    ("sausage-hides-gluten", "italian sausage"),
    ("bacon-hides-gluten", "smoked bacon"),
    ("imitation-crab-hides-gluten", "imitation crab"),
    ("surimi-hides-gluten", "surimi sticks"),
    ("oats-hide-gluten", "rolled oats"),
    ("onions-are-safe", "yellow onions"),
    ("carrots-are-safe", "carrots"),
    ("heavy-cream-is-safe", "heavy cream"),
    ("butter-is-safe", "unsalted butter"),
    ("garlic-is-safe", "garlic cloves"),
    # The shopping list used to be a separate 23-term list that knew none of these, so
    # "panko" went on the list with no flag — in the one place a cook is holding the
    # package and can read the label. The recipe rules are the floor now.
    ("panko-flags-in-the-shop-too", "panko breadcrumbs"),
    ("flour-flags-in-the-shop-too", "all-purpose flour"),
    ("barley-flags-in-the-shop-too", "pearl barley"),
    ("beer-flags-in-the-shop-too", "lager"),
    ("couscous-flags-in-the-shop-too", "couscous"),
    ("seitan-flags-in-the-shop-too", "seitan"),
    ("shoyu-flags-in-the-shop-too", "shoyu"),
    # An invisible beside a space left two, and a two-word term stopped matching.
    ("an-invisible-inside-soy-sauce-does-not-hide-it", "soy\u200b sauce"),
    # The gf-reference card's "Bottled sauces" line; neither was in any list.
    ("bbq-sauce-is-a-bottled-sauce", "BBQ sauce"),
    ("coleslaw-dressing-is-a-bottled-sauce", "coleslaw dressing"),
    ("a-hyphen-does-not-hide-it-in-the-shop-either", "soy-sauce"),
]

CLASSIFY_AISLE_INPUTS = [
    ("beef-chuck", "beef chuck, cut into 1-inch cubes"),
    ("ground-pork", "ground pork"),
    ("salmon-fillets", "salmon fillets, 170–200 g each"),
    ("yellow-onions", "yellow onions, diced"),
    ("garlic-cloves-are-produce-not-the-spice", "garlic cloves, minced"),
    ("garlic-powder-is-a-spice", "garlic powder"),
    ("ground-cloves-are-a-spice", "ground cloves"),
    ("nutmeg-is-not-a-nut", "freshly grated nutmeg"),
    ("coconut-milk-is-not-a-nut", "coconut milk"),
    ("butternut-is-not-a-nut", "butternut squash"),
    ("walnuts-are-pantry", "chopped walnuts"),
    ("fresh-ginger-is-produce", "fresh ginger, grated"),
    ("ground-ginger-is-a-spice", "ground ginger"),
    ("green-onions-are-produce", "green onions, sliced"),
    ("jalapeno-minced-is-not-mince", "jalapeño, seeded and minced"),
    ("potatoes", "Yukon Gold potatoes, cubed"),
    ("bell-peppers", "red bell peppers, diced"),
    ("cucumber", "English cucumber, grated and squeezed dry"),
    ("limes", "limes, juiced"),
    ("lime-zested", "lime, zested"),
    ("heavy-cream", "heavy cream"),
    ("feta", "block feta in brine, cubed or crumbled"),
    ("egg", "1 large egg"),
    ("whole-milk-is-dairy", "whole milk"),
    ("baguette", "baguette, sliced"),
    ("croutons", "brioche croutons"),
    ("paprika", "sweet Hungarian paprika (certified GF)"),
    ("caraway", "caraway seeds, crushed"),
    ("bay-leaves", "bay leaves"),
    ("salt-and-pepper", "flaky salt and black pepper"),
    ("beef-broth", "beef broth (certified GF)"),
    ("tomato-paste", "tomato paste"),
    ("canned-tomatoes-are-pantry", "canned diced tomatoes"),
    ("fresh-tomatoes-are-produce", "tomatoes, diced"),
    ("tamari", "GF tamari"),
    ("vinegar", "red wine vinegar"),
    ("flour", "all-purpose flour"),
    ("brown-sugar", "brown sugar, packed"),
    ("frozen-peas", "frozen peas"),
    ("accents-do-not-matter", "Crème fraîche"),
    ("shouting-does-not-matter", "CREME FRAICHE"),
    ("gruyere", "Gruyère cheese"),
    ("unknown-is-not-guessed-at", "Pre-Hy"),
    ("another-unknown", "Ultra-Tex"),
    ("empty-is-other", ""),
    ("head-says-nothing-falls-back", "tin of San Marzano tomatoes, drained"),
]

# (id, [(name, amount, unit, recipe)]) — the whole point of the list is that a second
# recipe ADDS to a line rather than replacing it.
MERGE_INPUTS: list[tuple[str, list[tuple[str, float, str, str]]]] = [
    ("same-ingredient-and-unit-adds", [
        ("sweet Hungarian paprika", 3, "tbsp", "goulash"),
        ("sweet Hungarian paprika", 2, "tbsp", "rub"),
    ]),
    ("preparation-is-ignored-when-matching", [
        ("beef chuck, cut into 1-inch cubes", 2, "lb", "goulash"),
        ("beef chuck, trimmed", 1, "lb", "stew"),
    ]),
    ("singular-and-plural-merge", [
        ("yellow onions, diced", 3, "", "goulash"),
        ("yellow onion", 2, "", "soup"),
    ]),
    ("volume-units-convert-and-add", [
        ("olive oil", 1, "cup", "a"), ("olive oil", 2, "tbsp", "b"),
    ]),
    ("smaller-unit-wins-when-it-is-the-larger-amount", [
        ("olive oil", 3, "tbsp", "a"), ("olive oil", 1, "tsp", "b"),
    ]),
    ("weight-units-convert-and-add", [
        ("butter", 500, "g", "a"), ("butter", 1, "lb", "b"),
    ]),
    ("same-unit-addition-is-exact", [
        ("beef chuck", 2, "lb", "a"), ("beef chuck", 1, "lb", "b"),
    ]),
    ("volume-and-weight-never-combine", [
        ("stock", 2, "cup", "a"), ("stock", 400, "g", "b"),
    ]),
    ("countables-add", [("limes", 2, "", "a"), ("limes", 3, "", "b")]),
    ("to-taste-items-do-not-gain-a-quantity", [
        ("salt", 0, "", "a"), ("salt", 0, "", "b"),
    ]),
    ("a-measured-item-absorbs-a-to-taste-one", [
        ("black pepper", 1, "tsp", "goulash"), ("black pepper", 0, "", "salad"),
    ]),
    ("absorption-works-in-either-order", [
        ("black pepper", 0, "", "salad"), ("black pepper", 1, "tsp", "goulash"),
    ]),
    ("order-of-first-appearance-is-kept", [
        ("onions", 1, "", "a"), ("garlic", 2, "", "b"), ("onions", 1, "", "c"),
    ]),
    ("three-recipes-accumulate", [
        ("olive oil", 2, "tbsp", "a"), ("olive oil", 2, "tbsp", "b"),
        ("olive oil", 2, "tbsp", "c"),
    ]),
    ("a-duplicate-recipe-is-not-listed-twice", [
        ("olive oil", 1, "tbsp", "a"), ("olive oil", 1, "tbsp", "a"),
    ]),
    ("gluten-flag-survives-merging", [
        ("beef broth", 2, "cup", "a"), ("beef broth", 1, "cup", "b"),
    ]),
    ("a-realistic-two-recipe-shop", [
        ("yellow onions, diced", 3, "", "goulash"),
        ("garlic cloves, minced", 4, "", "goulash"),
        ("beef chuck, cut into 1-inch cubes", 2, "lb", "goulash"),
        ("sweet Hungarian paprika", 3, "tbsp", "goulash"),
        ("beef broth", 3, "cup", "goulash"),
        ("salt", 0, "", "goulash"),
        ("red onion, finely diced", 0.25, "", "salsa"),
        ("jalapeño, seeded and minced", 1, "", "salsa"),
        ("limes", 2, "", "salsa"),
        ("salt", 0, "", "salsa"),
    ]),
    # The merge keeps the first line's name, so a flag that lived after the comma of
    # the second line was lost with the name — and kept in the other order.
    ("gluten-after-the-comma-survives-merging", [
        ("beef chuck, cubed", 500, "g", "a"), ("beef chuck, dredged in flour", 500, "g", "b"),
    ]),
    ("gluten-after-the-comma-survives-merging-in-either-order", [
        ("beef chuck, dredged in flour", 500, "g", "b"), ("beef chuck, cubed", 500, "g", "a"),
    ]),
]


# ------------------------------------------------------- ingredient parsing

# (id, line, lang, spoken). The printed-text cases are byte-pinned by the seed
# importer; the spoken ones are the dictation path across all four languages.
PARSE_INPUTS = [
    # --- printed text (en). These must not move: recipes-master.md imports through them.
    ("printed-weight-with-preparation", "2 lb beef chuck, cut into 1-inch cubes", "en", False),
    ("printed-mixed-fraction", "1 1/2 cups all-purpose flour", "en", False),
    ("printed-vulgar-fraction", "¾ cup heavy cream", "en", False),
    ("printed-metric-is-converted", "1 kg tomatoes", "en", False),
    ("printed-litres-become-ml", "1.5 l stock", "en", False),
    ("printed-countable-has-no-unit", "3 yellow onions, diced", "en", False),
    ("printed-range-averages", "2–3 cloves garlic, minced", "en", False),
    ("printed-range-with-units-both-sides", "700 g–1 kg beef", "en", False),
    ("printed-juice-of", "Juice of 2 limes", "en", False),
    ("printed-zest-of", "Zest of 1 lemon", "en", False),
    ("printed-a-non-unit-word-stays-in-the-name", "1 can diced tomatoes", "en", False),
    ("printed-approx-marker", "~500 g potatoes", "en", False),
    ("printed-no-quantity-at-all", "flaky salt and black pepper", "en", False),
    ("printed-leading-dash-is-stripped", "- 2 tbsp olive oil", "en", False),

    # --- spoken English
    ("spoken-en-number-word", "two pounds beef chuck", "en", True),
    ("spoken-en-and-a-quarter", "two and a quarter cups flour", "en", True),
    ("spoken-en-and-a-half", "three and a half teaspoons salt", "en", True),
    ("spoken-en-half-a", "half a cup of cream", "en", True),
    ("spoken-en-a-third-of-a", "a third of a cup sugar", "en", True),
    ("spoken-en-pinch-is-to-taste", "a pinch of saffron", "en", True),
    ("spoken-en-to-taste-is-zero", "black pepper to taste", "en", True),
    ("spoken-en-connector-of-is-dropped", "200 grams of flour", "en", True),
    ("spoken-en-approx", "about 500 grams potatoes", "en", True),
    ("spoken-en-an-is-one", "an onion, diced", "en", True),
    # The fraction may follow the unit as well as precede it. This word order used to
    # strand "and a half" in the ingredient name with the amount short by up to 0.75.
    ("spoken-en-fraction-after-the-unit", "a cup and a half of cream", "en", True),
    ("spoken-en-fraction-after-a-plural-unit", "two cups and a half of flour", "en", True),
    # Each suffix carries its own value; these all used to add 0.5.
    ("spoken-en-digit-and-a-quarter", "2 and a quarter cups flour", "en", True),
    ("spoken-en-digit-and-three-quarters", "2 and three quarters cups flour", "en", True),
    ("spoken-en-digit-and-a-third", "2 and a third cups flour", "en", True),
    ("spoken-en-digit-and-a-half", "2 and a half cups flour", "en", True),

    # --- spoken French
    ("spoken-fr-grams-with-partitive", "200 grammes de farine", "fr", True),
    ("spoken-fr-livre-is-500g", "une livre de beurre", "fr", True),
    ("spoken-fr-tablespoon-phrase", "deux cuillères à soupe d'huile", "fr", True),
    ("spoken-fr-teaspoon-phrase", "une cuillère à café de sel", "fr", True),
    ("spoken-fr-decimal-comma", "1,5 kg de tomates", "fr", True),
    ("spoken-fr-et-demi", "deux et demi tasses de lait", "fr", True),
    ("spoken-fr-pincee-is-zero", "une pincée de sel", "fr", True),
    ("spoken-fr-au-gout-is-zero", "poivre au goût", "fr", True),
    ("spoken-fr-no-accents-still-matches", "deux cuilleres a soupe d'huile", "fr", True),

    # --- spoken German
    ("spoken-de-compound-number", "zweieinhalb Esslöffel Paprikapulver", "de", True),
    ("spoken-de-pfund-is-500g", "ein Pfund Butter", "de", True),
    ("spoken-de-teaspoon", "zwei Teelöffel Salz", "de", True),
    ("spoken-de-prise-is-zero", "eine Prise Muskat", "de", True),
    ("spoken-de-nach-geschmack-is-zero", "Pfeffer nach Geschmack", "de", True),
    ("spoken-de-decimal-comma", "1,5 kg Kartoffeln", "de", True),
    ("spoken-de-anderthalb", "anderthalb Tassen Mehl", "de", True),

    # --- spoken Romanian (the language the old [A-Za-zÀ-ÿ] class broke entirely)
    ("spoken-ro-tablespoons", "două linguri de ulei", "ro", True),
    ("spoken-ro-teaspoon", "o linguriță de sare", "ro", True),
    ("spoken-ro-grams", "500 grame de făină", "ro", True),
    ("spoken-ro-cup-and-a-half", "o cană și jumătate de lapte", "ro", True),
    ("spoken-ro-praf-is-zero", "un praf de sare", "ro", True),
    ("spoken-ro-dupa-gust-is-zero", "piper după gust", "ro", True),
    ("spoken-ro-cedilla-spelling-still-matches", "două linguriţe de zahăr", "ro", True),
    # Centilitres and decilitres: written on European pages, said in dictation.
    ("fr-centilitres", "50 cl de lait", "fr", False),
    ("de-decilitres", "2 dl Sahne", "de", False),
    ("de-decilitres-spoken", "zwei Deziliter Sahne", "de", True),
    ("en-deciliters-spoken", "three deciliters of stock", "en", True),
    ("en-decilitres", "3 dl stock", "en", False),
    # Written unit abbreviations off European cards.
    ("fr-cuillere-a-soupe-abbrev", "2 c. à s. de beurre", "fr", False),
    # the shorthand rule must not reach into a word that merely starts "cas"/"cac"
    ("printed-casings-keep-their-a", "450 g mild Italian sausage, casings removed", "en", False),
    ("printed-cashews-keep-their-a", "100 g cashews", "en", False),
    ("printed-cacao-keeps-its-a", "30 g cacao nibs", "en", False),
    ("fr-c-a-s-without-dots", "2 c a s farine", "fr", False),
    ("fr-cuillere-a-cafe-abbrev", "1 c. à c. de sel", "fr", False),
    ("de-esslöffel-abbrev", "2 EL Essig", "de", False),
    ("de-teelöffel-abbrev", "1 TL Salz", "de", False),
]

# --- pasted recipe text → draft (passage_import.parse_passage) -----------------
# The iPad structures pasted text itself in a device-hosted notebook, so the line
# classifier is a port like any other and these are its specification.

_PASSAGE_CHAT = """
Harvest Baked Rigatoni
A fall baked pasta with beef and Italian sausage. Fills a 23×33 cm dish.

INGREDIENTS
• 500 grams rigatoni
• 4 tablespoons olive oil (divided)
• 2.5 teaspoons kosher salt (divided)
• 450 grams mild Italian sausage, casings removed
• 1 large onion, diced
• 2 crushed tomatoes (796 ml cans)
• 0.3 teaspoons ground nutmeg
• 50 grams panko breadcrumbs

STEPS
1. Brown the meats: In a large Dutch oven over high heat, brown the sausage, breaking it up.
2. Build the sauce: Stir in the garlic for 2 minutes. Add the tomatoes; simmer partly covered. (15 minutes)
3. Par-cook the pasta: Cook the rigatoni 3 minutes short of the package time. Drain. (8 minutes)
4. Bake covered until bubbling. (about 1 hour)

NOTES
Seasoning: sausage brands vary, so taste the sauce before you add salt.

Leftovers: keeps 4 days in the fridge.
"""

_PASSAGE_BOOK = """
Onion Soup
Makes 1 gal/3.84 L

5 lb/2.27 kg thinly sliced onions
2 oz/57 g clarified or whole butter
4 fl oz/120 mL Calvados or sherry
1 Standard Sachet d'Epices
Salt, as needed
Ground black pepper, to taste

1. In a large sauce pot, caramelize the onions in the butter over medium-high heat, until browned, 25 to 30 minutes.
2. Deglaze the pan with the Calvados and reduce until syrupy.
3) Add the stock and simmer until the onions are tender, 1 hour.

NOTE: If sherry is used, add it at the end of cooking time.
"""

_PASSAGE_SECTIONS = """
Braised Short Ribs
Serves 6

2 lb short ribs
1 tbsp olive oil
FOR THE CHEF'S GLAZE:
1/2 cup red wine
2 tbsp honey
GARNISH
1 bunch parsley

Sear the ribs on all sides.
Step 2: Simmer the glaze for 90 seconds, then pour it over.
"""

PASSAGE_INPUTS = [
    ("chat-shaped-bullets-headers-trailing-times", _PASSAGE_CHAT, ""),
    ("cookbook-page-twins-yield-to-taste-note", _PASSAGE_BOOK, ""),
    ("sections-inside-the-ingredient-list", _PASSAGE_SECTIONS, ""),
    ("method-and-directions-headers",
     "Pancakes\nIngredients:\n- 2 eggs\n- 1 cup flour\n- 250 ml milk\nMethod:\nWhisk everything together\nFry in butter for 3 mins a side\nTips:\nRest the batter", ""),
    ("fractions-survive-the-twin-stripper",
     "Test\nMakes 4 servings\n1/2 cup heavy cream\n1 lb/450 g flour\nStir together until combined.", ""),
    ("no-title-takes-the-fallback",
     "2 eggs\n1 cup flour\nMix well. Fry until golden.", "Passage from a note"),
    ("no-title-no-fallback-is-untitled", "2 eggs\n1 cup flour\nMix well.", ""),
    ("prose-only-finds-nothing",
     "Caramelizing onions takes patience. The sugars need time, and a wide pan helps.", ""),
    ("dashes-as-bullets-and-crlf",
     "Vinaigrette\r\n– 3 tbsp olive oil\r\n— 1 tbsp vinegar\r\n* 1 tsp mustard\r\nShake it all in a jar.", ""),
    ("yield-line-without-a-noun", "Stock\nYield: 8\n2 kg bones\n1 onion\nSimmer for 4 hours.", ""),
    ("nbsp-and-doubled-spaces",
     "Rice\n2 cups   rice\n500 ml  water\nCook covered. (18 min)", ""),
]

NORMALISE_SPOKEN_INPUTS = [
    ("en-number-word-and-unit", "two tablespoons olive oil", "en"),
    ("en-and-a-half", "two and a half cups flour", "en"),
    ("en-of-is-dropped-after-a-unit", "200 grams of flour", "en"),
    ("fr-grams-partitive", "200 grammes de farine", "fr"),
    ("fr-elided-partitive", "deux cuillères à soupe d'huile", "fr"),
    ("fr-decimal-comma", "1,5 kg de tomates", "fr"),
    ("fr-livre", "une livre de beurre", "fr"),
    ("de-compound", "zweieinhalb Esslöffel Paprikapulver", "de"),
    ("de-pfund", "ein Pfund Butter", "de"),
    ("ro-linguri", "două linguri de ulei", "ro"),
    ("ro-cana-si-jumatate", "o cană și jumătate de lapte", "ro"),
    ("en-fraction-after-the-unit", "a cup and a half of cream", "en"),
    ("fr-fraction-after-the-unit", "une tasse et demie de lait", "fr"),
    ("ro-fraction-after-the-unit", "două linguri și jumătate de ulei", "ro"),
    ("vulgar-fraction-after-a-digit", "1½ cups flour", "en"),
    ("bare-vulgar-fraction", "¾ cup cream", "en"),
]

# The bug this fixes, in the reporter's words: "I dictated the entire recipe and it
# added it as one ingredient."
SPLIT_RUN_ON_INPUTS = [
    ("a-dictated-run-of-three", "two pounds beef chuck three onions four cloves of garlic", "en"),
    ("digits-run", "2 lb beef chuck 3 onions 4 cloves garlic", "en"),
    ("mixed-fraction-stays-whole", "1 1/2 cups flour 1 tsp salt", "en"),
    ("range-stays-whole", "2 to 3 cloves garlic 1 onion diced", "en"),
    ("hyphenated-measurement-stays-whole", "2 lb beef chuck cut into 1-inch cubes", "en"),
    ("cm-measurement-stays-whole", "1 kg potatoes cut into 2 cm dice", "en"),
    ("single-ingredient-is-not-split", "2 lb beef chuck, cubed", "en"),
    ("empty-line", "", "en"),
    ("no-quantities-at-all", "salt and pepper to taste", "en"),
    ("french-run", "deux cuillères à soupe d'huile trois oignons", "fr"),
    ("german-run", "zwei Esslöffel Öl drei Zwiebeln", "de"),
    ("romanian-run", "două linguri de ulei trei cepe", "ro"),
    ("real-cookie-dictation",
     "two and a quarter cups flour one teaspoon baking soda one teaspoon salt "
     "one cup butter three quarters cup sugar two eggs two cups chocolate chips", "en"),
]

SLUGIFY_INPUTS = [
    ("plain-title", "Mango Salsa"),
    ("romanian-diacritics", "Vișinată"),
    ("parenthetical-year", "Family Spaghetti Sauce (2009)"),
    ("ampersand", "Salt & Pepper Rub"),
    ("already-a-slug", "mango-salsa"),
    ("leading-and-trailing-junk", "  ...Goulash!  "),
    ("collapses-runs-of-separators", "Beef   ---   Stew"),
    ("french-accents", "Crème Brûlée"),
    ("german-sharp-s", "Weißwein Sauce"),
    ("apostrophe", "Grandma's Pancakes"),
]

MATCH_CATEGORY_INPUTS = [
    ("exact-english", "Marinades", "en"),
    ("english-loose-salsa", "salsa", "en"),
    ("english-loose-dessert", "dessert", "en"),
    ("french-sauces", "sauces", "fr"),
    ("french-plat-principal-is-a-main", "plat principal", "fr"),
    ("french-entree-is-a-starter-not-a-main", "entrée", "fr"),
    ("german-hauptgerichte", "Hauptgerichte", "de"),
    ("german-nachspeisen", "Nachspeisen", "de"),
    ("romanian-supe", "supe", "ro"),
    ("romanian-garnituri", "garnituri", "ro"),
    ("unknown-returns-nothing", "wibble", "en"),
    ("empty-returns-nothing", "", "en"),
    ("trailing-punctuation-is-ignored", "Salads.", "en"),
]

STRIP_DIACRITICS_INPUTS = [
    # Thai vowel signs and enclosing marks have combining class zero, so Python kept
    # them where both clients' `\p{M}` stripped them: "soy saัuce" flagged in the
    # browser and on the iPad and not on the server.
    ("a-mark-with-no-combining-class-is-still-a-mark", "soy sa\u0e31uce"),
    ("an-enclosing-keycap-is-a-mark", "bar\u20e3ley"),
    ("romanian-comma-below", "Vișinată"),
    ("romanian-cedilla-legacy", "Vişinată"),
    ("french-accents", "Crème Brûlée"),
    ("german-sharp-s-becomes-ss", "Weißwein"),
    ("german-capital-sharp-s", "STRAẞE"),
    ("t-comma-below", "Constanța"),
    ("plain-ascii-is-unchanged", "beef chuck"),
]


# ---------------------------------------------------------------- generation

# The structure of a menu before any dish is chosen (menu_structure.py). The iPad lays
# a service out in local notebook mode, so the Swift copy is the one a host acts on.
DEFAULT_STRUCTURE_INPUTS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 16]

PORTION_INPUTS = [
    ("amuse-is-a-bite", "amuse", 3),
    ("intermezzo-is-a-bite", "intermezzo", 9),
    ("mignardises-are-a-bite", "mignardises", 10),
    ("soup-at-three-is-a-bowl", "soup", 3),
    ("soup-at-four-is-still-a-bowl", "soup", 4),
    ("soup-at-five-is-a-cup", "soup", 5),
    ("appetizer-at-three-is-full", "appetizer", 3),
    ("appetizer-at-five-is-small", "appetizer", 5),
    ("salad-at-four-is-full", "salad", 4),
    ("fish-at-seven-is-small", "fish", 7),
    ("cheese-at-eight-is-small", "cheese", 8),
    ("main-at-six-is-full", "main", 6),
    ("main-at-seven-is-half", "main", 7),
    ("dessert-at-four-is-full", "dessert", 4),
    ("dessert-at-five-is-small", "dessert", 5),
]

QUANTIFY_INPUTS = [
    ("seven-with-two-appetizers-and-no-soup", 7,
     {"amuse": 1, "appetizer": 2, "salad": 1, "fish": 1, "main": 1, "dessert": 1}, {}),
    ("birthday-cake-names-the-dessert", 5,
     {"amuse": 1, "appetizer": 1, "salad": 1, "main": 1, "dessert": 1},
     {"dessert": "Birthday cake"}),
    ("labels-by-occurrence", 6,
     {"appetizer": 2, "main": 1, "cheese": 1, "dessert": 2},
     {"appetizer#1": "Oysters", "dessert#0": "Sorbet"}),
    ("a-type-label-needs-exactly-one-slot", 4,
     {"appetizer": 2, "main": 1, "dessert": 1}, {"appetizer": "Tartare"}),
    ("counts-that-do-not-sum-to-n-still-order", 5,
     {"appetizer": 1, "main": 1, "dessert": 1}, {}),
    ("unknown-types-are-ignored", 3,
     {"appetizer": 1, "wine": 1, "main": 1, "dessert": 1}, {}),
    ("negative-counts-clamp-to-zero", 3,
     {"appetizer": 1, "soup": -2, "main": 1, "dessert": 1}, {}),
    ("zero-counts-drop-the-type", 4,
     {"appetizer": 1, "soup": 0, "salad": 1, "main": 1, "dessert": 1}, {}),
]

VALIDATE_INPUTS = [
    ("classical-five-is-valid", 5,
     ["amuse", "appetizer", "salad", "main", "dessert"]),
    ("count-mismatch", 5, ["appetizer", "main", "dessert"]),
    ("dessert-before-main", 4, ["appetizer", "dessert", "main", "cheese"]),
    ("soup-after-salad-is-out-of-order", 4, ["appetizer", "salad", "soup", "main"]),
    ("two-mains-at-five", 5, ["amuse", "appetizer", "main", "main", "dessert"]),
    ("two-mains-at-nine", 9,
     ["amuse", "appetizer", "soup", "salad", "fish", "main", "main", "cheese", "dessert"]),
    ("unknown-type", 3, ["appetizer", "wine", "dessert"]),
    ("three-courses-without-dessert", 3, ["appetizer", "soup", "main"]),
    ("one-course-is-a-main", 1, ["main"]),
    ("two-courses-without-a-main", 2, ["soup", "dessert"]),
    ("mignardises-close-the-menu", 10,
     ["amuse", "appetizer", "soup", "salad", "fish", "intermezzo", "main", "cheese",
      "dessert", "mignardises"]),
    ("zero-courses", 0, []),
    ("seventeen-courses", 17, []),
]


# What can I make (pantry.py). Matching reuses the shopping merge key, so the pantry
# forgives plurals, preparation and accents the same way the list does.
def _ing(amount, unit, name, section=None):
    d = {"amount": amount, "unit": unit, "name": name}
    if section:
        d["section"] = section
    return d


MISSING_INPUTS = [
    ("to-taste-is-assumed-on-hand",
     [_ing(0, "", "salt"), _ing(2, "", "onions")], []),
    ("pantry-forgives-plural-case-and-preparation",
     [_ing(2, "", "yellow onions, diced")], ["Yellow Onion"]),
    ("pantry-forgives-accents",
     [_ing(2, "", "jalapeños")], ["jalapeno"]),
    ("the-same-ingredient-twice-is-listed-once",
     [_ing(3, "", "garlic cloves, minced"), _ing(2, "", "garlic cloves")], []),
    ("recipe-order-is-kept",
     [_ing(2, "lb", "beef chuck, cubed"), _ing(3, "tbsp", "sweet paprika"), _ing(2, "", "onions")],
     ["paprika", "sweet paprika"]),
    ("sections-do-not-matter",
     [_ing(1, "cup", "rice", "Rice"), _ing(2, "tbsp", "soy sauce", "Sauce")], ["rice"]),
    ("asparagus-is-not-depluralised",
     [_ing(1, "lb", "asparagus")], ["asparagus"]),
    ("an-empty-name-is-skipped",
     [_ing(1, "", ""), _ing(1, "", "eggs")], []),
    ("everything-on-hand",
     [_ing(2, "", "eggs"), _ing(1, "cup", "milk")], ["egg", "Milk"]),
    ("pantry-entries-with-preparation-still-match",
     [_ing(2, "", "carrots")], ["carrots, peeled"]),
]

_GOULASH = {"slug": "goulash", "title": "Goulash", "ingredients": [
    _ing(2, "lb", "beef chuck, cubed"), _ing(2, "", "onions"), _ing(3, "tbsp", "sweet paprika"),
    _ing(3, "", "garlic cloves"), _ing(0, "", "salt")]}
_PANCAKES = {"slug": "pancakes", "title": "Pancakes", "ingredients": [
    _ing(1.5, "cup", "flour"), _ing(1.25, "cup", "milk"), _ing(1, "", "egg"), _ing(3, "tbsp", "butter")]}
_SALSA = {"slug": "mango-salsa", "title": "Mango Salsa", "ingredients": [
    _ing(2, "", "mangoes"), _ing(1, "", "jalapeño"), _ing(0.5, "", "red onion"), _ing(0, "", "salt")]}
_REFERENCE = {"slug": "gf-reference", "title": "Hidden Gluten", "noscale": True, "ingredients": [
    _ing(1, "", "soy sauce")]}
_OMELETTE = {"slug": "omelette", "title": "Omelette", "ingredients": [
    _ing(3, "", "eggs"), _ing(1, "tbsp", "butter")]}

RANK_INPUTS = [
    ("fewest-missing-first-and-references-are-not-meals",
     [_PANCAKES, _GOULASH, _REFERENCE, _SALSA],
     ["onion", "garlic", "beef chuck", "salt"], None),
    ("ties-break-on-title",
     [_PANCAKES, _OMELETTE, _SALSA], ["eggs", "butter", "milk", "flour", "mango", "jalapeno", "red onion"], None),
    ("max-missing-filters",
     [_PANCAKES, _GOULASH, _SALSA], ["onion", "garlic", "beef chuck"], 1),
    ("empty-pantry-ranks-by-ingredient-count",
     [_PANCAKES, _GOULASH, _SALSA, _OMELETTE], [], None),
]


# The hidden-gluten audit (gf_audit.py) and diner constraints (constraints.py). GF is
# load-bearing (CLAUDE.md §1): the web mirror of these rules had already drifted to a
# subset before this fixture existed.
def _n(name, note=None):
    d = {"amount": 1, "unit": "", "name": name}
    if note:
        d["note"] = note
    return d


# A cook writes "500 g rigatoni", not "500 g pasta". The pasta rule named eight shapes,
# so every other shape on the shelf scanned clean — and `scanned` reported every rule run
# and nothing found, `evaluate` returned "ok" for a celiac, and the card printed "· GF"
# over 500 g of durum wheat. This is the one rule where the list *is* the rule, so the
# fixture is broad on purpose.
GF_SHAPES_FLAG = [
    "rigatoni", "fusilli", "farfalle", "tagliatelle", "pappardelle", "vermicelli",
    "gnocchi", "ziti", "bucatini", "orecchiette", "rotini", "soba", "spaetzle",
    "sp\u00e4tzle", "angel hair", "conchiglie", "cavatappi", "capellini", "cannelloni",
    "manicotti", "gemelli", "paccheri", "trofie", "ditalini", "agnolotti", "cappelletti",
    "fideo", "pastina", "tortelloni", "campanelle", "casarecce", "stelline", "mafalde",
]
GF_SHAPES_CLEAR = [
    "rice vermicelli", "potato gnocchi", "cauliflower gnocchi", "buckwheat soba",
    "quinoa pasta", "brown rice pasta",
]


GF_SCAN_INPUTS = [
    ("soy-sauce-is-risky", [_n("soy sauce")]),
    ("tamari-clears-it", [_n("GF tamari")]),
    ("gluten-free-in-the-note-clears-it", [_n("soy sauce", "gluten-free")]),
    ("flour-is-wheat-unless-said-otherwise", [_n("all-purpose flour")]),
    ("rice-flour-is-cleared", [_n("rice flour")]),
    ("panko-and-breadcrumbs", [_n("panko"), _n("bread crumbs")]),
    ("wheat-products", [_n("couscous"), _n("farro"), _n("orzo")]),
    ("beer-in-all-its-forms", [_n("lager"), _n("stout"), _n("pale ale"), _n("beer")]),
    ("malt-and-malted", [_n("malt vinegar"), _n("malted milk powder")]),
    ("bouillon-and-stock-cubes", [_n("chicken bouillon"), _n("stock cube")]),
    ("spice-mixes", [_n("cajun spice mix"), _n("paprika blend")]),
    ("wasabi-paste", [_n("wasabi paste"), _n("fresh wasabi")]),
    ("word-boundaries-matter", [_n("ryegrass honey"), _n("aleppo pepper"), _n("miso soup base")]),
    # Every rule a distinct word trips is reported. "seitan soy sauce" was one risk
    # (soy sauce), and a cook who swapped it believed the row resolved.
    ("each-word-reports-its-own-rule", [_n("wheat flour")]),
    ("clean-recipe", [_n("beef chuck"), _n("onions"), _n("sweet paprika"), _n("tomato paste")]),
    ("worcestershire-and-oyster-sauce", [_n("Worcestershire sauce"), _n("oyster sauce"), _n("hoisin")]),
    # Pasted and OCR'd text carries invisible characters. ICU suppresses a word boundary
    # next to one, so these read as safe on the iPad until all three ports stripped them.
    ("a-zero-width-space-does-not-hide-barley", [_n("pearl barley\u200b")]),
    ("a-soft-hyphen-inside-the-word", [_n("bar\u00adley")]),
    ("a-zero-width-joiner-between-words", [_n("wheat\u200dflour")]),
    ("a-byte-order-mark-leading-the-name", [_n("\ufeffrye bread")]),
    ("invisibles-do-not-invent-a-risk", [_n("beef\u200b chuck")]),
    # One cleared phrase used to clear the whole row, so a perfectly ordinary recipe
    # line hid the gluten sitting next to it. No exotic input — a comma. Every case
    # above this point tests a single clean phrase, which is why 21 of them missed it.
    ("a-cleared-term-does-not-clear-the-one-beside-it",
     [_n("all-purpose flour, plus corn flour for dusting")]),
    ("a-note-offering-an-alternative-does-not-clear-the-name",
     [{"name": "soy sauce", "note": "or use a rice flour slurry"}]),
    ("a-note-describing-the-name-still-clears-it",
     [{"name": "soy sauce", "note": "gluten-free"}]),
    ("a-parenthetical-is-a-qualifier-not-a-second-ingredient", [_n("soy sauce (certified GF)")]),
    ("two-gluten-terms-in-one-line-are-two-risks", [_n("flour and pearl barley")]),
    ("a-cleared-clause-of-its-own-still-passes", [_n("rice flour, sifted")]),
    # Turning an invisible into a space left *two* spaces when it sat beside one, and
    # every multi-word rule stopped matching. The first invisible fix caught the
    # single-word case ("pearl barley<ZWSP>") and left the commoner shape: pasted text
    # carries its zero-width space at a word break.
    ("an-invisible-at-a-word-break-does-not-hide-soy-sauce", [_n("soy\u200b sauce")]),
    ("an-invisible-at-a-word-break-does-not-hide-oyster-sauce", [_n("oyster \u200bsauce")]),
    ("an-invisible-at-a-word-break-does-not-hide-bread-crumbs", [_n("bread\u200b crumbs")]),
    ("an-invisible-at-a-word-break-does-not-hide-wasabi-paste", [_n("wasabi\u200b paste")]),
    # `services/ingredients.py` parses en, fr, de and ro, and these rules were English
    # only — so a recipe captured in the language the household actually cooks in was
    # the one guaranteed to scan clean. This notebook already holds a German recipe and
    # a Romanian one.
    ("german-gluten-words", [_n("Sojasauce"), _n("Weizenmehl"), _n("Gerste"),
                             _n("Paniermehl"), _n("Bier"), _n("Malzessig")]),
    ("french-gluten-words", [_n("sauce soja"), _n("farine de blé"), _n("orge"),
                             _n("chapelure"), _n("bière"), _n("seigle")]),
    ("romanian-gluten-words", [_n("sos de soia"), _n("făină de grâu"), _n("orz"),
                               _n("pesmet"), _n("bere")]),
    # German compounds, so the stems match without a trailing boundary — which means
    # buckwheat contains "weizen" and rice flour contains "mehl". The cleared list is
    # checked first, per clause, and has to catch both.
    ("buchweizen-is-not-weizen", [_n("Buchweizen"), _n("Buchweizenmehl")]),
    ("reismehl-is-not-mehl", [_n("Reismehl"), _n("Maismehl")]),
    ("gluten-free-in-each-language-clears", [_n("glutenfreie Sojasauce"),
                                             _n("sauce soja sans gluten"),
                                             _n("sos de soia fără gluten")]),
    ("french-and-romanian-gf-flours-clear", [_n("farine de riz"), _n("făină de orez"),
                                             _n("hrișcă"), _n("sarrasin")]),
    # Clearing used to be one bare substring test run before the rules, so the note a
    # celiac household writes to mark the dangerous bottle was the thing that silenced
    # the warning. `constraints.evaluate` then returned "ok".
    ("a-negated-claim-does-not-clear",
     [{"name": "all-purpose flour", "note": "not gluten free"}]),
    ("not-gf-in-the-name-does-not-clear", [_n("soy sauce (not GF)")]),
    ("a-wanted-gf-version-does-not-clear",
     [{"name": "soy sauce", "note": "need a GF sub"},
      {"name": "panko", "note": "gluten-free version unavailable"}]),
    ("an-undecided-gf-version-does-not-clear",
     [{"name": "soy sauce", "note": "GF version TBD"}]),
    ("negation-in-the-other-languages-does-not-clear",
     [{"name": "Weizenmehl", "note": "nicht glutenfrei"},
      {"name": "sauce soja", "note": "pas sans gluten"}]),
    # …and an affirmative claim still clears, which is the half that must not regress.
    ("an-affirmative-claim-still-clears",
     [{"name": "soy sauce", "note": "gluten-free"}, _n("certified GF soy sauce"),
      _n("sauce soja sans gluten"), _n("sos de soia fara gluten")]),
    # A hyphen means two things and both of them hid gluten.
    ("a-hyphen-joining-two-words-is-still-the-term",
     [_n("soy-sauce"), _n("oyster-sauce"), _n("bread-crumbs"), _n("stock-cube")]),
    ("a-hyphen-splitting-one-word-is-still-the-term", [_n("bar-ley"), _n("pan-ko")]),
    ("a-hyphen-does-not-break-clearing", [_n("rice-flour"), _n("gluten-free soy sauce")]),
    # The rules knew "all-purpose flour" and not "bread": an ingredient list naming the
    # finished thing rather than the flour it was made from scanned clean, which is how
    # most of them are written.
    ("wheat-foods-under-their-own-names",
     [_n("bread"), _n("spaghetti"), _n("egg noodles"), _n("pastry"), _n("croutons"),
      _n("roux"), _n("crackers"), _n("pita"), _n("bulgur")]),
    # "Soya sauce" is the Commonwealth spelling and "Worcester sauce" is what the bottle
    # is called outside the US — the one §1 names by name.
    ("the-commonwealth-spellings", [_n("soya sauce"), _n("Worcester sauce")]),
    # A head-final German compound: the stem is at the end, not the start.
    ("a-head-final-german-compound", [_n("Vollkornmehl")]),
    # The shapes above name a form, not a grain, so the versions made of something else
    # have to clear or every one of them is a false warning.
    ("the-same-shape-made-of-rice-is-not-wheat",
     [_n("rice noodles"), _n("rice paper"), _n("corn tortilla"), _n("glass noodles")]),
    # `paste` collides with tomato paste; `spaghetti sauce` is a sauce.
    ("a-paste-and-a-sauce-are-not-pasta",
     [_n("tomato paste"), _n("curry paste"), _n("spaghetti sauce"), _n("pasta sauce")]),
    # An invisible inside a word splits it, exactly as a hyphen does. Both readings.
    ("an-invisible-inside-a-word-is-still-the-word",
     [_n("bar\u200bley"), _n("whe\u200bat"), _n("flo\u200bur"), _n("pan\u200bko")]),
    # The splitter spoke English while the rules speak four languages, so the clearing
    # defect this module was rewritten for was still live wherever the joining word was
    # not English: "Mehl und Reismehl" was one clause and the cleared flour cleared the
    # wheat flour beside it.
    ("conjunctions-in-the-other-languages-split-too",
     [_n("Mehl und Reismehl"), _n("farine et farine de riz"),
      _n("faina si faina de orez"), _n("sos de soia sau tamari")]),
    # Seven format characters were listed by hand; there are 170, and U+180E hid soy
    # sauce outright.
    ("the-whole-format-category-is-stripped",
     [_n("soy\u180e sauce"), _n("pearl\u2061 barley"), _n("whe\u061cat")]),
    # A name and its note were joined by a plain space and split on CLAUSE — and a plain
    # space is not a separator, so the row was one clause and one cleared product word
    # anywhere in it cleared every rule in it. The comma fix above only ever reached the
    # phrasings that happen to contain a comma, "or", "plus" or "and"; fourteen of
    # fourteen realistic notes on all-purpose flour still scanned clean.
    ("a-product-in-the-note-does-not-clear-the-name",
     [{"name": "all-purpose flour", "note": "rice flour for dusting"},
      {"name": "soy sauce", "note": "out of tamari"},
      {"name": "all-purpose flour", "note": "do not use rice flour"}]),
    # The half that must not regress. A claim is an assertion *about* the name, so it
    # travels across the gap; a product is a second noun, so it does not.
    ("a-claim-in-the-note-still-clears-the-name",
     [{"name": "soy sauce", "note": "certified GF"},
      {"name": "Weizenmehl", "note": "glutenfrei"}]),
    # A note names a second ingredient as often as it names a replacement, so the note
    # is scanned on its own account and not only as a qualifier.
    ("the-note-is-scanned-as-well-as-the-name",
     [{"name": "rice flour", "note": "plus a spoon of barley malt"}]),
    # Doubt used to guard the claim tier only, on the reasoning that nobody writes "not
    # tamari" as a warning. A celiac household writes exactly that.
    ("a-doubted-product-does-not-clear-either", [_n("soy sauce (not tamari)")]),
    # The same defect one field over. A parenthetical is a qualifier and not a second
    # ingredient — "soy sauce (certified GF)" is one thing described twice — which was
    # implemented by *not* splitting on it, so the bracket sat in the same clause as the
    # name and a cleared product inside it cleared the flour outside it.
    ("a-product-in-a-bracket-does-not-clear-the-name",
     [_n("all-purpose flour (rice flour also works)"), _n("panko breadcrumbs (rice flour ok)"),
      _n("soy sauce (tamari in the door)")]),
    # A claim needs a subject, and the default subject is the name beside it. This line
    # is in the seed: it claims gluten-free about the *tamari*, and letting that travel
    # would silence the soy sauce it is an instruction to replace.
    ("a-claim-about-something-else-does-not-clear-the-name",
     [_n("soy sauce (or tamari for gluten-free)"), {"name": "soy sauce", "note": "use GF tamari"}]),
    ("a-bracketed-claim-about-the-name-still-clears",
     [_n("soy sauce (certified GF)"), _n("sweet Hungarian paprika (certified GF)")]),
    # An ingredient list writes "pitas", not "pita". Several terms were anchored with a
    # trailing \b while their siblings in the same rule used a prefix anchor, so the form
    # a cook actually types never matched.
    ("the-plural-is-the-form-a-list-uses",
     [_n("pitas"), _n("baguettes"), _n("breads"), _n("wraps"), _n("pastries"),
      _n("naans"), _n("rusks"), _n("beers"), _n("flours"), _n("doughs")]),
    # §1 names the soy-sauce trap. It is one shelf of an aisle, and the rules knew three
    # bottles on it.
    ("the-rest-of-the-bottled-shelf",
     [_n("teriyaki sauce"), _n("ponzu"), _n("Maggi seasoning"), _n("HP sauce"),
      _n("brown sauce"), _n("Marmite"), _n("gravy mix"), _n("bagels"),
      _n("stuffing mix"), _n("beer batter"), _n("digestive biscuits")]),
    # `tamari` was a bare substring, so "tamarind" — which sits beside soy sauce in
    # exactly the recipes that use it — cleared every gluten rule in its clause.
    ("tamarind-is-not-tamari",
     [_n("soy sauce with tamarind"), _n("tamarind paste"), _n("GF tamari")]),
    # Romanian semolina folds to "gris" and collides with French grey salt.
    ("sel-gris-is-salt", [_n("sel gris"), _n("fleur de sel"), _n("gris de porumb")]),
    # A cook writes the shape, not the word "pasta". See GF_SHAPES_FLAG below.
    ("every-shape-on-the-shelf-is-wheat", [_n(s) for s in GF_SHAPES_FLAG]),
    ("…and the versions made of something else are not",
     [_n(s) for s in GF_SHAPES_CLEAR]),
    # The rest of the shelf, one lens per sweep finding. Every one of these was silent.
    ("bread-in-every-shape-a-list-names-it",
     [_n("sourdough"), _n("ciabatta"), _n("focaccia"), _n("burger buns"),
      _n("pumpernickel"), _n("challah"), _n("bread rolls"), _n("English muffins")]),
    ("the-boxed-and-condensed-aisle",
     [_n("cream of mushroom soup"), _n("onion soup mix"), _n("Bisquick"),
      _n("pancake mix"), _n("brownie mix"), _n("condensed soup")]),
    ("the-rest-of-the-asian-shelf",
     [_n("gochujang"), _n("Shaoxing wine"), _n("kecap manis"), _n("char siu sauce"),
      _n("black bean sauce"), _n("doenjang"), _n("mirin")]),
    # German compounds run both ways and the rules only read one of them.
    ("a-german-compound-with-the-stem-at-either-end",
     [_n("Mehlschwitze"), _n("Butterbrot"), _n("Schwarzbrot"), _n("Teigwaren"),
      _n("Semmel"), _n("Brötchen"), _n("Knödel"), _n("Zwieback"), _n("Schnitzel")]),
    ("french-and-romanian-pasta-words", [_n("nouilles"), _n("pâtes")]),
    ("breakfast-cereal-is-sweetened-with-barley-malt",
     [_n("corn flakes"), _n("rice krispies"), _n("bran flakes"), _n("Ovaltine"),
      _n("Horlicks"), _n("Weetabix"), _n("muesli"), _n("granola")]),
    ("the-rest-of-the-yeast-extracts",
     [_n("vegemite"), _n("bovril"), _n("brewer's yeast")]),
    ("the-rest-of-the-beer-styles",
     [_n("porter"), _n("pilsner"), _n("IPA"), _n("hefeweizen"), _n("witbier"), _n("shandy")]),
    # …and the soft drinks the beer rule reaches by their names, which are not beer.
    ("ginger-ale-is-not-ale",
     [_n("ginger ale"), _n("ginger beer"), _n("root beer")]),
    ("a-wrapper-is-not-a-wrap",
     [_n("spring roll wrappers"), _n("egg roll wrappers"), _n("samosa wrappers")]),
    ("the-baking-aisle-under-its-own-names",
     [_n("ladyfingers"), _n("vanilla wafers"), _n("sponge cake"), _n("cookie crumbs"),
      _n("cookies"), _n("brownies"), _n("shortbread")]),
    ("south-asian-and-levantine-staples",
     [_n("maida"), _n("roti"), _n("paratha"), _n("tabbouleh"), _n("farina")]),
    # A rule that names a shape catches the versions made of something else, so those
    # have to clear — and "broth" is shop-tier, so the German bread prefix must not
    # reach it. Both were caught by other people's tests, not by the rule's own.
    # THE ONE THAT WAS MISSING. `qualifies` was rewritten in Python and the clients kept
    # the old body, because no fixture case exercised it — so both clients stayed green
    # and stayed wrong, which is the exact failure §14 exists to catch. A fuzz over 6000
    # rows found Python flagging more than the clients in 670 of them.
    ("a-claim-about-another-food-does-not-travel",
     [{"name": "soy sauce", "note": "the mirin is gluten free"},
      {"name": "soy sauce", "note": "everything else is gluten free"},
      {"name": "soy sauce", "note": "der Reis ist glutenfrei"},
      {"name": "soy sauce", "note": "le vinaigre est sans gluten"},
      {"name": "soy sauce", "note": "orezul este fara gluten"},
      _n("soy sauce (everything else is gluten free)")]),
    # …and the bare claims that must still travel, which is what makes it a test.
    ("a-claim-with-no-subject-still-travels",
     [{"name": "soy sauce", "note": "gluten-free"},
      {"name": "soy sauce", "note": "this is gluten free"},
      {"name": "soy sauce", "note": "the gluten free one"},
      {"name": "soy sauce", "note": "GF brand"}]),
    # A claim can only vouch for a single thing: it used to drop the whole principal, so
    # one bracket silenced every other ingredient in the sentence.
    ("a-bracketed-claim-vouches-for-one-thing-only",
     [_n("rice noodles (gluten free), plus soy sauce for the dressing"),
      _n("soy sauce (certified GF)")]),
    # A bracket separates things for finding gluten and joins them for doubting a claim.
    ("a-bracket-does-not-split-doubt-from-its-claim",
     [{"name": "soy sauce", "note": "gluten free (check the label)"},
      {"name": "soy sauce", "note": "GF (not the one we have)"},
      {"name": "beer", "note": "GF (unless we are out)"}]),
    # A cleared product is evidence about itself, not about its clause.
    # A claim in the bracket and the doubt in the note sat in different qualifiers, so
    # the doubt never reached the claim. 1890 of 1890 combinations of that shape were
    # silently cleared; the same words in ONE qualifier flagged correctly.
    ("doubt-in-another-qualifier-still-reaches-the-claim",
     [{"name": "soy sauce (GF)", "note": "check the label"},
      {"name": "all-purpose flour (gluten free)", "note": "not today, we ran out"},
      {"name": "beer", "note": "GF (unless we are out)"},
      _n("all-purpose flour (gluten free) (check the label)")]),
    # A sandwich roll is singular more often than not; the rule was plural-only.
    ("a-sandwich-roll-is-usually-singular",
     [_n("kaiser roll"), _n("hoagie roll"), _n("sub roll"), _n("dinner roll"),
      _n("crusty roll"), _n("bread rolls"), _n("hamburger bun")]),
    # `\bbreads?\b` needs a boundary before it, so every English compound escaped.
    ("english-bread-compounds",
     [_n("flatbread"), _n("cornbread"), _n("gingerbread"), _n("shortbread")]),
    # A crumb or batter coating is the wheat, and the rules named neither.
    ("a-coating-is-the-wheat",
     [_n("breaded cutlets"), _n("fish sticks"), _n("fish fingers"), _n("tempura prawns"),
      _n("chicken katsu"), _n("veal milanese")]),
    # Crusts, shells and bases — only "pie crust" was a term.
    ("crusts-shells-and-bases",
     [_n("pie shell"), _n("pizza crust"), _n("pizza base"), _n("tart shell"),
      _n("crepes"), _n("waffles"), _n("pierogi"), _n("blini")]),
    # The rest of the sponge family, and the English name for a pasta shape.
    ("the-rest-of-the-sponge-family",
     [_n("pound cake"), _n("angel food cake"), _n("sponge fingers"), _n("savoiardi"),
      _n("genoise"), _n("madeleines")]),
    ("pasta-under-its-english-name-and-its-misspellings",
     [_n("pasta shells"), _n("jumbo shells"), _n("bow ties"), _n("elbows"),
      _n("linguini"), _n("fettucini")]),
    ("the-rest-of-the-bottled-shelf-again",
     [_n("tonkatsu sauce"), _n("okonomiyaki sauce"), _n("yakisoba sauce"),
      _n("sambal kecap")]),
    ("the-rest-of-the-boxed-mixes",
     [_n("cornbread mix"), _n("falafel mix"), _n("tempura mix")]),
    ("a-cleared-product-vouches-for-itself",
     [_n("buckwheat pancake mix"), _n("rice flour waffle mix"), _n("oat flour granola"),
      _n("buckwheat flour"), _n("buckwheat soba"), _n("rice-flour")]),
    ("the-shapes-made-of-something-else-still-clear",
     [_n("rice cakes"), _n("rice crackers"), _n("rice paper"), _n("summer rolls"),
      _n("beef broth"), _n("chicken stock")]),
    # DOUBT knew negation and want, and not uncertainty. A question is not an assertion
    # however it is phrased, and "check the label" is the label not yet having been read.
    ("an-unsure-claim-does-not-clear",
     [{"name": "soy sauce", "note": "gluten free?"},
      {"name": "soy sauce", "note": "is it gluten free"},
      {"name": "soy sauce", "note": "probably gluten free"},
      {"name": "panko", "note": "gluten free, check the label"}]),
    # The splitter ran before the doubt test, so a comma separated a doubt word from the
    # claim it doubts and the claim cleared. A term clears its own clause; doubt is read
    # over the whole line.
    ("doubt-carries-across-a-comma",
     [{"name": "soy sauce", "note": "gluten free, but not the one we have"},
      {"name": "soy sauce", "note": "not sure, gluten free?"}]),
    # `n't` is ASCII and every keyboard writes U+2019.
    ("a-curly-apostrophe-still-negates",
     [{"name": "soy sauce", "note": "isn\u2019t gluten free"},
      {"name": "soy sauce", "note": "doesn\u2019t say gluten free"}]),
    # "with", "+", "&" and ":" join two ingredients as readily as a comma.
    ("more-ways-to-join-two-ingredients",
     [_n("all-purpose flour with rice flour for dusting"), _n("all-purpose flour + rice flour"),
      _n("all-purpose flour & rice flour"), _n("flour: rice flour to dust")]),
    # …but "1:1" is a ratio, and splitting it made the substitutions table's own
    # "gluten-free 1:1 flour blend" a wheat warning.
    ("a-ratio-is-not-a-clause-break", [_n("gluten-free 1:1 flour blend")]),
    # The soft hyphen was only ever closed up, so it hid every multi-word term — the
    # same defect as "soy<ZWSP> sauce", in the invisible that was handled first.
    ("a-soft-hyphen-between-two-words-is-still-the-term",
     [_n("soy\u00adsauce"), _n("oyster\u00adsauce"), _n("bread\u00adcrumbs")]),
    # An invisible *letter*. Hangul fillers are category Lo, so Python's and ICU's word
    # boundary treats them as word characters and JavaScript's ASCII one does not: the
    # server and the iPad said clean and the browser warned.
    ("an-invisible-letter-is-not-a-letter",
     [_n("pearl barley\u3164"), _n("soy\u3164sauce"), _n("pearl barley\uffa0")]),
    # Combining class zero, so Python kept them and JavaScript's \p{M} stripped them.
    ("a-joiner-with-no-combining-class-is-still-invisible",
     [_n("bar\u034fley"), _n("bar\ufe0fley"), _n("bar\u180bley")]),
    # Python's \s collapses the C0 separators and the clients' whitespace tests do not.
    ("a-separator-control-is-a-separator-everywhere",
     [_n("soy\u001csauce"), _n("soy\u001fsauce"), _n("pearl\u0085barley")]),
    # --- the fourth sweep (2026-09-24) ---------------------------------------------
    # Only the ASCII hyphen was read both ways. Word's non-breaking hyphen (U+2011),
    # the hyphen PDF extraction writes at a line break (U+2010), the dashes and the
    # minus each hid every multi-word term outright, on all three ports at once.
    ("a-typographic-hyphen-is-a-hyphen",
     [_n("soy\u2011sauce"), _n("soy\u2010sauce"), _n("soy\u2013sauce"), _n("soy\u2014sauce"),
      _n("soy\u2212sauce"), _n("soy--sauce"), _n("pearl bar\u2010ley")]),
    ("a-dash-with-air-around-it-still-joins-a-term", [_n("soy - sauce"), _n("soy \u2013 sauce")]),
    # German puts the grain at the end of the compound, where a leading \b never looked.
    ("german-compounds-put-the-grain-at-the-end",
     [_n("Hartweizengrieß"), _n("Bandnudeln"), _n("Blätterteig"), _n("Pizzateig"),
      _n("Weißbier"), _n("Kristallweizen"), _n("Graupen"), _n("Grünkern"), _n("Maultaschen")]),
    ("german-breading-and-baking-under-their-own-names",
     [_n("Brösel"), _n("Panade"), _n("paniert"), _n("Kekse"), _n("Brezel"), _n("Toast"),
      _n("Soja Sauce"), _n("Soja Soße"), _n("Worcestersauce")]),
    # "sauce soya" is every Québec label; the rule knew one word order and no "de".
    ("french-under-its-everyday-spellings",
     [_n("sauce soya"), _n("sauce de soja"), _n("sauce au soja"), _n("pâte feuilletée"),
      _n("pâte brisée"), _n("escalope panée"), _n("panure"), _n("béchamel"), _n("lait malté"),
      _n("boulgour"), _n("vermicelles"), _n("sauce aux huîtres"), _n("biscottes"),
      _n("froment"), _n("coquillettes")]),
    # Romanian suffixes its article, which is the form a method step uses.
    ("romanian-with-the-article-attached",
     [_n("pâinea"), _n("sosul de soia"), _n("berea"), _n("orzul"), _n("pesmetul"),
      _n("grâul"), _n("grișul"), _n("pastele")]),
    ("romanian-dough-noodles-and-bakes",
     [_n("aluat"), _n("tăiței"), _n("găluște"), _n("clătite"), _n("foi de plăcintă"),
      _n("covrigi"), _n("cozonac"), _n("sos soia"), _n("cușcuș"), _n("chifle"),
      _n("napolitane"), _n("franzelă"), _n("colțunași")]),
    ("english-finished-foods-under-their-own-names",
     [_n("pancakes"), _n("pie"), _n("pizza"), _n("toast, to serve"), _n("cake"), _n("lo mein"),
      _n("chow mein"), _n("bechamel"), _n("gluten"), _n("shortcrust"), _n("yorkshire pudding"),
      _n("crumbed"), _n("floured"), _n("stock powder"), _n("oxo cube"), _n("apple pie")]),
    # `doubted` gated only the travelling claim, so a claim written in the name cleared
    # itself whatever the note said — the source-boundary defect, one field over.
    ("doubt-in-the-note-reaches-a-claim-in-the-name",
     [_n("gluten-free soy sauce", "check the label"), _n("GF soy sauce", "gluten free?"),
      _n("GF soy sauce (not sure)"), _n("gluten-free bread (?)"),
      _n("glutenfreie Sojasauce", "nicht sicher"), _n("sauce soja sans gluten", "pas sûr"),
      _n("sos de soia fara gluten", "nu sunt sigur"), _n("GF soy sauce", "need to buy"),
      _n("gluten-free soy sauce (check the label)"),
      _n("gluten-free soy sauce", "not gluten free actually")]),
    # The non-English half of DOUBT was negation only.
    ("a-hedge-is-a-hedge-in-every-language",
     [_n("wahrscheinlich glutenfreie Sojasauce"), _n("vermutlich glutenfreie Sojasauce"),
      _n("vielleicht glutenfreie Sojasauce"), _n("hoffentlich glutenfreie Sojasauce"),
      _n("sauce soja probablement sans gluten"), _n("sauce soja peut-être sans gluten"),
      _n("sos de soia probabil fără gluten"), _n("sos de soia poate fără gluten")]),
    # The closed reading stripped every space, so it rescued a one-word name only.
    ("an-invisible-inside-a-word-of-a-longer-name",
     [_n("pearl bar\u200bley"), _n("soy sau\u200bce"), _n("mal\u200ct vinegar"),
      _n("all-purpose fl\u200bour"), _n("pearl b\ufeffarley"), _n("pearl bar\u2060ley")]),
    # Only ASCII parentheses were asides; every other bracket left the claim in the
    # name, where it vouched for the soy sauce beside it.
    ("every-bracket-is-a-bracket",
     [_n("soy sauce [gluten-free tamari]"), _n("soy sauce {gluten-free tamari}"),
      _n("soy sauce（gluten-free tamari）"), _n("soy sauce «gluten-free tamari»"),
      _n("soy sauce (gluten-free tamari")]),
    # A newline, a tab, a spaced dash, a bullet and a Japanese comma are what a pasted
    # list is made of, and none of them broke a clause.
    ("a-pasted-list-is-a-list",
     [_n("flour\nrice noodles (gluten free)"), _n("flour\trice noodles (gluten free)"),
      _n("flour - rice noodles (gluten free)"), _n("flour \u2013 rice noodles (gluten free)"),
      _n("flour \u2022 rice noodles (gluten free)"), _n("flour\u3001rice noodles (gluten free)"),
      _n("flour (GF)\nbarley"), _n("soy sauce -> tamari (GF)")]),
    ("a-line-break-inside-a-term-is-still-the-term", [_n("soy\nsauce"), _n("pearl\nbarley")]),
    # The product match ran to the end of its word, so the cleared head vouched for
    # the wheat glued to it in the one language that compounds.
    ("a-cleared-head-does-not-vouch-for-its-tail",
     [_n("Buchweizenbrot"), _n("Buchweizennudeln"), _n("Reismehlbrot")]),
    ("a-cleared-compound-goes-whole",
     [_n("Buchweizenmehl"), _n("Buchweizengrütze"), _n("Reiswaffeln"), _n("Glasnudeln"),
      _n("Maistortillas"), _n("cornflour"), _n("vermicelles de riz"), _n("galette de sarrasin"),
      _n("mălai"), _n("rice noodles"), _n("corn tortillas"), _n("rice cakes")]),
    # A claim cleared the whole clause it sat in, and the splitter's joiner list had
    # "with" and not "to". Now it clears only what it stands beside.
    ("a-claim-clears-only-what-it-stands-beside",
     [_n("Add soy sauce to the gluten-free marinade."),
      _n("soy sauce through the gluten-free sieve"),
      _n("Sojasauce zu der glutenfreien Marinade geben"),
      _n("Ajouter la sauce soja à la marinade sans gluten"),
      _n("Adaugă sosul de soia la marinada fără gluten")]),
    ("a-claim-beside-its-term-still-clears",
     [_n("500 g gluten-free flour"), _n("Bob's gluten-free flour blend"),
      _n("gluten-free flour tortilla"), _n("gluten-free tamari soy sauce"),
      _n("flour marked GF"), _n("Kikkoman gluten-free soy sauce"),
      _n("Add the gluten-free soy sauce."), _n("gluten-free 1:1 flour blend"),
      _n("gluten-free bread crumbs"), _n("gluten free flour blend")]),
    ("a-filler-hedge-is-still-a-hedge",
     [_n("soy sauce", "gluten free kind of"), _n("soy sauce", "sort of gluten-free"),
      _n("soy sauce", "kind of gluten free")]),
    # Letters NFKD leaves alone are folded (œ, ı) or become a question mark, so the
    # three engines stop disagreeing about the word boundary beside them.
    ("letters-no-rule-is-written-in",
     [_n("marmıte"), _n("mırın"), _n("soy sauce (GFœ)"), _n("cream of bœuf soup"),
      _n("味噌miso"), _n("soy sa\u0e31uce")]),
    ("a-folded-letter-clears-as-its-ascii-twin", [_n("gınger ale")]),
    ("every-distinct-word-is-reported", [_n("seitan soy sauce"), _n("barley malt")]),
    # Folded before the claim is removed: "fără gluten" with diacritics is a claim.
    ("a-romanian-claim-with-diacritics-still-travels", [_n("sos de soia", "fără gluten")]),
    ("crumbled-is-not-a-crumb", [_n("crumbled feta"), _n("crumbled queso fresco")]),
    ("a-kitchen-is-not-a-cake", [_n("Küchenpapier")]),
    # Fail-safe by design: the rules name the cake, not what it was made without.
    ("a-flourless-cake-is-still-a-cake-to-the-rules", [_n("flourless chocolate cake")]),
]

def _s(text):
    return {"text": text}


GF_SCANNED_INPUTS = [
    ("nothing-to-check-is-not-nothing-found", [], []),
    ("blank-rows-are-not-rows", [_n("  "), _n("")], [_s(" "), _s("")]),
    ("a-clean-recipe-says-what-it-checked",
     [_n("beef chuck"), _n("onions"), _n("sweet paprika")], [_s("Brown the beef.")]),
    ("a-risky-recipe-says-both", [_n("soy sauce"), _n("onions")], []),
    ("a-cleared-row-still-counts-as-checked", [_n("GF tamari"), _n("rice")], []),
    # The audit read ingredient rows and nothing else, so a clean list over a method
    # that dredges the beef in flour reported every rule run and nothing found.
    ("a-bracket-does-not-silence-the-rest-of-the-step",
     [_n("beef chuck")],
     [_s("Serve over rice noodles (gluten free) with soy sauce."),
      _s("Toss the rice noodles in oyster sauce until glossy.")]),
    # A claim is about the thing beside it. These all put something else between, and
    # the claim cleared the gluten at the other end of the sentence.
    ("a-claim-at-the-other-end-of-a-sentence-clears-nothing",
     [_n("beef chuck")],
     [_s("Dust the pan with flour before adding the gluten free batter."),
      _s("Serve the soy sauce on the side for the gluten free guests."),
      _s("Keep the pasta separate from the gluten free portion."),
      _s("Thicken the gravy for everyone except the gluten free plate.")]),
    ("doubt-in-another-clause-still-disarms-a-claim",
     [_n("chicken thighs")],
     [_s("Marinate in gluten free soy sauce. We are out of it, so use the regular bottle.")]),
    ("the-method-is-read-too",
     [_n("beef chuck"), _n("onions")],
     [_s("Dredge the beef in flour and brown it."), _s("Simmer for two hours.")]),
    ("a-cleared-method-step-passes-like-any-other",
     [_n("beef chuck")], [_s("Dust with rice flour."), _s("Thicken with a roux.")]),
    ("a-method-with-nothing-in-it-is-still-counted",
     [_n("beef chuck")], [_s("Season and rest.")]),
    # The recipe page printed "nothing found" over rows its own shopping list flags.
    # The two tiers are a decision; the silence about the disagreement was not. This is
    # the seeded goulash, and the two rows are two of the three checkpoints the owner's
    # own hidden-gluten card names.
    ("a-clean-recipe-still-says-what-the-shop-will-ask",
     [_n("beef chuck"), _n("onions"), _n("sweet paprika"), _n("beef stock"), _n("sour cream")],
     []),
    ("a-shop-question-is-not-a-risk", [_n("tomato paste"), _n("bacon")], []),
    # `scanned` filtered the blanks and then numbered the survivors, so its step index
    # disagreed with `risks_for`, `evaluate` and the printed card on the same recipe.
    ("a-blank-step-keeps-its-number",
     [_n("beef")], [_s("Boil water."), _s(""), _s("   "), _s("Add soy sauce.")]),
    # Each port trimmed with its own idea of whitespace: a lone newline was a row on
    # the iPad and not on the server; a NEL was one in the browser and not in Python.
    ("a-blank-is-a-blank-on-every-port",
     [_n("\n"), _n("soy sauce"), _n("\u0085"), _n("\ufeff"), _n("\u200b")],
     [_s("\n"), _s("\r"), _s("\u000b"), _s("\u0085")]),
    ("no-rows-and-a-clean-method-is-still-a-scan",
     [], [_s("Boil water and add salt."), _s("Serve warm.")]),
]



_GOULASH_GF = {"gf": True, "ingredients": [
    _n("beef chuck, cubed"), _n("onions"), _n("sweet paprika"), _n("beef stock"), _n("sour cream")]}
_GOULASH_WORC = {"gf": True, "ingredients": [_n("beef chuck"), _n("Worcestershire sauce")]}
_PANCAKES = {"gf": False, "ingredients": [_n("all-purpose flour"), _n("milk"), _n("eggs"), _n("butter")]}
_SALSA = {"gf": False, "ingredients": [_n("mangoes"), _n("jalapeño"), _n("red onion"), _n("lime juice")]}
_CURRY = {"gf": True, "ingredients": [_n("coconut milk"), _n("chickpeas"), _n("peanut butter"), _n("fish sauce")]}
_VEG_CURRY = {"gf": True, "ingredients": [_n("coconut milk"), _n("chickpeas"), _n("vegan sausage"), _n("oyster mushrooms")]}
_BOEUF = {"gf": True, "ingredients": [_n("beef"), _n("red wine"), _n("bacon lardons"), _n("red wine vinegar")]}
_TART = {"gf": False, "ingredients": [_n("almond flour"), _n("honey"), _n("egg whites"), _n("nutmeg"), _n("butternut squash")]}
_PAELLA = {"gf": True, "ingredients": [_n("shrimp"), _n("chicken thighs"), _n("chorizo"), _n("rice"), _n("ginger ale")]}

# The method counts. `evaluate` read ingredient rows alone, so a dish that dredges the
# beef in flour answered "ok" for a celiac — on the call every diner check, every menu
# card and GET /recipes/{slug}/constraints is built on.
_DREDGED = {"gf": True, "ingredients": [_n("beef chuck"), _n("onions")],
            "steps": [{"text": "Dredge the beef in flour, then brown."},
                      {"text": "Simmer for two hours."}]}
_DREDGED_UNMARKED = {**_DREDGED, "gf": False}
_CLEAN_METHOD = {"gf": True, "ingredients": [_n("beef chuck")],
                 "steps": [{"text": "Season and rest."}]}

CONSTRAINT_INPUTS = [
    ("goulash-is-fine-for-a-celiac", _GOULASH_GF, ["celiac"]),
    ("gluten-in-the-method-is-a-swap-on-a-gf-recipe", _DREDGED, ["celiac"]),
    ("gluten-in-the-method-fails-a-recipe-nobody-marked", _DREDGED_UNMARKED, ["celiac"]),
    ("a-clean-method-is-still-clean", _CLEAN_METHOD, ["celiac"]),
    # A recipe marked GF that still names a risky ingredient is an instruction, not a
    # doubt: use the GF version of that one thing. It used to score the same "warn" as
    # `salsa-not-marked-gf-warns` two lines down, which is a recipe nobody marked and
    # nothing was found in — two states needing opposite actions, rendered identically.
    ("worcestershire-on-a-gf-recipe-is-a-swap", _GOULASH_WORC, ["celiac"]),
    ("pancakes-fail-a-celiac", _PANCAKES, ["celiac"]),
    ("salsa-not-marked-gf-warns", _SALSA, ["celiac"]),
    ("goulash-fails-a-vegetarian", _GOULASH_GF, ["vegetarian"]),
    ("fish-sauce-fails-a-vegetarian", _CURRY, ["vegetarian", "vegan"]),
    ("vegan-sausage-and-oyster-mushrooms-are-cleared", _VEG_CURRY, ["vegetarian", "vegan", "pork_free", "shellfish_free"]),
    ("coconut-milk-is-not-dairy-but-peanut-butter-is-a-nut", _CURRY, ["dairy_free", "nut_free"]),
    ("wine-fails-but-wine-vinegar-does-not", _BOEUF, ["alcohol_free"]),
    ("lardons-are-pork", _BOEUF, ["pork_free"]),
    ("honey-and-egg-fail-a-vegan-almond-flour-is-nuts", _TART, ["vegan", "nut_free", "egg_free"]),
    ("nutmeg-and-butternut-are-not-nuts", _TART, ["nut_free"]),
    ("paella-across-five-diners", _PAELLA, ["shellfish_free", "pork_free", "vegetarian", "alcohol_free", "celiac"]),
    # Loudest wins: a swap and a fail on one recipe is a fail.
    ("a-fail-outranks-a-swap", _GOULASH_WORC, ["celiac", "vegetarian"]),
    ("unknown-constraints-are-ignored", _SALSA, ["keto", "vegan"]),
    ("repeated-constraints-count-once", _PANCAKES, ["egg_free", "egg_free"]),
    ("no-constraints-is-ok", _PANCAKES, []),
    # A GF-ticked recipe with nothing scannable got the same "ok" as a fully scanned
    # one, and the menu card printed "Cooked for: Celiac" over a bare title.
    ("nothing-to-check-is-a-doubt-not-an-ok", {"gf": True, "ingredients": [], "steps": []}, ["celiac"]),
    ("blank-rows-are-nothing-to-check",
     {"gf": True, "ingredients": [_n("  ")], "steps": [_s(" ")]}, ["celiac"]),
    ("a-method-only-recipe-is-checked",
     {"gf": True, "ingredients": [], "steps": [_s("Boil water.")]}, ["celiac"]),
]


# Orchestration (orchestrate.py): two or three recipes ending together.
def _step(text, timer=None):
    d = {"text": text}
    if timer is not None:
        d["timer_seconds"] = timer
    return d


def _plan(slug, title, *steps):
    return {"slug": slug, "title": title, "steps": list(steps)}


_BRAISE = _plan("goulash", "Goulash", _step("Brown the beef", 600), _step("Simmer", 7200), _step("Rest", 600))
_RICE = _plan("rice", "Rice", _step("Rinse"), _step("Cook", 1200), _step("Steam off heat", 600))
_SALAD = _plan("salad", "Salad", _step("Chop"), _step("Dress"))
_UNTIMED = _plan("pancakes", "Pancakes", _step("Whisk"), _step("Rest"), _step("Cook"))
_ZERO = _plan("zero", "Zero", _step("Instant", 0), _step("Then this", 60))
_EMPTY = _plan("empty", "Empty Recipe")
_TWIN_A = _plan("twin", "Twin A", _step("First", 60))
_TWIN_B = _plan("twin", "Twin B", _step("Second", 60))

ORCHESTRATE_INPUTS = [
    ("one-recipe-walks-back-from-the-table", [_BRAISE], 180),
    ("untimed-steps-take-the-default", [_UNTIMED], 180),
    ("a-different-default-changes-untimed-steps-only", [_UNTIMED], 300),
    ("three-recipes-interleave-and-end-together", [_BRAISE, _RICE, _SALAD], 180),
    ("the-longest-recipe-sets-the-total", [_SALAD, _BRAISE], 180),
    ("a-zero-timer-is-timed-and-takes-no-time", [_ZERO], 180),
    ("a-recipe-with-no-steps-contributes-nothing", [_EMPTY, _SALAD], 180),
    ("ties-break-on-the-order-the-recipes-were-given", [_SALAD, _plan("other", "Other", _step("Chop"), _step("Dress"))], 180),
    ("a-duplicate-slug-keeps-its-steps-adjacent", [_TWIN_A, _TWIN_B], 180),
    ("nothing-to-plan", [], 180),
]

CURRENT_ENTRY_INPUTS = [
    ("before-anything-starts", [_BRAISE, _SALAD], 1_000_000_000, 0),
    ("at-the-very-first-step", [_BRAISE], 8_400_000, 0),
    ("part-way-through", [_BRAISE, _SALAD], 10_000_000, 9_000_000),
    ("exactly-on-a-boundary", [_BRAISE], 8_400_000, 1_800_000),
    ("after-the-plates-are-down", [_BRAISE, _SALAD], 1_000, 100_000_000),
    ("an-empty-timeline", [], 1_000, 2_000),
]


# Knives (knives.py): when a knife is due for the stones.
STEEL_INPUTS = [
    ("blue-2-is-carbon", "Aogami Blue #2"), ("white-1-is-carbon", "Shirogami White #1"),
    ("vg10-is-stainless", "VG-10"), ("sg2-is-powder", "SG2 / R2"), ("zdp-is-powder", "ZDP-189"),
    ("magnacut-is-powder", "MagnaCut"), ("ginsan-is-stainless", "Ginsan (Silver 3)"),
    ("ceramic", "Kyocera ceramic"), ("unknown", "mystery steel"), ("empty", ""),
]

_SESS = lambda *pairs: [{"at": a, "kind": k} for a, k in pairs]  # noqa: E731
KNIFE_STATUS_INPUTS = [
    ("never-sharpened", {"steel": "VG-10"}, [], "2026-09-18", 0),
    ("fresh-from-the-stones", {"steel": "VG-10"}, _SESS(("2026-09-10", "sharpen")), "2026-09-18", 3),
    ("carbon-due-at-ninety-days", {"steel": "Blue #2"}, _SESS(("2026-06-20", "sharpen")), "2026-09-18", 10),
    ("stainless-not-yet-at-ninety-days", {"steel": "VG-10"}, _SESS(("2026-06-20", "sharpen")), "2026-09-18", 10),
    ("hone-due-after-two-weeks", {"steel": "VG-10"}, _SESS(("2026-08-01", "sharpen"), ("2026-08-30", "hone")), "2026-09-18", 12),
    ("a-strop-counts-as-a-hone", {"steel": "VG-10"}, _SESS(("2026-08-01", "sharpen"), ("2026-09-10", "strop")), "2026-09-18", 12),
    ("forty-cooks-bring-it-forward", {"steel": "SG2"}, _SESS(("2026-08-01", "sharpen"), ("2026-09-15", "hone")), "2026-09-18", 40),
    ("powder-steel-goes-half-a-year", {"steel": "SG2"}, _SESS(("2026-04-01", "sharpen")), "2026-09-18", 5),
    ("unknown-steel-takes-the-default", {"steel": None}, _SESS(("2026-05-20", "sharpen")), "2026-09-18", 0),
    ("bad-dates-are-ignored", {"steel": "VG-10"}, _SESS(("not a date", "sharpen"), ("2026-09-01", "sharpen")), "2026-09-18", 0),
]


# Season (season.py): a produce calendar for the planner and the composer.
IN_SEASON_INPUTS = [
    ("asparagus-in-may", "asparagus", 5, "northern-temperate"),
    ("asparagus-in-november", "asparagus, trimmed", 11, "northern-temperate"),
    ("asparagus-in-november-down-under", "asparagus", 11, "southern-temperate"),
    ("anything-in-the-tropics", "asparagus", 11, "tropical"),
    ("cherry-tomatoes-in-august", "cherry tomatoes", 8, "northern-temperate"),
    ("sweet-potato-before-potato", "sweet potatoes", 8, "northern-temperate"),
    ("new-potatoes-in-june", "new potatoes", 6, "northern-temperate"),
    ("wild-leek-before-leek", "wild leeks", 4, "northern-temperate"),
    ("leeks-in-january", "leeks, sliced", 1, "northern-temperate"),
    ("oysters-in-a-month-without-an-r", "oysters", 7, "northern-temperate"),
    ("beef-is-unknown", "beef chuck", 7, "northern-temperate"),
    ("month-zero-is-unknown", "asparagus", 0, "northern-temperate"),
    ("plural-and-preparation-fold", "Strawberries, hulled", 6, "northern-temperate"),
]

_SPRING = [_ing(1, "lb", "asparagus"), _ing(2, "", "leeks"), _ing(1, "lb", "beef chuck"), _ing(1, "", "lemon")]
_AUTUMN = [_ing(1, "", "butternut squash"), _ing(2, "", "apples"), _ing(1, "bunch", "kale"), _ing(1, "pint", "strawberries")]

SEASON_SCORE_INPUTS = [
    ("spring-plate-in-may", _SPRING, 5, "northern-temperate"),
    ("spring-plate-in-october", _SPRING, 10, "northern-temperate"),
    ("autumn-plate-in-october", _AUTUMN, 10, "northern-temperate"),
    ("autumn-plate-in-april-down-under", _AUTUMN, 4, "southern-temperate"),
    ("empty", [], 5, "northern-temperate"),
]

WHATS_GOOD_INPUTS = [("may", 5, "northern-temperate"), ("october", 10, "northern-temperate"),
                     ("may-down-under", 5, "southern-temperate"), ("month-thirteen", 13, "northern-temperate")]


# Substitutions (substitutions.py): what to use instead, and for whom.
SUB_LOOKUP_INPUTS = [
    ("buttermilk-before-milk", "buttermilk"),
    ("brown-sugar-before-sugar", "packed brown sugar"),
    ("heavy-cream-before-cream", "heavy cream, cold"),
    ("cream-cheese-is-not-cheese", "cream cheese, softened"),
    ("peanut-butter-before-butter", "peanut butter"),
    ("plural-and-preparation-fold", "shallots, minced"),
    ("egg-whites-find-egg", "egg whites"),
    ("panko-before-breadcrumb", "panko breadcrumbs"),
    ("red-wine-before-wine", "dry red wine"),
    ("unknown-is-none", "rutabaga"),
    ("empty-is-none", ""),
    ("stock-is-specific", "chicken stock"),
]

SUB_CONSTRAINT_INPUTS = [
    ("butter-for-a-vegan", "butter", ["vegan"]),
    ("butter-for-nobody-in-particular", "butter", []),
    ("cream-for-a-nut-free-vegan", "heavy cream", ["vegan", "nut_free"]),
    ("flour-for-a-celiac", "all-purpose flour", ["celiac"]),
    ("cornstarch-for-a-celiac", "cornstarch", ["celiac"]),
    ("oyster-sauce-for-a-vegetarian", "oyster sauce", ["vegetarian"]),
    ("wine-for-an-alcohol-free-vegetarian", "white wine", ["alcohol_free", "vegetarian"]),
    ("bacon-for-a-vegan", "bacon", ["vegan"]),
    ("unknown-stays-none", "rutabaga", ["vegan"]),
]

SUB_EQUIPMENT_INPUTS = [
    ("dutch-oven", "6 L Dutch oven"),
    ("stand-mixer", "stand mixer with paddle"),
    ("mandoline", "mandoline"),
    ("cast-iron", "cast iron skillet"),
    ("unknown", "salad spinner"),
]


# The batterie (equipment.py): scale ceilings, missing gear, shared-gear GF risk.
_GOULASH_ROWS = [_ing(2, "lb", "beef chuck, cubed"), _ing(2, "", "onions"), _ing(3, "tbsp", "sweet paprika"),
                 _ing(1, "cup", "beef stock"), _ing(0, "", "salt")]
_LENTIL_ROWS = [_ing(1000, "ml", "vegetable stock"), _ing(200, "g", "red lentils"), _ing(2, "", "carrots")]
_MYSTERY_ROWS = [_ing(1, "lb", "rutabaga, cubed"), _ing(1, "", "rutabaga"), _ing(1, "pinch", "saffron")]

VOLUME_INPUTS = [
    ("goulash-estimates-beef-as-water-and-says-so", _GOULASH_ROWS),
    ("metric-soup-is-complete", _LENTIL_ROWS),
    ("unknown-rows-are-skipped-or-guessed", _MYSTERY_ROWS),
    ("to-taste-only", [_ing(0, "", "salt")]),
    ("empty", []),
    ("honey-by-weight-uses-its-density", [_ing(142, "g", "honey")]),
]

_KIT = [
    {"kind": "pot", "name": "6 L Dutch oven", "capacity_ml": 6000},
    {"kind": "pan", "name": "30 cm skillet", "capacity_ml": 2000},
    {"kind": "pot", "name": "stock pot", "capacity_ml": 12000, "count": 0},
    {"kind": "appliance", "name": "Instant Pot", "capacity_ml": 5700},
    {"kind": "oven", "name": "wall oven", "count": 1},
    {"kind": "burner", "name": "induction hob", "count": 4},
    {"kind": "tool", "name": "colander", "gf_dedicated": True},
    {"kind": "appliance", "name": "toaster"},
    {"kind": "tool", "name": "wooden spoons", "count": 3},
    {"kind": "tool", "name": "bamboo cutting board"},
    {"kind": "knife", "name": "gyuto 240"},
]

CEILING_INPUTS = [
    ("goulash-fits-the-dutch-oven-three-times", _GOULASH_ROWS, _KIT),
    ("a-zero-count-stock-pot-does-not-count", _LENTIL_ROWS, _KIT),
    ("no-vessels-no-ceiling", _GOULASH_ROWS, [{"kind": "oven", "name": "oven"}]),
    ("no-volume-no-ceiling", [_ing(0, "", "salt")], _KIT),
    ("a-small-pan-can-already-be-too-small", _LENTIL_ROWS, [{"kind": "pan", "name": "crepe pan", "capacity_ml": 500}]),
    ("ties-go-to-the-first-vessel", _LENTIL_ROWS,
     [{"kind": "pot", "name": "first", "capacity_ml": 4000}, {"kind": "pot", "name": "second", "capacity_ml": 4000}]),
]

_NEEDS = [
    {"kind": "appliance", "name": "stand mixer", "step_index": 1},
    {"kind": "pot", "min_capacity_ml": 5000, "step_index": 2},
    {"kind": "pot", "min_capacity_ml": 10000, "step_index": 2},
    {"kind": "oven", "step_index": 3},
    {"kind": "tool", "name": "mandoline", "step_index": 0},
    {"kind": "tool", "name": "cutting board", "step_index": 0},
    {"kind": "knife", "name": "gyuto"},
    {"kind": "appliance", "name": "instant pot"},
]

MISSING_EQUIPMENT_INPUTS = [
    ("what-the-kitchen-lacks", _NEEDS, _KIT),
    ("an-empty-kitchen-lacks-everything", _NEEDS[:3], []),
    ("no-needs", [], _KIT),
    ("names-match-either-way-round", [{"kind": "tool", "name": "board"}, {"kind": "tool", "name": "bamboo cutting board, large"}], _KIT),
]

_GF_NEEDS = [
    {"kind": "appliance", "name": "toaster", "step_index": 2},
    {"kind": "tool", "name": "colander", "step_index": 4},
    {"kind": "tool", "name": "wooden spoon", "step_index": 1},
    {"kind": "tool", "name": "cutting board", "step_index": 0},
    {"kind": "pot", "name": "dutch oven", "step_index": 3},
    {"kind": "tool", "name": "mandoline", "step_index": 5},
]

CROSS_INPUTS = [
    ("shared-toaster-spoon-and-board-flag-the-dedicated-colander-does-not", _GF_NEEDS, _KIT),
    ("everything-dedicated", _GF_NEEDS,
     [{"kind": "appliance", "name": "toaster", "gf_dedicated": True}, {"kind": "tool", "name": "colander", "gf_dedicated": True},
      {"kind": "tool", "name": "wooden spoon", "gf_dedicated": True}, {"kind": "tool", "name": "cutting board", "gf_dedicated": True}]),
    ("missing-gear-is-not-a-contamination-risk", _GF_NEEDS, []),
    # The two the gf-reference card names in its own words and no code list knew:
    # "Shared grill grates: scrub hot or use foil if breaded/marinated gluten food was
    # cooked on them" and "Serving utensils: keep separate so gluten-eating guests don't
    # double-dip GF dishes."
    ("a-shared-grill-grate-is-a-risk",
     [{"kind": "appliance", "name": "grill", "step_index": 2}],
     [{"kind": "appliance", "name": "gas grill", "count": 1}]),
    ("a-shared-serving-spoon-is-a-risk",
     [{"kind": "tool", "name": "serving spoon", "step_index": 4}],
     [{"kind": "tool", "name": "serving spoon", "count": 2}]),
    ("a-dedicated-grill-is-not",
     [{"kind": "appliance", "name": "grill", "step_index": 2}],
     [{"kind": "appliance", "name": "gas grill", "count": 1, "gf_dedicated": True}]),
    # The list is compared against a *normalised* key, which singularises, and "tongs"
    # was stored as the plural — so the one term naming the classic double-dip utensil
    # never matched its own name. "grill tongs" warned, because "grill" is on the list
    # too, so the gap only ever showed on the bare word.
    ("shared-tongs-are-a-risk",
     [{"kind": "tool", "name": "tongs", "step_index": 1}],
     [{"kind": "tool", "name": "tongs", "count": 1}]),
]


# Menu grammar (menu_grammar.py): what a dish is, and whether a menu holds together.
def _dish(slug, title, category, ingredients, steps, gf=True, make_ahead=None):
    d = {"slug": slug, "title": title, "category": category, "gf": gf,
         "ingredients": [{"amount": 1, "unit": "", "name": n} for n in ingredients],
         "steps": [{"text": t} for t in steps]}
    if make_ahead is not None:
        d["make_ahead"] = make_ahead
    return d


_D_GOULASH = _dish("goulash", "Goulash", "Entrées", ["beef chuck, cubed", "onions", "beef stock"],
                   ["Brown the beef in batches.", "Add onions and paprika, cover and simmer 2 hours."])
_D_SALMON = _dish("salmon-mango", "Salmon with Mango Salsa", "Entrées", ["salmon fillets", "mango"],
                  ["Roast at 220°C for 12 minutes."])
_D_PANCAKES = _dish("pancakes", "Pancakes", "Breakfast", ["all-purpose flour", "milk", "eggs", "butter"],
                    ["Whisk the batter.", "Cook on a hot griddle until bubbles form."], gf=False)
_D_SALAD = _dish("cucumber-salad-thai", "Thai Cucumber Salad", "Salads", ["cucumbers", "peanuts", "lime juice"],
                 ["Slice the cucumbers.", "Chill for 30 minutes."])
_D_SOUP = _dish("lentil-soup", "Lentil Soup", "Soups & Stews", ["red lentils", "chicken stock", "carrots"],
                ["Simmer 25 minutes."])
_D_TOFU = _dish("stirfry", "Tofu Stir-fry", "Entrées", ["firm tofu", "broccoli", "tamari"],
                ["Stir fry the tofu until golden.", "Add the broccoli and stir fry 3 minutes."])
_D_SHRIMP = _dish("shrimp-boil", "Shrimp Boil", "Entrées", ["shrimp", "corn", "potatoes"],
                  ["Boil the potatoes.", "Add the shrimp and boil 3 minutes."])
_D_ROAST_CHICKEN = _dish("roast-chicken", "Roast Chicken", "Entrées", ["whole chicken", "lemon"],
                         ["Roast at 200°C for 75 minutes."])
_D_CAKE = _dish("olive-oil-cake", "Olive Oil Cake", "Baking & Desserts", ["flour", "olive oil", "eggs"],
                ["Bake 40 minutes."], gf=False)
_D_SORBET = _dish("lemon-sorbet", "Lemon Sorbet", "Baking & Desserts", ["lemons", "sugar"],
                  ["Churn and freeze."])
_D_BRAISE_NO_AHEAD = _dish("quick-stew", "Quick Stew", "Entrées", ["lamb", "onions"],
                           ["Simmer 20 minutes."], make_ahead=False)
_D_ROAST_BAKE_TIE = _dish("tie", "Tie", "Entrées", ["pork loin"], ["Roast the loin.", "Bake the crackling."])
_D_STEAK = _dish("steak", "Steak", "Entrées", ["ribeye steak"], ["Sear 3 minutes a side."])
_D_BEEF_SOUP = _dish("beef-soup", "Beef Soup", "Soups & Stews", ["beef shin", "barley"], ["Simmer 3 hours."], gf=False)
_D_FRIED_FISH = _dish("fried-fish", "Fried Fish", "Entrées", ["cod"], ["Fry until golden."])
_D_STEAMED_MUSSELS = _dish("mussels", "Steamed Mussels", "Entrées", ["mussels", "white wine"], ["Steam 5 minutes."])
_D_POACHED_EGG = _dish("poached-egg", "Poached Egg", "Breakfast", ["eggs"], ["Poach 3 minutes."])
#: Marked gluten-free and still naming soy sauce — the dish is fine with GF tamari.
#: The celiac check calls that a `swap`, and the menu grammar has to carry it through
#: rather than flattening it to a warn: a course needing one swapped bottle is not a
#: menu that fails to hold together.
_D_GF_STIRFRY = _dish("gf-stirfry", "Beef Stir-Fry", "Entrées", ["beef", "soy sauce"],
                      ["Stir-fry 5 minutes."])

CLASSIFY_INPUTS = [
    ("goulash-is-braised-beef", _D_GOULASH),
    ("salmon-is-roast-fish", _D_SALMON),
    ("pancakes-have-an-egg-protein-and-no-technique", _D_PANCAKES),
    ("a-chilled-salad-is-raw", _D_SALAD),
    ("stock-does-not-name-the-protein", _D_SOUP),
    ("tofu-is-a-legume-and-a-stir-fry", _D_TOFU),
    ("shrimp-are-shellfish-and-boiled", _D_SHRIMP),
    ("make-ahead-override-wins", _D_BRAISE_NO_AHEAD),
    ("ties-go-to-list-order", _D_ROAST_BAKE_TIE),
    ("seared-steak-is-fried-beef", _D_STEAK),
]


# A GF-ticked dish whose gluten is only in the method. `check` rebuilt the recipe dict
# by hand and left `steps` out, so this scored a clean menu for a celiac while
# `evaluate_for_diners` on the very same dict said `swap`.
_D_DREDGED = _dish("dredged-braise", "Dredged Braise", "Entrées",
                   ["beef chuck", "butter"],
                   ["Dredge the beef in flour and brown it.", "Simmer for two hours."])


def _course(slot_type, portion, dish):
    return {"slot": {"type": slot_type, "portion": portion}, "recipe": dish}


CHECK_INPUTS = [
    ("clean-three-courses",
     [_course("salad", "small", _D_SALAD), _course("fish", "small", _D_SALMON), _course("main", "half", _D_GOULASH)],
     [], {"ovens": 1, "burners": 4}, "none"),
    ("gluten-in-the-method-is-a-constraint-issue",
     [_course("main", "full", _D_DREDGED)],
     [{"name": "Anna", "constraints": ["celiac"]}], {}, "none"),
    ("dessert-in-a-soup-slot",
     [_course("soup", "cup", _D_CAKE), _course("main", "full", _D_GOULASH)], [], {}, "none"),
    ("beef-twice",
     [_course("soup", "cup", _D_BEEF_SOUP), _course("main", "full", _D_GOULASH), _course("dessert", "small", _D_SORBET)],
     [], {}, "none"),
    ("two-roasts-in-a-row-with-one-oven",
     [_course("fish", "small", _D_SALMON), _course("main", "half", _D_ROAST_CHICKEN)], [], {"ovens": 1}, "none"),
    ("two-roasts-with-two-ovens",
     [_course("fish", "small", _D_SALMON), _course("main", "half", _D_ROAST_CHICKEN)], [], {"ovens": 2}, "none"),
    ("a-celiac-swaps-the-soy-sauce",
     [_course("main", "full", _D_GF_STIRFRY), _course("dessert", "small", _D_SORBET)],
     [{"name": "A", "constraints": ["celiac"]}], {}, "none"),
    ("a-celiac-fails-the-cake",
     [_course("main", "full", _D_GOULASH), _course("dessert", "small", _D_CAKE)],
     [{"name": "A", "constraints": ["celiac"]}], {}, "none"),
    ("a-vegetarian-and-a-celiac",
     [_course("appetizer", "small", _D_SOUP), _course("main", "full", _D_TOFU), _course("dessert", "small", _D_SORBET)],
     [{"name": "A", "constraints": ["celiac"]}, {"name": "B", "constraints": ["vegetarian"]}], {}, "none"),
    ("mostly-make-ahead-not-met",
     [_course("fish", "small", _D_SALMON), _course("main", "full", _D_STEAK)], [], {}, "mostly"),
    ("mostly-make-ahead-met",
     [_course("salad", "small", _D_SALAD), _course("main", "full", _D_GOULASH), _course("dessert", "small", _D_SORBET)],
     [], {}, "mostly"),
    ("five-hob-courses-with-four-burners",
     [_course("appetizer", "small", _D_POACHED_EGG), _course("soup", "cup", _D_SOUP),
      _course("fish", "small", _D_STEAMED_MUSSELS), _course("main", "half", _D_FRIED_FISH),
      _course("cheese", "small", _D_SHRIMP)], [], {"burners": 4}, "none"),
    ("empty-menu-scores-full", [], [{"name": "A", "constraints": ["celiac"]}], {}, "mostly"),
    ("shrimp-in-the-fish-slot-is-fine-a-steak-is-not",
     [_course("fish", "small", _D_SHRIMP), _course("fish", "small", _D_STEAK)], [], {"ovens": 1}, "none"),
]

SERVINGS_INPUTS = [
    ("a-bite-for-eight", "bite", 8), ("a-cup-for-eight", "cup", 8), ("small-for-six", "small", 6),
    ("half-for-eight", "half", 8), ("full-for-three", "full", 3), ("nobody", "bite", 0),
    ("small-for-one", "small", 1), ("bite-for-twenty", "bite", 20),
]


def _check_out(result: dict) -> dict:
    return {"score": result["score"],
            "issues": [{k: v for k, v in i.items() if k != "message"} for i in result["issues"]],
            "courses": result["courses"]}


# Weight from volume, baker's percentages, pan scaling (density.py).
TO_GRAMS_INPUTS = [
    ("grams-pass-through", 250, "g", "beef chuck"),
    ("to-taste-is-zero", 0, "tsp", "salt"),
    ("pounds-use-the-household-factor", 2, "lb", "beef chuck, cubed"),
    ("ounces-use-the-household-factor", 4, "oz", "cheddar"),
    ("a-cup-of-flour", 1, "cup", "all-purpose flour, sifted"),
    ("bread-flour-is-denser-than-flour", 1, "cup", "bread flour"),
    ("a-tablespoon-of-olive-oil-is-not-just-oil", 1, "tbsp", "olive oil"),
    ("a-teaspoon-of-kosher-salt-is-lighter-than-salt", 1, "tsp", "kosher salt"),
    ("millilitres-of-milk", 250, "ml", "whole milk"),
    ("honey-is-heavy", 0.5, "cup", "honey"),
    ("brown-sugar-before-sugar", 1, "cup", "packed brown sugar"),
    ("peanut-butter-is-not-butter", 2, "tbsp", "peanut butter"),
    ("an-egg-weighs-fifty-grams", 3, "", "eggs"),
    ("egg-white-before-egg", 2, "", "egg whites"),
    ("a-garlic-clove", 4, "", "garlic cloves, minced"),
    ("cloves-of-garlic", 2, "", "cloves of garlic"),
    ("an-onion", 1, "", "yellow onion, diced"),
    ("mangoes-survive-the-depluraliser", 2, "", "mangoes"),
    ("an-unknown-countable-is-unknown", 1, "", "rutabaga"),
    ("an-unknown-liquid-volume-is-unknown", 1, "cup", "elderflower cordial"),
    ("an-unknown-unit-is-unknown", 1, "pinch", "saffron"),
    ("accents-fold", 100, "ml", "crème fraîche"),
    ("water-by-the-cup", 1.5, "cup", "water"),
]

_DOUGH = [
    {"amount": 500, "unit": "g", "name": "bread flour"},
    {"amount": 350, "unit": "g", "name": "water"},
    {"amount": 10, "unit": "g", "name": "salt"},
    {"amount": 5, "unit": "g", "name": "instant yeast"},
]
_CUP_DOUGH = [
    {"amount": 3, "unit": "cup", "name": "all-purpose flour"},
    {"amount": 1, "unit": "cup", "name": "milk"},
    {"amount": 2, "unit": "", "name": "eggs"},
    {"amount": 4, "unit": "tbsp", "name": "butter, melted"},
    {"amount": 2, "unit": "tbsp", "name": "sugar"},
    {"amount": 0, "unit": "", "name": "salt"},
]
_TWO_FLOURS = [
    {"amount": 400, "unit": "g", "name": "bread flour"},
    {"amount": 100, "unit": "g", "name": "whole wheat flour"},
    {"amount": 375, "unit": "g", "name": "water"},
    {"amount": 1, "unit": "cup", "name": "elderflower cordial"},
]
_NO_FLOUR = [{"amount": 2, "unit": "", "name": "eggs"}, {"amount": 100, "unit": "ml", "name": "milk"}]
_FLOUR_UNKNOWN = [{"amount": 3, "unit": "handful", "name": "flour"}, {"amount": 200, "unit": "g", "name": "water"}]

BAKERS_INPUTS = [
    ("a-lean-dough-at-seventy-percent", _DOUGH),
    ("cups-and-eggs-become-grams-first", _CUP_DOUGH),
    ("two-flours-sum-and-an-unknown-row-is-null", _TWO_FLOURS),
    ("no-flour-is-not-a-formula", _NO_FLOUR),
    ("flour-in-an-unknown-unit-is-not-a-formula", _FLOUR_UNKNOWN),
]

PAN_INPUTS = [
    ("round-20-to-round-23", {"shape": "round", "diameter_cm": 20}, {"shape": "round", "diameter_cm": 23}),
    ("round-23-to-round-20", {"shape": "round", "diameter_cm": 23}, {"shape": "round", "diameter_cm": 20}),
    ("square-20-to-round-23", {"shape": "square", "side_cm": 20}, {"shape": "round", "diameter_cm": 23}),
    ("rectangle-to-square", {"shape": "rectangle", "width_cm": 23, "length_cm": 33}, {"shape": "square", "side_cm": 20}),
    ("same-pan-is-one", {"shape": "round", "diameter_cm": 20}, {"shape": "round", "diameter_cm": 20}),
]


def _issue_out(issue) -> dict:
    out = {"code": issue.code, "severity": issue.severity}
    if issue.index is not None:
        out["index"] = issue.index
    return out


def _lines(spec):
    return [ShoppingLine(name=n, amount=a, unit=u, to_taste=a == 0, recipes=[r])
            for n, a, u, r in spec]


def _line_out(ln: ShoppingLine) -> dict:
    return {
        "name": ln.name, "amount": ln.amount, "unit": ln.unit,
        "display": ln.display, "to_taste": ln.to_taste,
        "recipes": ln.recipes, "check_gluten": ln.check_gluten,
        "aisle": classify_aisle(ln.name),
    }


# (id, amount, unit, system). The lens over a scaled amount: household conversions,
# and the imperial side picks the measure a cook reaches for.
CONVERT_AMOUNT_INPUTS = [
    ("a cup is 240 ml", 1, "cup", "metric"),
    ("three-quarter cup is 180 ml", 0.75, "cup", "metric"),
    ("two tablespoons are 30 ml", 2, "tbsp", "metric"),
    ("a teaspoon is 5 ml", 1, "tsp", "metric"),
    ("a pound is the household 450 g", 1, "lb", "metric"),
    ("two pounds round to the nearest 5 g", 2, "lb", "metric"),
    ("eight ounces land on 225 g after rounding", 8, "oz", "metric"),
    ("metric stays metric", 250, "g", "metric"),
    ("100 g reads as ounces", 100, "g", "imperial"),
    ("500 g reads as a pound and an eighth", 500, "g", "imperial"),
    ("450 g is exactly a pound", 450, "g", "imperial"),
    ("250 ml is about a cup", 250, "ml", "imperial"),
    ("100 ml is three-eighths of a cup", 100, "ml", "imperial"),
    ("60 ml is a quarter cup, not four tablespoons", 60, "ml", "imperial"),
    ("30 ml is two tablespoons", 30, "ml", "imperial"),
    ("10 ml is two teaspoons", 10, "ml", "imperial"),
    ("imperial stays imperial", 1.5, "cup", "imperial"),
    ("a count is a count in any system", 3, "", "metric"),
    ("to taste never converts", 0, "cup", "metric"),
    ("the recipe's own units pass through", 0.5, "cup", "recipe"),
]


def build() -> dict[str, dict]:
    out: dict[str, dict] = {}

    out["scaling.convert_amount"] = {
        "version": 1, "function": "convert_amount",
        "note": "Metric/imperial reading lens over a scaled amount. Household factors: 240 ml/cup, 15/tbsp, 5/tsp, 450 g/lb, 28 g/oz. Display goes through format_amount.",
        "tolerance": 0.001,
        "cases": [
            {"id": i, "args": {"amount": a, "unit": u, "system": sys},
             "expect": {"amount": convert_amount(a, u, sys)[0], "unit": convert_amount(a, u, sys)[1],
                        "display": convert_display(a, u, sys)}}
            for i, a, u, sys in CONVERT_AMOUNT_INPUTS
        ],
    }

    out["scaling.format_amount"] = {
        "version": 1, "function": "format_amount",
        "note": "CLAUDE.md §8. Kitchen fractions as unicode glyphs; 0.75 is a bug, ¾ is correct.",
        "cases": [
            {"id": i, "args": {"value": v, "unit": u}, "expect": format_amount(v, u)}
            for i, v, u in FORMAT_AMOUNT_INPUTS
        ],
    }

    out["scaling.format_amount_nonfinite"] = {
        "version": 1, "function": "format_amount",
        "note": ("`value` is a token, not a number: JSON has no NaN or Infinity. "
                 "Map \"nan\"/\"inf\"/\"-inf\" to the language's own constant before calling. "
                 "The answer is `?` and deliberately not the em dash, which means "
                 "\"to taste\" — an instruction a cook would follow."),
        "cases": [
            {"id": i, "args": {"value": token, "unit": u}, "expect": format_amount(NONFINITE[token], u)}
            for i, token, u in FORMAT_AMOUNT_NONFINITE_INPUTS
        ],
    }

    out["shopping.normalise_name"] = {
        "version": 1, "function": "normalise_name",
        "note": "The merge key: everything before the first comma, folded and de-pluralised.",
        "cases": [
            {"id": i, "args": {"name": n}, "expect": normalise_name(n)}
            for i, n in NORMALISE_NAME_INPUTS
        ],
    }

    out["shopping.check_gluten"] = {
        "version": 1, "function": "check_gluten",
        "note": "GF is load-bearing (CLAUDE.md §1). A missing term here is a bad week.",
        "cases": [
            {"id": i, "args": {"name": n},
             "expect": ShoppingLine(name=n, amount=1, unit="tbsp").check_gluten}
            for i, n in CHECK_GLUTEN_INPUTS
        ],
    }

    out["aisles.classify_aisle"] = {
        "version": 1, "function": "classify_aisle",
        "note": "Wrong aisle is worse than no aisle, so anything unknown must stay 'Other'.",
        "cases": [
            {"id": i, "args": {"name": n}, "expect": classify_aisle(n)}
            for i, n in CLASSIFY_AISLE_INPUTS
        ],
    }

    out["aisles.aisle_rank"] = {
        "version": 1, "function": "aisle_rank",
        "note": "Walking order: fresh edges first, frozen last, unknown after everything.",
        "cases": [
            {"id": a.lower().replace(" ", "-").replace("&", "and"),
             "args": {"aisle": a}, "expect": aisle_rank(a)}
            for a in ["Produce", "Meat & fish", "Dairy & eggs", "Bakery", "Pantry",
                      "Herbs & spices", "Frozen", "Other", "nonsense"]
        ],
    }

    out["shopping.merge_lines"] = {
        "version": 1, "function": "merge_lines",
        "note": "Adding a second recipe must ADD to a line, never replace it.",
        "tolerance": 0.001,
        "cases": [
            {"id": i,
             "args": {"lines": [{"name": n, "amount": a, "unit": u, "recipe": r}
                                for n, a, u, r in spec]},
             "expect": [_line_out(ln) for ln in merge_lines(_lines(spec))]}
            for i, spec in MERGE_INPUTS
        ],
    }

    out["ingredients.strip_diacritics"] = {
        "version": 1, "function": "strip_diacritics",
        "note": "Parsing folds harder than the shopping list does: cedilla forms are "
                "mapped to comma-below first, and ß becomes ss (NFKD leaves it alone).",
        "cases": [
            {"id": i, "args": {"text": t}, "expect": strip_diacritics(t)}
            for i, t in STRIP_DIACRITICS_INPUTS
        ],
    }

    out["ingredients.normalise_spoken"] = {
        "version": 1, "function": "normalise_spoken",
        "note": "Rewrites a dictated line into the English-canonical form the core "
                "parser reads. Ingredient NAMES are never translated.",
        "cases": [
            {"id": i, "args": {"text": t, "lang": lang},
             "expect": normalise_spoken(t, lang)}
            for i, t, lang in NORMALISE_SPOKEN_INPUTS
        ],
    }

    out["ingredients.parse_ingredient"] = {
        "version": 1, "function": "parse_ingredient",
        "note": "amount 0 means to taste (CLAUDE.md §5) — an em dash that never scales.",
        "tolerance": 0.0001,
        "cases": [
            {"id": i, "args": {"line": line, "lang": lang, "spoken": spoken},
             "expect": parse_ingredient(line, lang=lang, spoken=spoken)}
            for i, line, lang, spoken in PARSE_INPUTS
        ],
    }

    out["passage_import.parse_passage"] = {
        "version": 1, "function": "parse_passage",
        "note": "Pasted or printed recipe text → a draft. Lines are classified; rows come "
                "from parse_ingredient. Nothing here calls a model.",
        "tolerance": 0.0001,
        "cases": [
            {"id": i, "args": {"text": text, "fallback_title": fallback},
             "expect": parse_passage(text, fallback_title=fallback).model_dump()}
            for i, text, fallback in PASSAGE_INPUTS
        ],
    }

    out["ingredients.split_run_on"] = {
        "version": 1, "function": "split_run_on",
        "note": "Speech recognition does not punctuate, so quantities are the boundary. "
                "Without this a dictated recipe lands as a single ingredient.",
        "cases": [
            {"id": i, "args": {"line": line, "lang": lang},
             "expect": split_run_on(line, lang)}
            for i, line, lang in SPLIT_RUN_ON_INPUTS
        ],
    }

    out["ingredients.slugify"] = {
        "version": 1, "function": "slugify",
        "note": "Slugs are the QR contract (CLAUDE.md §5) — generated once, never renamed.",
        "cases": [
            {"id": i, "args": {"title": t}, "expect": slugify(t)}
            for i, t in SLUGIFY_INPUTS
        ],
    }

    out["ingredients.match_category"] = {
        "version": 1, "function": "match_category",
        "note": "French 'entrée' is a starter; the English category 'Entrées' is the "
                "main course. These two must never match each other.",
        "cases": [
            {"id": i, "args": {"spoken": s, "lang": lang},
             "expect": match_category(s, lang)}
            for i, s, lang in MATCH_CATEGORY_INPUTS
        ],
    }

    text_cases = []
    for ident, spec in MERGE_INPUTS[-2:]:
        merged = merge_lines(_lines(spec))
        text_cases.append({
            "id": f"{ident}-plain",
            "args": {"lines": [{"name": n, "amount": a, "unit": u, "recipe": r}
                               for n, a, u, r in spec], "group_by_aisle": False},
            "expect": as_text(merged),
        })
        grouped = sorted(merged, key=lambda ln: aisle_rank(classify_aisle(ln.name)))
        text_cases.append({
            "id": f"{ident}-by-aisle",
            "args": {"lines": [{"name": n, "amount": a, "unit": u, "recipe": r}
                               for n, a, u, r in spec], "group_by_aisle": True},
            "expect": as_text(grouped, group_by=lambda ln: classify_aisle(ln.name)),
        })
    out["shopping.as_text"] = {
        "version": 1, "function": "as_text",
        "note": "List apps split pasted text on newlines, so one item per line is the contract.",
        "cases": text_cases,
    }

    out["orchestrate.plan"] = {
        "version": 1, "function": "orchestrate",
        "note": "Recipes end together; offsets are negative seconds before plating, sorted by start then recipe order then step.",
        "cases": [
            {"id": i, "args": {"recipes": recipes, "default_seconds": default},
             "expect": orchestrate(recipes, default)}
            for i, recipes, default in ORCHESTRATE_INPUTS
        ],
    }

    out["orchestrate.current_entry"] = {
        "version": 1, "function": "current_entry",
        "note": "Which entry should be underway; -1 before the first one starts.",
        "cases": [
            {"id": i, "args": {"recipes": recipes, "target_ms": target, "now_ms": now},
             "expect": current_entry(orchestrate(recipes), target, now)}
            for i, recipes, target, now in CURRENT_ENTRY_INPUTS
        ],
    }

    out["knives.steel_family"] = {
        "version": 1, "function": "steel_family",
        "note": "Free-text steel to a family that sets the sharpening interval.",
        "cases": [{"id": i, "args": {"steel": s}, "expect": steel_family(s)} for i, s in STEEL_INPUTS],
    }

    out["knives.status"] = {
        "version": 1, "function": "status",
        "note": "Stones by steel interval or cook count; a hone every fortnight; strops count as hones. Reason strings are UI text and not pinned.",
        "cases": [
            {"id": i, "args": {"knife": k, "sessions": s, "today": t, "cooks_since_sharpen": c},
             "expect": {kk: v for kk, v in knife_status(k, s, t, c).items() if kk != "reason"}}
            for i, k, s, t, c in KNIFE_STATUS_INPUTS
        ],
    }

    out["season.in_season"] = {
        "version": 1, "function": "in_season",
        "note": "Northern temperate calendar; southern is six months out; tropical is always in; unknown produce is null.",
        "cases": [
            {"id": i, "args": {"name": n, "month": m, "region": r}, "expect": in_season(n, m, r)}
            for i, n, m, r in IN_SEASON_INPUTS
        ],
    }

    out["season.score"] = {
        "version": 1, "function": "score",
        "note": "In / out / unknown counts over a recipe, with the out-of-season names in recipe order.",
        "cases": [
            {"id": i, "args": {"ingredients": rows, "month": m, "region": r}, "expect": season_score(rows, m, r)}
            for i, rows, m, r in SEASON_SCORE_INPUTS
        ],
    }

    out["season.whats_good"] = {
        "version": 1, "function": "whats_good",
        "note": "Table terms in season this month, in table order.",
        "cases": [
            {"id": i, "args": {"month": m, "region": r}, "expect": whats_good(m, r)}
            for i, m, r in WHATS_GOOD_INPUTS
        ],
    }

    out["substitutions.lookup"] = {
        "version": 1, "function": "lookup",
        "note": "First table term found in the merge key, specific before general; null when unknown.",
        "cases": [
            {"id": i, "args": {"name": n}, "expect": sub_lookup(n)}
            for i, n in SUB_LOOKUP_INPUTS
        ],
    }

    out["substitutions.for_constraints"] = {
        "version": 1, "function": "for_constraints",
        "note": "Options that break any given constraint are dropped; GF is load-bearing (CLAUDE.md §1).",
        "cases": [
            {"id": i, "args": {"name": n, "constraints": cs}, "expect": for_constraints(n, cs)}
            for i, n, cs in SUB_CONSTRAINT_INPUTS
        ],
    }

    out["substitutions.equipment"] = {
        "version": 1, "function": "equipment_lookup",
        "note": "No Dutch oven: a heavy lidded pot and twenty more minutes.",
        "cases": [
            {"id": i, "args": {"name": n}, "expect": equipment_lookup(n)}
            for i, n in SUB_EQUIPMENT_INPUTS
        ],
    }

    out["equipment.recipe_volume_ml"] = {
        "version": 1, "function": "recipe_volume_ml",
        "note": "Volume a recipe occupies; weights with no density count as water and mark the total incomplete.",
        "tolerance": 0.05,
        "cases": [
            {"id": i, "args": {"ingredients": rows}, "expect": recipe_volume_ml(rows)}
            for i, rows in VOLUME_INPUTS
        ],
    }

    out["equipment.scale_ceiling"] = {
        "version": 1, "function": "scale_ceiling",
        "note": "Largest vessel × 0.8 headroom over the recipe volume, rounded down to one decimal; null without a vessel or a volume.",
        "tolerance": 0.05,
        "cases": [
            {"id": i, "args": {"ingredients": rows, "inventory": inv}, "expect": scale_ceiling(rows, inv)}
            for i, rows, inv in CEILING_INPUTS
        ],
    }

    out["equipment.missing_equipment"] = {
        "version": 1, "function": "missing_equipment",
        "note": "Needs nothing in the inventory satisfies: same kind, a count, a name that contains or is contained, enough capacity.",
        "cases": [
            {"id": i, "args": {"needs": needs, "inventory": inv}, "expect": missing_equipment(needs, inv)}
            for i, needs, inv in MISSING_EQUIPMENT_INPUTS
        ],
    }

    out["equipment.cross_contamination"] = {
        "version": 1, "function": "cross_contamination",
        "note": "GF is load-bearing (CLAUDE.md §1): a need met only by shared crumb-keeping gear is flagged with its step.",
        "cases": [
            {"id": i, "args": {"needs": needs, "inventory": inv}, "expect": cross_contamination(needs, inv)}
            for i, needs, inv in CROSS_INPUTS
        ],
    }

    out["menu_grammar.classify"] = {
        "version": 1, "function": "classify",
        "note": "Protein from the first matching ingredient (stocks and sauces skipped); technique by most step hits, ties to list order.",
        "cases": [
            {"id": i, "args": {"recipe": d}, "expect": classify(d)}
            for i, d in CLASSIFY_INPUTS
        ],
    }

    out["menu_grammar.check"] = {
        "version": 1, "function": "check",
        "note": "Issues (code/severity/index; messages are UI text) and a 0–100 score: fail −40, warn −10.",
        "cases": [
            {"id": i, "args": {"courses": courses, "diners": diners, "equipment": eq, "make_ahead": ma},
             "expect": _check_out(check_menu(courses, diners, eq, ma))}
            for i, courses, diners, eq, ma in CHECK_INPUTS
        ],
    }

    out["menu_grammar.servings_for"] = {
        "version": 1, "function": "servings_for",
        "note": "Base servings a slot needs for a table: diners × portion factor, half-up, at least one.",
        "cases": [
            {"id": i, "args": {"portion": p, "diners": n}, "expect": servings_for(p, n)}
            for i, p, n in SERVINGS_INPUTS
        ],
    }

    out["gf_audit.scan_ingredients"] = {
        "version": 1, "function": "scan_ingredients",
        "note": "GF is load-bearing (CLAUDE.md §1). Rule regexes are the contract; a claim clears only what it stands beside; every rule a distinct word trips is reported.",
        "cases": [
            {"id": i, "args": {"ingredients": ings}, "expect": scan_ingredients(ings)}
            for i, ings in GF_SCAN_INPUTS
        ],
    }

    # The one table in this module that is transcribed rather than computed: Python has
    # no `\p{Default_Ignorable_Code_Point}` and `unicodedata` does not expose it, so the
    # ranges are written out. Both clients *do* have the property natively, so pinning
    # every range boundary and its two neighbours makes their native implementations the
    # thing that proves the transcription — which is the only reason a hand-written
    # Unicode table is allowed in a module where GF is load-bearing (CLAUDE.md §1).
    _boundaries = sorted({
        cp
        for lo, hi in IGNORABLE
        for edge in (lo, hi)
        for cp in (edge - 1, edge, edge + 1)
        if 0 <= cp <= 0x10FFFF
    })
    # …plus the characters the three engines actually disagreed about, and a control
    # range Python's `\s` collapses and JavaScript's does not.
    _extra = [
        0x0041, 0x0061, 0x0020, 0x0009, 0x000A, 0x001C, 0x001F, 0x007F, 0x0085, 0x009F,
        0x00A0, 0x1680, 0x2028, 0x2029, 0x3000, 0x0301, 0x00E9, 0x4E00,
    ]
    out["gf_audit.is_separator"] = {
        "version": 1, "function": "is_separator",
        "note": ("Whether a character breaks a word: Default_Ignorable_Code_Point, a "
                 "control, or whitespace. Python transcribes the Unicode ranges; the "
                 "clients ask Unicode directly, so this fixture is what checks the "
                 "transcription. An invisible letter has hidden gluten three times."),
        "cases": [
            {"id": f"U+{cp:04X}", "args": {"code_point": cp}, "expect": is_separator(chr(cp))}
            for cp in sorted(set(_boundaries) | set(_extra))
        ],
    }

    out["gf_audit.scanned"] = {
        "version": 1, "function": "scanned",
        "note": ("What ran, over how much, and what it found. `scan_ingredients` returns [] "
                 "for a clean recipe and [] for no recipe at all; a screen cannot tell "
                 "\"eighteen rules over eleven rows, nothing found\" from \"nothing ran\"."),
        "cases": [
            {"id": i, "args": {"ingredients": ings, "steps": steps},
             "expect": scanned(ings, steps)}
            for i, ings, steps in GF_SCANNED_INPUTS
        ],
    }

    out["constraints.evaluate"] = {
        "version": 1, "function": "evaluate",
        "note": "Who is eating. Issues in constraint order then ingredient order; celiac reuses the audit; clearing terms first.",
        "cases": [
            {"id": i, "args": {"recipe": recipe, "constraints": cs},
             "expect": evaluate_constraints(recipe, cs)}
            for i, recipe, cs in CONSTRAINT_INPUTS
        ],
    }

    out["density.to_grams"] = {
        "version": 1, "function": "to_grams",
        "note": "Weight from volume or count via the density and piece tables; null when unknown. Display goes through format_amount.",
        "tolerance": 0.01,
        "cases": [
            {"id": i, "args": {"amount": a, "unit": u, "name": n},
             "expect": {"grams": to_grams(a, u, n), "display": grams_display(a, u, n)}}
            for i, a, u, n in TO_GRAMS_INPUTS
        ],
    }

    out["density.bakers_percent"] = {
        "version": 1, "function": "bakers_percent",
        "note": "Flour is 100%; hydration counts water, milk, buttermilk, beer, juice, stock, broth. Half-up rounding to one decimal.",
        "tolerance": 0.05,
        "cases": [
            {"id": i, "args": {"ingredients": ings}, "expect": bakers_percent(ings)}
            for i, ings in BAKERS_INPUTS
        ],
    }

    out["density.pan_factor"] = {
        "version": 1, "function": "pan_factor",
        "note": "Area ratio between tins, two decimals, half-up.",
        "tolerance": 0.005,
        "cases": [
            {"id": i, "args": {"from": a, "to": b}, "expect": pan_factor(a, b)}
            for i, a, b in PAN_INPUTS
        ],
    }

    out["pantry.missing_ingredients"] = {
        "version": 1, "function": "missing_ingredients",
        "note": "Keys of measured ingredients the pantry does not cover, recipe order, once each. To-taste is on hand.",
        "cases": [
            {"id": i, "args": {"ingredients": ings, "pantry": pantry},
             "expect": missing_ingredients(ings, pantry)}
            for i, ings, pantry in MISSING_INPUTS
        ],
    }

    out["pantry.rank_recipes"] = {
        "version": 1, "function": "rank_recipes",
        "note": "Fewest missing first, then title; reference cards are not meals; max_missing filters.",
        "cases": [
            {"id": i, "args": {"recipes": recipes, "pantry": pantry, "max_missing": mm},
             "expect": rank_recipes(recipes, pantry, mm)}
            for i, recipes, pantry, mm in RANK_INPUTS
        ],
    }

    out["menu_structure.default_structure"] = {
        "version": 1, "function": "default_structure",
        "note": "Classical service for an n-course menu; portions are part of the structure.",
        "cases": [
            {"id": f"{n}-courses", "args": {"n": n},
             "expect": [s.to_dict() for s in default_structure(n)]}
            for n in DEFAULT_STRUCTURE_INPUTS
        ],
    }

    out["menu_structure.portion_for"] = {
        "version": 1, "function": "portion_for",
        "note": "An amuse is one bite whatever the menu; a soup at seven courses is a cup.",
        "tolerance": 0.001,
        "cases": [
            {"id": i, "args": {"type": t, "n": n},
             "expect": {"portion": portion_for(t, n),
                        "factor": portion_factor(portion_for(t, n))}}
            for i, t, n in PORTION_INPUTS
        ],
    }

    out["menu_structure.quantify"] = {
        "version": 1, "function": "quantify",
        "note": "Per-type counts from the steppers become the ordered slot list; labels key by type or type#k.",
        "cases": [
            {"id": i, "args": {"n": n, "counts": counts, "labels": labels},
             "expect": [s.to_dict() for s in quantify(n, counts, labels)]}
            for i, n, counts, labels in QUANTIFY_INPUTS
        ],
    }

    out["menu_structure.validate"] = {
        "version": 1, "function": "validate",
        "note": "Issues, not refusals, so a screen can point at the stepper. Messages are UI text and not pinned.",
        "cases": [
            {"id": i, "args": {"n": n, "slots": [{"type": t} for t in types]},
             "expect": [_issue_out(x) for x in validate(n, slots_from([{"type": t} for t in types]))]}
            for i, n, types in VALIDATE_INPUTS
        ],
    }

    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="exit non-zero if the committed fixtures are stale")
    args = ap.parse_args()

    FIXTURES.mkdir(parents=True, exist_ok=True)
    stale = []
    for name, payload in build().items():
        path = FIXTURES / f"{name}.json"
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8")

    if args.check:
        if stale:
            print("Stale fixtures — run python api/scripts/dump_fixtures.py:", file=sys.stderr)
            for name in stale:
                print(f"  {name}", file=sys.stderr)
            return 1
        print("fixtures up to date")
        return 0

    total = sum(len(p["cases"]) for p in build().values())
    print(f"wrote {len(build())} fixture files, {total} cases → {FIXTURES}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
