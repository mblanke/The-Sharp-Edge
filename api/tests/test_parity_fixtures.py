"""The Python side of the cross-language parity contract.

These tests are deliberately thin — the fixtures were generated *from* this code, so
green here mostly proves the generator is honest and nobody hand-edited a JSON file.
The fixtures earn their keep in ios/TheSharpEdgeTests, where the same cases are the
specification for a Swift implementation that has no server to fall back on.

The one test with real teeth on this side is the last: a fixture file no suite reads
is worse than no fixture at all, because it looks like coverage.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from app.services.aisles import aisle_rank, classify_aisle
from app.services.ingredients import (
    match_category,
    normalise_spoken,
    parse_ingredient,
    slugify,
    split_run_on,
    strip_diacritics,
)
from app.services.menu_structure import (
    default_structure,
    portion_factor,
    portion_for,
    quantify,
    slots_from,
    validate,
)
from app.services.constraints import evaluate as evaluate_constraints
from app.services.density import bakers_percent, grams_display, pan_factor, to_grams
from app.services.equipment import (
    cross_contamination,
    missing_equipment,
    recipe_volume_ml,
    scale_ceiling,
)
from app.services.gf_audit import is_separator, scan_ingredients, scanned
from app.services.knives import status as knife_status
from app.services.knives import steel_family
from app.services.orchestrate import current_entry, orchestrate
from app.services.menu_grammar import check as check_menu
from app.services.menu_grammar import classify, servings_for
from app.services.pantry import missing_ingredients, rank_recipes
from app.services.scaling import convert_amount, convert_display, format_amount
from app.services.season import in_season, whats_good
from app.services.season import score as season_score
from app.services.shopping import ShoppingLine, as_text, merge_lines, normalise_name
from app.services.substitutions import equipment_lookup, for_constraints
from app.services.substitutions import lookup as sub_lookup
from app.services.tile import tile_seed
from tests.fixtures import all_fixture_names, cases, load

REPO = Path(__file__).resolve().parents[2]

#: Every fixture file must be listed here AND consumed by a test below.
CONSUMED = {
    "scaling.format_amount",
    "scaling.format_amount_nonfinite",
    "scaling.convert_amount",
    "shopping.normalise_name",
    "shopping.check_gluten",
    "shopping.merge_lines",
    "shopping.as_text",
    "aisles.classify_aisle",
    "aisles.aisle_rank",
    "ingredients.strip_diacritics",
    "ingredients.normalise_spoken",
    "ingredients.parse_ingredient",
    "passage_import.parse_passage",
    "ingredients.split_run_on",
    "ingredients.slugify",
    "ingredients.match_category",
    "menu_structure.default_structure",
    "menu_structure.portion_for",
    "menu_structure.quantify",
    "menu_structure.validate",
    "pantry.missing_ingredients",
    "pantry.rank_recipes",
    "density.to_grams",
    "density.bakers_percent",
    "density.pan_factor",
    "gf_audit.scan_ingredients",
    "gf_audit.scanned",
    "gf_audit.is_separator",
    "constraints.evaluate",
    "tile.tileSeed",
    "menu_grammar.classify",
    "menu_grammar.check",
    "menu_grammar.servings_for",
    "equipment.recipe_volume_ml",
    "equipment.scale_ceiling",
    "equipment.missing_equipment",
    "equipment.cross_contamination",
    "substitutions.lookup",
    "substitutions.for_constraints",
    "substitutions.equipment",
    "season.in_season",
    "season.score",
    "season.whats_good",
    "knives.steel_family",
    "knives.status",
    "orchestrate.plan",
    "orchestrate.current_entry",
}


# ------------------------------------------------------------- orchestrate


@pytest.mark.parametrize("case_id,args,expect", cases("orchestrate.plan"))
def test_orchestrate_matches_fixture(case_id, args, expect):
    assert orchestrate(args["recipes"], args["default_seconds"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("orchestrate.current_entry"))
def test_current_entry_matches_fixture(case_id, args, expect):
    assert current_entry(orchestrate(args["recipes"]), args["target_ms"], args["now_ms"]) == expect


# ------------------------------------------------------------------ knives


@pytest.mark.parametrize("case_id,args,expect", cases("knives.steel_family"))
def test_steel_family_matches_fixture(case_id, args, expect):
    assert steel_family(args["steel"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("knives.status"))
def test_knife_status_matches_fixture(case_id, args, expect):
    got = knife_status(args["knife"], args["sessions"], args["today"], args["cooks_since_sharpen"])
    assert {k: v for k, v in got.items() if k != "reason"} == expect


# ------------------------------------------------------------------ season


@pytest.mark.parametrize("case_id,args,expect", cases("season.in_season"))
def test_in_season_matches_fixture(case_id, args, expect):
    assert in_season(args["name"], args["month"], args["region"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("season.score"))
def test_season_score_matches_fixture(case_id, args, expect):
    assert season_score(args["ingredients"], args["month"], args["region"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("season.whats_good"))
def test_whats_good_matches_fixture(case_id, args, expect):
    assert whats_good(args["month"], args["region"]) == expect


# ----------------------------------------------------------- substitutions


@pytest.mark.parametrize("case_id,args,expect", cases("substitutions.lookup"))
def test_substitution_lookup_matches_fixture(case_id, args, expect):
    assert sub_lookup(args["name"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("substitutions.for_constraints"))
def test_substitution_for_constraints_matches_fixture(case_id, args, expect):
    assert for_constraints(args["name"], args["constraints"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("substitutions.equipment"))
def test_equipment_substitution_matches_fixture(case_id, args, expect):
    assert equipment_lookup(args["name"]) == expect


# --------------------------------------------------------------- equipment


@pytest.mark.parametrize("case_id,args,expect", cases("equipment.recipe_volume_ml"))
def test_recipe_volume_matches_fixture(case_id, args, expect):
    got = recipe_volume_ml(args["ingredients"])
    assert got["ml"] == pytest.approx(expect["ml"], abs=0.05)
    assert got["complete"] == expect["complete"]


@pytest.mark.parametrize("case_id,args,expect", cases("equipment.scale_ceiling"))
def test_scale_ceiling_matches_fixture(case_id, args, expect):
    got = scale_ceiling(args["ingredients"], args["inventory"])
    for k in ("max_factor", "capacity_ml", "volume_ml"):
        if expect[k] is None:
            assert got[k] is None, (case_id, k)
        else:
            assert got[k] == pytest.approx(expect[k], abs=0.05), (case_id, k)
    assert got["limiting"] == expect["limiting"]
    assert got["complete"] == expect["complete"]


@pytest.mark.parametrize("case_id,args,expect", cases("equipment.missing_equipment"))
def test_missing_equipment_matches_fixture(case_id, args, expect):
    assert missing_equipment(args["needs"], args["inventory"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("equipment.cross_contamination"))
def test_cross_contamination_matches_fixture(case_id, args, expect):
    assert cross_contamination(args["needs"], args["inventory"]) == expect


# ------------------------------------------------------------ menu grammar


@pytest.mark.parametrize("case_id,args,expect", cases("menu_grammar.classify"))
def test_classify_matches_fixture(case_id, args, expect):
    assert classify(args["recipe"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("menu_grammar.check"))
def test_check_menu_matches_fixture(case_id, args, expect):
    got = check_menu(args["courses"], args["diners"], args["equipment"], args["make_ahead"])
    assert got["score"] == expect["score"]
    assert [{k: v for k, v in i.items() if k != "message"} for i in got["issues"]] == expect["issues"]
    assert got["courses"] == expect["courses"]


@pytest.mark.parametrize("case_id,args,expect", cases("menu_grammar.servings_for"))
def test_servings_for_matches_fixture(case_id, args, expect):
    assert servings_for(args["portion"], args["diners"]) == expect


# ------------------------------------------------------------- constraints


@pytest.mark.parametrize("case_id,args,expect", cases("gf_audit.is_separator"))
def test_is_separator_matches_fixture(case_id, args, expect):
    """The one transcribed Unicode table in the gluten path.

    Python has no `\\p{Default_Ignorable_Code_Point}`, so `IGNORABLE` is written out by
    hand. Both clients ask Unicode directly, so it is their native answers — checked
    against these same cases — that prove the transcription.
    """
    assert is_separator(chr(args["code_point"])) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("gf_audit.scan_ingredients"))
def test_scan_ingredients_matches_fixture(case_id, args, expect):
    assert scan_ingredients(args["ingredients"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("constraints.evaluate"))
def test_constraints_evaluate_matches_fixture(case_id, args, expect):
    assert evaluate_constraints(args["recipe"], args["constraints"]) == expect


#: Fixtures whose reference implementation lives in another language and whose Python
#: port is still owed. Named here so the orphan check reports the debt instead of
#: hiding it; writing the port moves the name up into CONSUMED.
PENDING_PORTS: set[str] = set()


@pytest.mark.parametrize("case_id,args,expect", cases("tile.tileSeed"))
def test_tile_seed_matches_the_web_reference(case_id, args, expect):
    assert tile_seed(args["slug"]) == expect


# ----------------------------------------------------------------- density


@pytest.mark.parametrize("case_id,args,expect", cases("density.to_grams"))
def test_to_grams_matches_fixture(case_id, args, expect):
    got = to_grams(args["amount"], args["unit"], args["name"])
    if expect["grams"] is None:
        assert got is None, case_id
    else:
        assert got == pytest.approx(expect["grams"], abs=0.01), case_id
    assert grams_display(args["amount"], args["unit"], args["name"]) == expect["display"]


@pytest.mark.parametrize("case_id,args,expect", cases("density.bakers_percent"))
def test_bakers_percent_matches_fixture(case_id, args, expect):
    assert bakers_percent(args["ingredients"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("density.pan_factor"))
def test_pan_factor_matches_fixture(case_id, args, expect):
    assert pan_factor(args["from"], args["to"]) == pytest.approx(expect, abs=0.005)


# ------------------------------------------------------------------ pantry


@pytest.mark.parametrize("case_id,args,expect", cases("pantry.missing_ingredients"))
def test_missing_ingredients_matches_fixture(case_id, args, expect):
    assert missing_ingredients(args["ingredients"], args["pantry"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("pantry.rank_recipes"))
def test_rank_recipes_matches_fixture(case_id, args, expect):
    assert rank_recipes(args["recipes"], args["pantry"], args["max_missing"]) == expect


# ---------------------------------------------------------- menu structure


@pytest.mark.parametrize("case_id,args,expect", cases("menu_structure.default_structure"))
def test_default_structure_matches_fixture(case_id, args, expect):
    assert [s.to_dict() for s in default_structure(args["n"])] == expect


@pytest.mark.parametrize("case_id,args,expect", cases("menu_structure.portion_for"))
def test_portion_for_matches_fixture(case_id, args, expect):
    portion = portion_for(args["type"], args["n"])
    assert portion == expect["portion"]
    assert portion_factor(portion) == pytest.approx(expect["factor"], abs=0.001)


@pytest.mark.parametrize("case_id,args,expect", cases("menu_structure.quantify"))
def test_quantify_matches_fixture(case_id, args, expect):
    assert [s.to_dict() for s in quantify(args["n"], args["counts"], args["labels"])] == expect


@pytest.mark.parametrize("case_id,args,expect", cases("menu_structure.validate"))
def test_validate_matches_fixture(case_id, args, expect):
    got = validate(args["n"], slots_from(args["slots"]))
    assert [{k: v for k, v in i.to_dict().items() if k != "message"} for i in got] == expect


def _lines(specs):
    return [ShoppingLine(name=s["name"], amount=s["amount"], unit=s["unit"],
                         to_taste=s["amount"] == 0, recipes=[s["recipe"]])
            for s in specs]


@pytest.mark.parametrize("case_id,args,expect", cases("scaling.convert_amount"))
def test_convert_amount_matches_fixture(case_id, args, expect):
    amount, unit = convert_amount(args["amount"], args["unit"], args["system"])
    assert abs(amount - expect["amount"]) < 0.001, case_id
    assert unit == expect["unit"], case_id
    assert convert_display(args["amount"], args["unit"], args["system"]) == expect["display"], case_id


@pytest.mark.parametrize("case_id,args,expect", cases("scaling.format_amount"))
def test_format_amount_matches_fixture(case_id, args, expect):
    assert format_amount(args["value"], args["unit"]) == expect


#: JSON cannot carry NaN or Infinity, so the fixture names the value and each port
#: maps it to its own constant. Keep in step with the TS and Swift readers.
NONFINITE = {"nan": float("nan"), "inf": float("inf"), "-inf": float("-inf")}


@pytest.mark.parametrize("case_id,args,expect", cases("scaling.format_amount_nonfinite"))
def test_format_amount_survives_a_value_that_is_not_a_number(case_id, args, expect):
    assert format_amount(NONFINITE[args["value"]], args["unit"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("shopping.normalise_name"))
def test_normalise_name_matches_fixture(case_id, args, expect):
    assert normalise_name(args["name"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("shopping.check_gluten"))
def test_check_gluten_matches_fixture(case_id, args, expect):
    assert ShoppingLine(name=args["name"], amount=1, unit="tbsp").check_gluten == expect


@pytest.mark.parametrize("case_id,args,expect", cases("aisles.classify_aisle"))
def test_classify_aisle_matches_fixture(case_id, args, expect):
    assert classify_aisle(args["name"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("aisles.aisle_rank"))
def test_aisle_rank_matches_fixture(case_id, args, expect):
    assert aisle_rank(args["aisle"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("shopping.merge_lines"))
def test_merge_lines_matches_fixture(case_id, args, expect):
    tol = load("shopping.merge_lines").get("tolerance", 0.001)
    got = merge_lines(_lines(args["lines"]))
    assert len(got) == len(expect), f"{case_id}: line count"
    for line, want in zip(got, expect):
        assert line.name == want["name"]
        assert line.unit == want["unit"]
        assert line.amount == pytest.approx(want["amount"], abs=tol)
        assert line.display == want["display"]          # strings compare exactly
        assert line.to_taste == want["to_taste"]
        assert line.recipes == want["recipes"]
        assert line.check_gluten == want["check_gluten"]
        assert classify_aisle(line.name) == want["aisle"]


@pytest.mark.parametrize("case_id,args,expect", cases("shopping.as_text"))
def test_as_text_matches_fixture(case_id, args, expect):
    merged = merge_lines(_lines(args["lines"]))
    if args["group_by_aisle"]:
        merged.sort(key=lambda ln: aisle_rank(classify_aisle(ln.name)))
        assert as_text(merged, group_by=lambda ln: classify_aisle(ln.name)) == expect
    else:
        assert as_text(merged) == expect


# ------------------------------------------------------------- ingredients

@pytest.mark.parametrize("case_id,args,expect", cases("ingredients.strip_diacritics"))
def test_strip_diacritics_matches_fixture(case_id, args, expect):
    assert strip_diacritics(args["text"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("ingredients.normalise_spoken"))
def test_normalise_spoken_matches_fixture(case_id, args, expect):
    assert normalise_spoken(args["text"], args["lang"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("ingredients.parse_ingredient"))
def test_parse_ingredient_matches_fixture(case_id, args, expect):
    tol = load("ingredients.parse_ingredient").get("tolerance", 0.0001)
    got = parse_ingredient(args["line"], lang=args["lang"], spoken=args["spoken"])
    assert got["name"] == expect["name"]
    assert got["unit"] == expect["unit"]
    assert got["amount"] == pytest.approx(expect["amount"], abs=tol)


@pytest.mark.parametrize("case_id,args,expect", cases("ingredients.split_run_on"))
def test_split_run_on_matches_fixture(case_id, args, expect):
    assert split_run_on(args["line"], args["lang"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("ingredients.slugify"))
def test_slugify_matches_fixture(case_id, args, expect):
    assert slugify(args["title"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("ingredients.match_category"))
def test_match_category_matches_fixture(case_id, args, expect):
    assert match_category(args["spoken"], args["lang"]) == expect


@pytest.mark.parametrize("case_id,args,expect", cases("passage_import.parse_passage"))
def test_parse_passage_matches_fixture(case_id, args, expect):
    from app.services.passage_import import parse_passage

    got = parse_passage(args["text"], fallback_title=args["fallback_title"]).model_dump()
    tol = load("passage_import.parse_passage").get("tolerance", 0.0001)
    for mine, theirs in zip(got["ingredients"], expect["ingredients"], strict=True):
        assert mine["amount"] == pytest.approx(theirs["amount"], abs=tol)
        assert {**mine, "amount": 0} == {**theirs, "amount": 0}
    assert {**got, "ingredients": []} == {**expect, "ingredients": []}


# ------------------------------------------------------------------- the net

def test_every_fixture_file_has_a_consumer():
    """A fixture nothing reads looks like coverage and is not."""
    orphans = all_fixture_names() - CONSUMED - PENDING_PORTS
    assert not orphans, (
        f"Fixture files with no test reading them: {sorted(orphans)}. "
        "Add a test above (and the matching Swift test) or delete the file."
    )


def test_no_consumer_references_a_missing_fixture():
    missing = CONSUMED - all_fixture_names()
    assert not missing, (
        f"Tests expect fixtures that do not exist: {sorted(missing)}. "
        "Run: python api/scripts/dump_fixtures.py"
    )


def test_committed_fixtures_are_not_stale():
    """The generator is the source of truth; a hand-edited fixture is a lie.

    This is what turns "I changed shopping.py" into a red build rather than a silent
    divergence — regenerate, and the Swift suite fails on the case that moved.
    """
    result = subprocess.run(
        [sys.executable, str(REPO / "api" / "scripts" / "dump_fixtures.py"), "--check"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr or result.stdout


@pytest.mark.parametrize("case_id,args,expect", cases("gf_audit.scanned"))
def test_scanned_matches_fixture(case_id, args, expect):
    assert scanned(args["ingredients"], args["steps"]) == expect
