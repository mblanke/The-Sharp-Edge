"""The menu composer (services/menu_compose.py).

The grammar's rules are pinned by test_menu_grammar.py and shared/fixtures; what is
tested here is the layer between the model and the menu — that a pick which fails a
diner is vetoed however confidently it was proposed, that a silent model still
produces a menu, that a slot nothing fits stays empty and says so, and that a swap
does not propose the dish it is replacing.

The notebook below is written in the app's own category vocabulary (the seed data's
"Soups & Stews", not the grammar's "Soups") on purpose: those two drifted apart, and
the composer is the thing that has to cope.
"""

import datetime as dt

import pytest

from app.services import menu_compose
from app.services.menu_compose import (
    FALLBACK_REASON,
    candidates_for_slot,
    compose,
    parse_picks,
    swap,
)
from app.services.menu_structure import Slot, default_structure


def dish(slug, title, category, ingredients, steps, gf=True, **extra):
    return {
        "slug": slug,
        "title": title,
        "category": category,
        "gf": gf,
        "status": "active",
        "noscale": False,
        "ingredients": [{"amount": 1, "unit": "", "name": n} for n in ingredients],
        "steps": [{"text": t} for t in steps],
        **extra,
    }


#: Ten cards, enough to fill a seven-course menu and to leave a fish course wanting.
NOTEBOOK = [
    dish("mango-salsa", "Mango Salsa", "Sauces & Salsas",
         ["mango", "red onion", "lime"], ["Chill for an hour."]),
    dish("gougeres", "Gougères", "Appetizers & Preserves",
         ["gruyère", "flour", "eggs"], ["Bake 20 minutes."], gf=False),
    dish("goat-cheese-toasts", "Goat Cheese Toasts", "Appetizers & Preserves",
         ["goat cheese", "honey", "thyme"], ["Grill until golden."]),
    dish("goulash", "Hungarian Beef Goulash", "Soups & Stews",
         ["beef chuck", "paprika", "beef broth"], ["Brown the beef.", "Simmer two hours."]),
    dish("squash-soup", "Butternut Squash Soup", "Soups & Stews",
         ["butternut", "onion", "cream"], ["Simmer until tender."]),
    dish("watermelon-feta", "Watermelon & Feta", "Salads",
         ["watermelon", "feta", "mint"], ["Toss and serve."]),
    dish("gurkensalat", "Gurkensalat", "Salads",
         ["cucumber", "dill", "sour cream"], ["Chill before serving."]),
    dish("salmon-mango", "Salmon with Mango", "Entrées",
         ["salmon fillet", "mango", "lime"], ["Roast 12 minutes."]),
    dish("stirfry", "Beef Stir-Fry", "Entrées",
         ["flank steak", "broccoli", "tamari"], ["Sear hard and fast."]),
    dish("pavlova", "Berry Pavlova", "Baking & Desserts",
         ["eggs", "sugar", "raspberry"], ["Bake low and slow."]),
    dish("apple-cake", "Apple Cake", "Baking & Desserts",
         ["flour", "apple", "butter"], ["Bake 40 minutes."], gf=False),
]

CELIAC = [{"name": "A", "constraints": ["celiac"]}]
OCTOBER = dt.date(2026, 10, 17)


def scripted(script: dict[int, list[str]] | None = None):
    """A proposer answering course N with `script[N]`, recording every call.

    Keyed by the course, not by the call: a slot with no candidates is never asked,
    and a script counted in calls would quietly slide onto the wrong course.
    """
    script = script or {}
    calls: list[dict] = []

    def propose(slot, candidates, context):
        calls.append({"slot": slot, "candidates": candidates, "context": context})
        return [
            {"slug": s, "reason": f"because {s}"} for s in script.get(context["index"], [])
        ]

    propose.calls = calls
    return propose


def silent(slot, candidates, context):
    """A model that answers with nothing usable."""
    return []


def slugs(proposal):
    return [c["recipe_slug"] for c in proposal["courses"]]


# ------------------------------------------------------------------- candidates


def test_candidates_fit_the_slot_and_the_table():
    soup = candidates_for_slot(Slot("soup", "cup"), NOTEBOOK, [])
    assert [c["slug"] for c in soup] == ["squash-soup", "goulash"]  # by title
    assert soup[0]["facts"]["technique"] == "braise"

    salad = {c["slug"] for c in candidates_for_slot(Slot("salad", "small"), NOTEBOOK, [])}
    assert salad == {"watermelon-feta", "gurkensalat"}

    # a fish course wants a fish or shellfish, not merely an entrée
    fish = candidates_for_slot(Slot("fish", "small"), NOTEBOOK, [])
    assert [c["slug"] for c in fish] == ["salmon-mango"]


def test_a_dish_a_diner_cannot_eat_is_never_a_candidate():
    with_flour = {c["slug"] for c in candidates_for_slot(Slot("dessert", "small"), NOTEBOOK, [])}
    assert with_flour == {"apple-cake", "pavlova"}
    celiac = {c["slug"] for c in candidates_for_slot(Slot("dessert", "small"), NOTEBOOK, CELIAC)}
    assert celiac == {"pavlova"}


def test_drafts_and_reference_cards_are_not_dishes():
    notebook = NOTEBOOK + [
        dish("draft-soup", "Draft Soup", "Soups & Stews", ["onion"], ["Simmer."], status="draft"),
        dish("gf-reference", "Hidden Gluten", "Reference", ["soy sauce"], [], noscale=True),
    ]
    found = {c["slug"] for c in candidates_for_slot(Slot("soup", "cup"), notebook, [])}
    assert found == {"squash-soup", "goulash"}


def test_in_season_dishes_come_first():
    """October wants the squash soup; in July the calendar says the opposite."""
    october = candidates_for_slot(Slot("soup", "cup"), NOTEBOOK, [], month=10)
    assert [c["slug"] for c in october] == ["squash-soup", "goulash"]
    assert october[0]["season"]["in"] == 1

    july = candidates_for_slot(Slot("soup", "cup"), NOTEBOOK, [], month=7)
    assert [c["slug"] for c in july] == ["goulash", "squash-soup"]
    assert july[-1]["season"]["out_names"] == ["butternut"]
    # a dish the calendar knows nothing about is neither early nor late
    assert july[0]["season"] == {"in": 0, "out": 0, "unknown": 3, "out_names": []}


# --------------------------------------------------------------------- composing


async def test_the_model_orders_the_courses_and_the_reasons_travel():
    propose = scripted(
        {0: ["mango-salsa"], 1: ["goat-cheese-toasts"], 2: ["stirfry"], 3: ["pavlova"]}
    )
    structure = [
        Slot("amuse", "bite"), Slot("appetizer", "small"),
        Slot("main", "half"), Slot("dessert", "small"),
    ]
    proposal = await compose(
        structure, [], {"ovens": 1, "burners": 4}, "none", "a birthday", OCTOBER,
        NOTEBOOK, propose, diner_count=8,
    )
    assert slugs(proposal) == ["mango-salsa", "goat-cheese-toasts", "stirfry", "pavlova"]
    assert [c["reason"] for c in proposal["courses"]][0] == "because mango-salsa"
    assert proposal["warnings"] == []
    # portions are the slot's, servings the table's (menu_grammar.servings_for):
    # a bite for eight is one base serving, a half-portion main five
    assert [c["servings"] for c in proposal["courses"]] == [1, 4, 5, 4]
    assert [c["portion"] for c in proposal["courses"]] == ["bite", "small", "half", "small"]
    assert proposal["courses"][0]["facts"]["make_ahead"] is True
    assert proposal["check"]["score"] > 0


async def test_the_grammar_vetoes_a_pick_that_fails_a_celiac_diner():
    """The model names the cake first both times; only the table changes."""
    propose = scripted({0: ["apple-cake", "pavlova"]})
    structure = [Slot("dessert", "small")]

    open_table = await compose(structure, [], None, "none", None, None, NOTEBOOK, propose)
    assert slugs(open_table) == ["apple-cake"]

    celiac = await compose(
        structure, CELIAC, None, "none", None, None, NOTEBOOK,
        scripted({0: ["apple-cake", "pavlova"]}),
    )
    assert slugs(celiac) == ["pavlova"]
    assert celiac["courses"][0]["reason"] == "because pavlova"
    # and nothing on the menu is a fail
    assert not [i for i in celiac["check"]["issues"] if i["severity"] == "fail"]


async def test_a_slug_that_is_not_a_dish_is_dropped():
    propose = scripted({0: ["no-such-recipe", "pavlova"]})
    proposal = await compose([Slot("dessert", "small")], [], None, "none", None, None,
                             NOTEBOOK, propose)
    assert slugs(proposal) == ["pavlova"]


async def test_a_silent_model_still_gets_a_menu():
    structure = [Slot("soup", "cup"), Slot("main", "half"), Slot("dessert", "small")]
    proposal = await compose(structure, CELIAC, None, "none", None, OCTOBER, NOTEBOOK, silent)
    assert slugs(proposal) == ["squash-soup", "stirfry", "pavlova"]
    assert [c["reason"] for c in proposal["courses"]] == [FALLBACK_REASON] * 3


async def test_a_slot_nothing_fits_stays_empty_and_says_so():
    without_fish = [d for d in NOTEBOOK if d["slug"] != "salmon-mango"]
    structure = [Slot("fish", "small"), Slot("main", "half")]
    proposal = await compose(structure, [], None, "none", None, None, without_fish,
                             scripted({1: ["stirfry"]}))
    assert slugs(proposal) == [None, "stirfry"]
    empty = proposal["courses"][0]
    assert empty["title"] is None and empty["reason"] is None and empty["facts"] is None
    assert proposal["warnings"] == ["Nothing in the notebook fits the Fish course."]
    # the check numbers the courses, not the dishes it was handed
    assert proposal["check"]["courses"] == [proposal["courses"][1]["facts"]]


async def test_issue_indexes_point_at_courses_around_an_empty_slot():
    without_fish = [d for d in NOTEBOOK if d["slug"] != "salmon-mango"]
    structure = [Slot("fish", "small"), Slot("main", "half"), Slot("dessert", "small")]
    proposal = await compose(structure, [], None, "none", None, None, without_fish,
                             scripted({1: ["goulash"], 2: ["apple-cake"]}))
    # the goulash is not a main course; the warning must land on course 1, not 0
    fit = next(i for i in proposal["check"]["issues"] if i["code"] == "slot-fit")
    assert fit["index"] == 1


async def test_a_dish_is_never_used_twice():
    structure = [Slot("appetizer", "small"), Slot("salad", "small")]
    propose = scripted({0: ["gurkensalat"], 1: ["gurkensalat", "watermelon-feta"]})
    proposal = await compose(structure, [], None, "none", None, None, NOTEBOOK, propose)
    assert slugs(proposal) == ["gurkensalat", "watermelon-feta"]


async def test_the_brief_carries_the_occasion_the_table_and_the_season():
    propose = scripted({0: ["pavlova"]})
    await compose([Slot("dessert", "small")], CELIAC, {"ovens": 2, "burners": 6}, "mostly",
                  "a birthday dinner", OCTOBER, NOTEBOOK, propose, diner_count=8)
    context = propose.calls[0]["context"]
    assert context["occasion"] == "a birthday dinner"
    assert context["month"] == 10
    assert context["diner_count"] == 8
    assert context["make_ahead"] == "mostly"
    assert context["equipment"] == {"ovens": 2, "burners": 6}
    assert "apple" in context["in_season"]
    assert context["diners"] == CELIAC
    # only the dishes that could fill the slot are ever offered
    assert [c["slug"] for c in propose.calls[0]["candidates"]] == ["pavlova"]


async def test_the_menu_so_far_is_in_the_brief():
    propose = scripted({0: ["squash-soup"], 1: ["stirfry"]})
    await compose([Slot("soup", "cup"), Slot("main", "half")], [], None, "none", None, None,
                  NOTEBOOK, propose)
    assert propose.calls[1]["context"]["menu_so_far"] == [
        {"label": "Soup", "title": "Butternut Squash Soup"}
    ]


async def test_default_structure_composes_end_to_end():
    proposal = await compose(default_structure(5), CELIAC, None, "mostly", "a birthday",
                             OCTOBER, NOTEBOOK, silent, diner_count=8)
    assert len(proposal["courses"]) == 5
    assert all(c["recipe_slug"] for c in proposal["courses"])
    assert len(set(slugs(proposal))) == 5
    assert not [i for i in proposal["check"]["issues"] if i["severity"] == "fail"]


# -------------------------------------------------------------------- swapping


async def test_swap_excludes_the_current_dish_and_holds_the_rest():
    structure = [Slot("salad", "small"), Slot("main", "half"), Slot("dessert", "small")]
    first = await compose(structure, [], None, "none", None, None, NOTEBOOK,
                          scripted({0: ["gurkensalat"], 1: ["stirfry"], 2: ["pavlova"]}))
    assert slugs(first) == ["gurkensalat", "stirfry", "pavlova"]

    propose = scripted({0: ["gurkensalat", "watermelon-feta"]})
    swapped = await swap(first, 0, [], None, "none", None, None, NOTEBOOK, propose)
    assert slugs(swapped) == ["watermelon-feta", "stirfry", "pavlova"]
    # the dish being replaced was never even offered
    assert "gurkensalat" not in [c["slug"] for c in propose.calls[0]["candidates"]]
    # nor is anything already on the menu
    assert "pavlova" not in [c["slug"] for c in propose.calls[0]["candidates"]]


async def test_swap_leaves_the_slot_empty_when_there_is_no_other_dish():
    first = await compose([Slot("fish", "small")], [], None, "none", None, None, NOTEBOOK,
                          scripted({0: ["salmon-mango"]}))
    swapped = await swap(first, 0, [], None, "none", None, None, NOTEBOOK, silent)
    assert slugs(swapped) == [None]
    assert swapped["warnings"] == ["Nothing in the notebook fits the Fish course."]


async def test_swap_keeps_service_order_when_it_judges_the_new_dish():
    """The replacement is checked where it will be served, not at the end."""
    structure = [Slot("fish", "small"), Slot("main", "half")]
    first = await compose(structure, [], None, "none", None, None, NOTEBOOK,
                          scripted({0: ["salmon-mango"], 1: ["goulash"]}))
    propose = scripted({1: ["stirfry"]})
    swapped = await swap(first, 1, [], None, "none", None, None, NOTEBOOK, propose)
    assert slugs(swapped) == ["salmon-mango", "stirfry"]
    assert propose.calls[0]["context"]["menu_so_far"] == [
        {"label": "Fish", "title": "Salmon with Mango"}
    ]


async def test_swap_refuses_a_course_that_is_not_on_the_menu():
    first = await compose([Slot("dessert", "small")], [], None, "none", None, None, NOTEBOOK,
                          scripted({0: ["pavlova"]}))
    with pytest.raises(IndexError):
        await swap(first, 4, [], None, "none", None, None, NOTEBOOK, silent)


# ---------------------------------------------------------------- the model half


def test_parse_picks_reads_what_it_can_and_nothing_else():
    assert parse_picks('[{"slug": "pavlova", "reason": "light after the beef"}]') == [
        {"slug": "pavlova", "reason": "light after the beef"}
    ]
    # prose around the JSON, a bare list of slugs, and a missing reason
    assert parse_picks('Sure!\n[{"slug": "a"}, "b"]\nHope that helps.') == [
        {"slug": "a", "reason": None},
        {"slug": "b", "reason": None},
    ]
    assert parse_picks("no json here") == []
    assert parse_picks('[{"slug": ""}]') == []
    assert parse_picks('{"slug": "a"}') == []
    assert parse_picks("[not json") == []
    long_reason = '[{"slug": "a", "reason": "%s"}]' % ("x" * 400)
    assert len(parse_picks(long_reason)[0]["reason"]) == menu_compose.MAX_REASON_CHARS


class FakeProvider:
    def __init__(self, reply):
        self.reply = reply
        self.calls: list[dict] = []

    async def stream_chat(self, messages, *, has_corpus_chunks=False):
        self.calls.append({"messages": messages, "has_corpus_chunks": has_corpus_chunks})
        yield self.reply


async def test_the_model_proposer_sends_one_local_call_per_slot():
    provider = FakeProvider('[{"slug": "pavlova", "reason": "light, and it holds"}]')
    proposal = await compose([Slot("dessert", "small")], CELIAC, None, "none", "a birthday",
                             OCTOBER, NOTEBOOK, None, diner_count=8, provider=provider)
    assert slugs(proposal) == ["pavlova"]
    assert proposal["courses"][0]["reason"] == "light, and it holds"

    call = provider.calls[0]
    # the notebook is the owner's own writing — not a corpus-bearing request (§9)
    assert call["has_corpus_chunks"] is False
    brief = call["messages"][-1]["content"]
    assert "Course 1 of 1: Dessert" in brief
    assert "8 eating — 1 celiac" in brief
    assert "a birthday" in brief
    assert "pavlova · Berry Pavlova" in brief
    # a dish the table cannot eat is not even named to the model
    assert "apple-cake" not in brief


async def test_a_model_that_fails_costs_a_call_not_a_course():
    class Broken:
        async def stream_chat(self, messages, *, has_corpus_chunks=False):
            raise RuntimeError("the router is down")
            yield ""  # pragma: no cover

    proposal = await compose([Slot("dessert", "small")], CELIAC, None, "none", None, None,
                             NOTEBOOK, None, provider=Broken())
    assert slugs(proposal) == ["pavlova"]
    assert proposal["courses"][0]["reason"] == FALLBACK_REASON


async def test_library_candidates_is_still_a_hook():
    """Library dishes are corpus text and go through the firewall as such: a later
    commit. Until it lands, every candidate is a notebook card."""
    assert await menu_compose.library_candidates(Slot("main", "full"), {}) == []
