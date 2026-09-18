"""Filling the slots: the menu composer.

`menu_structure` lays out the courses and `menu_grammar` judges a menu; this is what
stands between those two and a local model. For each slot it gathers the notebook
cards that could fill it, asks the model to order them with one line of reason each,
and then takes the first pick the grammar does not veto. The model suggests; the
rules decide.

Greedy, slot by slot, each course chosen against the menu so far — which is how a
cook writes a menu, and what makes swapping one course cheap. A pick that adds a new
`fail` (a course somebody at the table cannot eat) is refused and the next one tried;
when every pick is bad, or the model answers with nothing usable, the best-scoring
candidate is taken; when the notebook holds nothing for a slot it stays empty with a
warning, because an empty slot is honest and an invented dish is not.

The model is asked to *order* candidates, never to name a dish: a slug it did not
read here cannot enter the menu. A slug the pre-filter set aside can, if the model
names it — the grammar is the gate, not the filter — but it is checked before it is
kept.

Tier (CLAUDE.md §9): every call here goes to the local router, and the notebook is
the owner's own writing, so it is not a corpus-bearing request
(`has_corpus_chunks=False`). Library dishes are a later commit, and they change that
— see `library_candidates`.

Nothing in this module is fixture-pinned. The arithmetic it leans on
(`menu_structure`, `menu_grammar`, `constraints`, `season`) is; the ordering of
candidates and the shape of a prompt are not kitchen arithmetic, and pinning them
would freeze a judgement call that should stay free to improve.
"""

from __future__ import annotations

import datetime as dt
import inspect
import json
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from . import season
from .constraints import LABELS as CONSTRAINT_LABELS
from .constraints import evaluate_for_diners
from .llm import get_provider
from .menu_grammar import check, classify, fits_slot, servings_for
from .menu_structure import COURSE_LABELS, Slot

#: How much of the menu the cook wants done in advance.
MAKE_AHEAD_LEVELS: tuple[str, ...] = ("none", "some", "mostly", "all")

#: A kitchen with one oven and four burners, until the batterie says otherwise.
DEFAULT_EQUIPMENT: dict[str, int] = {"ovens": 1, "burners": 4}

#: Candidates put in front of the model for one slot. More than this and the brief
#: is mostly a list; the ranking already put the plausible ones on top.
MAX_CANDIDATES = 12
#: Picks read back from one reply.
MAX_PICKS = 8
#: A reason is one line, on a printed card and on a phone.
MAX_REASON_CHARS = 160
#: Enough for a list of picks; a model that keeps writing is not answering.
MAX_REPLY_CHARS = 2000

#: Said when the grammar, not the model, chose the dish.
FALLBACK_REASON = "The best fit in the notebook for this course."

MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def _label(slot: Slot) -> str:
    return slot.label or COURSE_LABELS.get(slot.type, slot.type)


#: The notebook's category names, in the words `menu_grammar.SLOT_CATEGORIES` uses.
#:
#: Two of them drifted apart: the notebook files a goulash under "Soups & Stews" and
#: a salsa under "Sauces & Salsas" (`master_export.CATEGORY_ORDER`, and the seed data
#: the QR codes were printed from), while the grammar's slot table says "Soups" and
#: "Sauces, Dressings & Salsas". Unaliased, no soup can ever fill a soup course and
#: no salsa an amuse — the composer would be broken on the only notebook there is.
#: Translating here rather than in the grammar is deliberate: `menu_grammar` is
#: fixture-pinned and ported to Swift and TypeScript (CLAUDE.md §14), so correcting
#: its table is a commit of its own, with regenerated fixtures and both ports. When
#: that lands, this table goes away.
CATEGORY_ALIASES: dict[str, str] = {
    "Soups & Stews": "Soups",
    "Sauces & Salsas": "Sauces, Dressings & Salsas",
}


def _recipe_for_grammar(recipe: dict) -> dict:
    """The fields `menu_grammar.check` and `constraints` read, and nothing else.

    The category is translated on the way in, so the slot filter and the check that
    follows it read the same word — and a dish that fits its slot is never reported
    as though it did not.
    """
    category = recipe.get("category") or ""
    return {
        "slug": recipe.get("slug"),
        "title": recipe.get("title"),
        "category": CATEGORY_ALIASES.get(category, category),
        "gf": bool(recipe.get("gf")),
        "ingredients": recipe.get("ingredients") or [],
        "steps": recipe.get("steps") or [],
        **({"make_ahead": recipe["make_ahead"]} if recipe.get("make_ahead") is not None else {}),
    }


def eligible(recipes: Iterable[dict]) -> list[dict]:
    """The cards that can go on a menu at all: active, and not a reference card.

    A reference card (`noscale`, the hidden-gluten list) is not a meal — the same
    rule the recipe list applies before it puts a verdict on a card.
    """
    out = []
    for recipe in recipes:
        if (recipe.get("status") or "active") != "active":
            continue
        if recipe.get("noscale"):
            continue
        if not (recipe.get("ingredients") or recipe.get("steps")):
            continue
        out.append(recipe)
    return out


def _month_of(date: dt.date | None) -> int | None:
    return date.month if date is not None else None


def _season_of(recipe: dict, month: int | None, region: str) -> dict | None:
    if month is None:
        return None
    return season.score(recipe.get("ingredients") or [], month, region)


def _season_rank(scored: dict | None) -> int:
    """0 in season, 1 the calendar has nothing to say, 2 out of season."""
    if not scored:
        return 1
    if scored["out"]:
        return 2
    return 0 if scored["in"] else 1


def _candidate(recipe: dict, month: int | None, region: str) -> dict:
    """One dish as the composer passes it around: the card, what the grammar reads
    off it, and whether the month suits it."""
    dish = _recipe_for_grammar(recipe)
    return {
        "slug": recipe.get("slug"),
        "title": recipe.get("title"),
        # The cook's own category for the brief; the grammar's word for the rules.
        "category": recipe.get("category") or "",
        "facts": classify(dish),
        "season": _season_of(recipe, month, region),
        "recipe": recipe,
        "dish": dish,
    }


def _rank_key(candidate: dict, make_ahead: str) -> tuple:
    """In season first, then make-ahead when the cook asked for it, then by title.

    Only an ordering — every candidate here already fits the slot and every diner.
    It decides what the model reads first and what the grammar falls back to.
    """
    wants_ahead = make_ahead in ("some", "mostly", "all")
    ahead = candidate["facts"]["make_ahead"]
    return (
        _season_rank(candidate["season"]),
        0 if (wants_ahead and ahead) else 1,
        str(candidate["title"] or "").lower(),
    )


def candidates_for_slot(
    slot: Slot,
    recipes: Iterable[dict],
    diners: Sequence[dict] | None = None,
    *,
    month: int | None = None,
    region: str = season.DEFAULT_REGION,
    make_ahead: str = "none",
    exclude: Iterable[str] = (),
) -> list[dict]:
    """The notebook cards that could fill this slot, best first.

    Kept: active non-reference cards whose category (and protein, for a fish course)
    fits the slot, and which no diner outright cannot eat. A `warn` stays — a recipe
    that is simply not marked gluten-free is a question for the cook, not a refusal —
    and the grammar reports it on the composed menu.

    Each candidate carries its `classify` facts, its season score for the month, and
    the recipe it came from.
    """
    skip = set(exclude)
    table = list(diners or [])
    out: list[dict] = []
    for recipe in eligible(recipes):
        slug = recipe.get("slug")
        if not slug or slug in skip:
            continue
        candidate = _candidate(recipe, month, region)
        dish = candidate["dish"]
        if not fits_slot(slot.type, dish["category"], candidate["facts"]["protein"]):
            continue
        if table and evaluate_for_diners(dish, table)["verdict"] == "fail":
            continue
        out.append(candidate)
    out.sort(key=lambda c: _rank_key(c, make_ahead))
    return out


# ------------------------------------------------------------------ the proposer


PROPOSE_SYSTEM = (
    "You help a home cook fill one course of a menu from their own recipe notebook. "
    "You are given the course, who is eating, and every dish that could fill it. "
    "Answer with JSON and nothing else: a list of objects "
    '[{"slug": "...", "reason": "..."}], best first, at most five, each slug copied '
    "exactly from the list. The reason is one short line saying why that dish suits "
    "this course and this table — specific and plain, no adjectives for their own "
    "sake, no flattery. Never invent a dish that is not on the list. If none of them "
    "fits the course, answer []."
)


def _diner_line(diners: Sequence[dict], count: int) -> str:
    constraints: dict[str, int] = {}
    for diner in diners:
        for name in diner.get("constraints") or []:
            constraints[name] = constraints.get(name, 0) + 1
    people = count or len(diners)
    line = f"{people} eating" if people else "an unknown number eating"
    if constraints:
        parts = [
            f"{n} {CONSTRAINT_LABELS.get(name, name).lower()}" for name, n in constraints.items()
        ]
        line += " — " + ", ".join(parts)
    return line


def brief(slot: Slot, candidates: Sequence[dict], context: dict) -> str:
    """The user half of the prompt: the course, the table, and the dishes."""
    index = int(context.get("index", 0))
    total = int(context.get("n", 0)) or len(context.get("structure") or []) or index + 1
    servings = context.get("servings")
    head = f"Course {index + 1} of {total}: {_label(slot)}"
    portion = f"portion {slot.portion}"
    if servings:
        portion += f", {servings} servings of the base recipe"
    lines = [f"{head} ({portion})."]
    if context.get("occasion"):
        lines.append(f"Occasion: {context['occasion']}")
    month = context.get("month")
    if month:
        when = MONTH_NAMES[int(month) - 1]
        if context.get("date"):
            when = f"{context['date']} ({when})"
        lines.append(f"Date: {when}")
    lines.append(f"Table: {_diner_line(context.get('diners') or [], int(context.get('diner_count') or 0))}")
    lines.append(f"Make-ahead: {context.get('make_ahead', 'none')}")
    good = context.get("in_season") or []
    if good:
        lines.append("In season now: " + ", ".join(good))
    menu_so_far = context.get("menu_so_far") or []
    if menu_so_far:
        lines.append(
            "Already on the menu: "
            + "; ".join(f"{c['label']} — {c['title']}" for c in menu_so_far if c.get("title"))
        )
    lines.append("")
    lines.append("Dishes that fit this course:")
    for candidate in candidates:
        facts = candidate["facts"]
        bits = [
            str(candidate["slug"]),
            str(candidate["title"]),
            candidate["category"] or "uncategorised",
            facts["protein"] or "no main protein",
            facts["technique"] or "no cooking",
            "make-ahead" if facts["make_ahead"] else "cooked to order",
        ]
        lines.append("- " + " · ".join(bits))
    return "\n".join(lines)


def parse_picks(text: str) -> list[dict]:
    """`[{slug, reason}]` out of whatever came back; anything unreadable is nothing.

    A bad reply must cost the menu one model call, not a course — the caller reads
    an empty list as "the model had nothing" and falls back to the grammar.
    """
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(text[start : end + 1])
    except (json.JSONDecodeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    picks: list[dict] = []
    for item in data:
        if isinstance(item, str):
            slug, reason = item, None
        elif isinstance(item, dict):
            slug = item.get("slug") or item.get("recipe_slug") or item.get("recipe")
            reason = item.get("reason") or item.get("why")
        else:
            continue
        slug = str(slug or "").strip()
        if not slug:
            continue
        cleaned = " ".join(str(reason or "").split())[:MAX_REASON_CHARS]
        picks.append({"slug": slug, "reason": cleaned or None})
        if len(picks) == MAX_PICKS:
            break
    return picks


async def model_proposer(slot: Slot, candidates: Sequence[dict], context: dict) -> list[dict]:
    """The default proposer: one local-router call per slot, ordered slugs back.

    `has_corpus_chunks=False` — the brief carries the owner's own notebook titles and
    nothing from the shelf. A failure returns nothing rather than raising: the
    composer still produces a menu, chosen by the grammar alone.
    """
    if not candidates:
        return []
    provider = context.get("provider") or get_provider()
    messages = [
        {"role": "system", "content": PROPOSE_SYSTEM},
        {"role": "user", "content": brief(slot, candidates, context)},
    ]
    parts: list[str] = []
    try:
        async for token in provider.stream_chat(messages, has_corpus_chunks=False):
            parts.append(token)
            if sum(len(p) for p in parts) > MAX_REPLY_CHARS:
                break
    except Exception:
        return []
    return parse_picks("".join(parts))


async def library_candidates(slot: Slot, context: dict) -> list[dict]:
    """Dishes from the shelf rather than the notebook. Always empty today.

    The follow-up commit runs `atlas_rag.retrieve` with the slot type, the occasion
    and the diners' constraints in the query, and turns a hit into a reviewable draft
    with `passage_import.passage_to_draft` — never an auto-saved recipe, because the
    shelf is copyrighted (CLAUDE.md §1).

    The tier firewall is why it is a separate commit and not a parameter: a library
    candidate *is* corpus text, so every model call that ranks or explains one is a
    corpus-bearing request — local router, `has_corpus_chunks=True`, and never
    `AnthropicProvider` (CLAUDE.md §9). While this returns nothing, the composer's
    prompts carry only the owner's own writing, which is why `model_proposer` may
    truthfully say `has_corpus_chunks=False`.
    """
    return []


# -------------------------------------------------------------------- composing


async def _call(propose: Callable, slot: Slot, candidates: Sequence[dict], context: dict):
    """Proposers may be sync or async — a test's is usually a plain function."""
    result = propose(slot, candidates, context)
    if inspect.isawaitable(result):
        result = await result
    return result or []


def _fails(result: dict) -> int:
    return sum(1 for issue in result["issues"] if issue["severity"] == "fail")


def _course(slot: Slot, candidate: dict | None, reason: str | None, servings: int) -> dict:
    return {
        "slot": slot.to_dict(),
        "recipe_slug": candidate["slug"] if candidate else None,
        "title": candidate["title"] if candidate else None,
        "reason": reason,
        "portion": slot.portion,
        "servings": servings,
        "facts": candidate["facts"] if candidate else None,
    }


def _trial(slot: Slot, candidate: dict) -> dict:
    return {"slot": slot.to_dict(), "recipe": candidate["dish"]}


async def _choose_for_slot(
    slot: Slot,
    *,
    index: int,
    structure: Sequence[Slot],
    prefix: list[dict],
    suffix: list[dict],
    recipes: Sequence[dict],
    diners: Sequence[dict],
    diner_count: int,
    equipment: dict,
    make_ahead: str,
    occasion: str | None,
    date: dt.date | None,
    region: str,
    used: set[str],
    propose: Callable,
    provider: Any = None,
) -> tuple[dict | None, str | None]:
    """One slot's dish: the model's first pick the grammar allows, else the best one.

    `prefix` and `suffix` are the courses already fixed on either side, so the trial
    menu is in service order — the grammar's adjacency rules (two roasts in a row,
    one oven) only mean something if the candidate sits where it will be served.
    """
    month = _month_of(date)
    candidates = candidates_for_slot(
        slot, recipes, diners, month=month, region=region, make_ahead=make_ahead, exclude=used
    )
    servings = servings_for(slot.portion, len(diners) or diner_count)
    before = check(prefix + suffix, list(diners), equipment, make_ahead)

    def trial_of(candidate: dict) -> dict:
        return check(prefix + [_trial(slot, candidate)] + suffix, list(diners), equipment, make_ahead)

    if candidates:
        context = {
            "index": index,
            "n": len(structure),
            "structure": [s.to_dict() for s in structure],
            "occasion": occasion,
            "date": date.isoformat() if date else None,
            "month": month,
            "in_season": season.whats_good(month, region)[:24] if month else [],
            "diners": list(diners),
            "diner_count": diner_count or len(diners),
            "make_ahead": make_ahead,
            "equipment": equipment,
            "servings": servings,
            "menu_so_far": [
                {"label": _label(Slot(**c["slot"])), "title": (c.get("recipe") or {}).get("title")}
                for c in prefix
            ],
            "provider": provider,
        }
        # The model may name a card the pre-filter set aside; it is checked, not
        # trusted. A slug that is in neither list is not a dish and is dropped.
        by_slug = {c["slug"]: c for c in candidates}
        notebook = {
            r["slug"]: r for r in eligible(recipes) if r.get("slug") and r["slug"] not in used
        }
        for pick in await _call(propose, slot, candidates[:MAX_CANDIDATES], context):
            slug = pick.get("slug")
            candidate = by_slug.get(slug)
            if candidate is None and slug in notebook:
                candidate = _candidate(notebook[slug], month, region)
            if candidate is None:
                continue
            if _fails(trial_of(candidate)) > _fails(before):
                continue
            return candidate, pick.get("reason") or FALLBACK_REASON

    best: tuple[tuple, dict] | None = None
    for order, candidate in enumerate(candidates):
        result = trial_of(candidate)
        key = (1 if _fails(result) > _fails(before) else 0, -result["score"], order)
        if best is None or key < best[0]:
            best = (key, candidate)
    if best is None:
        return None, None
    return best[1], FALLBACK_REASON


def _assemble(
    courses: list[dict],
    chosen: list[dict],
    positions: list[int],
    diners: Sequence[dict],
    equipment: dict,
    make_ahead: str,
) -> dict:
    """The proposal, with the grammar's issue indexes pointing at *courses*.

    `check` numbers the menu it is given, which holds only the filled courses; a
    screen has to draw the issue next to the right row, empty slots included.
    """
    result = check(chosen, list(diners), equipment, make_ahead)
    for issue in result["issues"]:
        if issue.get("index") is not None:
            issue["index"] = positions[issue["index"]]
    warnings = [
        f"Nothing in the notebook fits the {_label(Slot(**course['slot']))} course."
        for course in courses
        if course["recipe_slug"] is None
    ]
    return {"courses": courses, "warnings": warnings, "check": result}


async def compose(
    structure: Sequence[Slot],
    diners: Sequence[dict] | None = None,
    equipment: dict | None = None,
    make_ahead: str = "none",
    occasion: str | None = None,
    date: dt.date | None = None,
    recipes: Sequence[dict] = (),
    propose: Callable | None = None,
    *,
    diner_count: int = 0,
    region: str = season.DEFAULT_REGION,
    provider: Any = None,
) -> dict:
    """A dish per slot: `{courses, warnings, check}`.

    Slot by slot in service order, each course chosen against the ones already
    placed. `propose` is the layer that can be swapped — the model by default, a
    scripted list in a test.
    """
    diners = list(diners or [])
    equipment = {**DEFAULT_EQUIPMENT, **(equipment or {})}
    propose = propose or model_proposer
    courses: list[dict] = []
    chosen: list[dict] = []
    positions: list[int] = []
    used: set[str] = set()
    for index, slot in enumerate(structure):
        candidate, reason = await _choose_for_slot(
            slot,
            index=index,
            structure=structure,
            prefix=chosen,
            suffix=[],
            recipes=recipes,
            diners=diners,
            diner_count=diner_count,
            equipment=equipment,
            make_ahead=make_ahead,
            occasion=occasion,
            date=date,
            region=region,
            used=used,
            propose=propose,
            provider=provider,
        )
        servings = servings_for(slot.portion, len(diners) or diner_count)
        courses.append(_course(slot, candidate, reason, servings))
        if candidate is not None:
            used.add(candidate["slug"])
            chosen.append(_trial(slot, candidate))
            positions.append(index)
    return _assemble(courses, chosen, positions, diners, equipment, make_ahead)


async def swap(
    proposal: dict,
    slot_index: int,
    diners: Sequence[dict] | None = None,
    equipment: dict | None = None,
    make_ahead: str = "none",
    occasion: str | None = None,
    date: dt.date | None = None,
    recipes: Sequence[dict] = (),
    propose: Callable | None = None,
    *,
    diner_count: int = 0,
    region: str = season.DEFAULT_REGION,
    provider: Any = None,
) -> dict:
    """One course re-composed, the rest of the menu held exactly as it is.

    The dish currently in the slot is excluded — a swap that proposes the same thing
    is not a swap — and so is every dish elsewhere on the menu.
    """
    courses = [dict(course) for course in proposal.get("courses") or []]
    if not 0 <= slot_index < len(courses):
        raise IndexError(f"no course {slot_index} in this menu")
    diners = list(diners or [])
    equipment = {**DEFAULT_EQUIPMENT, **(equipment or {})}
    propose = propose or model_proposer
    structure = [Slot(**course["slot"]) for course in courses]
    slot = structure[slot_index]
    by_slug = {r["slug"]: r for r in recipes if r.get("slug")}

    def fixed(course: dict) -> dict | None:
        recipe = by_slug.get(course.get("recipe_slug"))
        if recipe is None:
            return None
        return {"slot": course["slot"], "recipe": _recipe_for_grammar(recipe)}

    prefix = [x for x in (fixed(c) for c in courses[:slot_index]) if x]
    suffix = [x for x in (fixed(c) for c in courses[slot_index + 1 :]) if x]
    # Every slug already on the menu, the one being swapped out included.
    used = {course["recipe_slug"] for course in courses if course.get("recipe_slug")}

    candidate, reason = await _choose_for_slot(
        slot,
        index=slot_index,
        structure=structure,
        prefix=prefix,
        suffix=suffix,
        recipes=recipes,
        diners=diners,
        diner_count=diner_count,
        equipment=equipment,
        make_ahead=make_ahead,
        occasion=occasion,
        date=date,
        region=region,
        used=used,
        propose=propose,
        provider=provider,
    )
    servings = servings_for(slot.portion, len(diners) or diner_count)
    courses[slot_index] = _course(slot, candidate, reason, servings)

    chosen: list[dict] = []
    positions: list[int] = []
    for index, course in enumerate(courses):
        placed = fixed(course) if index != slot_index else (
            _trial(slot, candidate) if candidate else None
        )
        if placed is not None:
            chosen.append(placed)
            positions.append(index)
    return _assemble(courses, chosen, positions, diners, equipment, make_ahead)
