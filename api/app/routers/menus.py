"""/api/v1/menus — the shape of a menu, and the dishes that fill it.

The structure routes are computations over `services/menu_structure.py`: nothing is
stored and nothing needs the token. `POST /menus/compose` is the same kind of thing
one layer up — it reads the owner's own notebook and asks the local model to order
candidates, but it writes nothing, so it needs no token either. `/events` is where a
menu is kept, and those writes do.

Slots and issues are returned without their null fields (`label`, `index`), matching
the service's own `to_dict` shapes and the Swift and TypeScript ports that read the
same fixtures.
"""

import datetime as dt
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import require_token
from app.db import get_session
from app.models import Diner, Event, Recipe
from app.routers.diners import as_table, load_diners
from app.schemas.menu import (
    ComposeRequest,
    ComposeStructure,
    CourseTypeOut,
    EquipmentIn,
    EventIn,
    EventOut,
    MenuProposal,
    StructureOut,
    StructureRequest,
    SwapRequest,
    ValidateOut,
    ValidateRequest,
)
from app.services import menu_compose
from app.services.cards import build_menu_card
from app.services.constraints import evaluate
from app.services.events import emit
from app.services.menu_structure import (
    COURSE_LABELS,
    COURSE_TYPES,
    MAX_COURSES,
    Slot,
    default_structure,
    portion_for,
    quantify,
    slots_from,
    validate,
)

router = APIRouter(prefix="/menus", tags=["menus"])
events_router = APIRouter(prefix="/events", tags=["events"])

#: Announced whenever an event is created, swapped or deleted.
EVENT = "event.changed"


@router.get("/course-types", response_model=list[CourseTypeOut])
async def course_types() -> list[dict]:
    """The vocabulary, in service order — the order the steppers are laid out in."""
    return [{"type": t, "label": COURSE_LABELS[t]} for t in COURSE_TYPES]


@router.get("/structure", response_model=StructureOut, response_model_exclude_none=True)
async def structure(n: int = Query(ge=1, le=MAX_COURSES)) -> dict:
    """The classical service for an n-course menu."""
    slots = default_structure(n)
    return {"n": n, "slots": [s.to_dict() for s in slots], "issues": []}


@router.post("/structure", response_model=StructureOut, response_model_exclude_none=True)
async def compose_structure(payload: StructureRequest) -> dict:
    """Rebuild the ordered slot list from per-type counts and say what is wrong with it.

    Issues are reported, not refused: the screen shows each one next to the stepper
    that caused it.
    """
    slots = quantify(payload.n, payload.counts, payload.labels)
    issues = validate(payload.n, slots)
    return {
        "n": payload.n,
        "slots": [s.to_dict() for s in slots],
        "issues": [i.to_dict() for i in issues],
    }


@router.post(
    "/structure/validate", response_model=ValidateOut, response_model_exclude_none=True
)
async def validate_structure(payload: ValidateRequest) -> dict:
    """Everything wrong with a slot list a client already holds. Empty means valid."""
    slots = slots_from([s.model_dump() for s in payload.slots])
    return {"issues": [i.to_dict() for i in validate(payload.n, slots)]}


# ------------------------------------------------------------------- composing


def _slots(structure: ComposeStructure) -> list[Slot]:
    """The slots to fill: spelled out, given as per-type counts, or the default.

    Portions are recomputed from `n` either way — the client sends the shape of the
    menu, the server decides what a course of that shape is worth.
    """
    if structure.slots is not None:
        return [
            Slot(type=s.type, portion=portion_for(s.type, structure.n), label=s.label)
            for s in structure.slots
        ]
    if structure.counts is not None:
        return quantify(structure.n, structure.counts, structure.labels)
    return default_structure(structure.n)


async def _notebook(session: AsyncSession) -> list[dict]:
    """Every active card with a current version, in the shape the composer reads."""
    rows = (
        await session.execute(
            select(Recipe)
            .where(Recipe.status == "active")
            .options(selectinload(Recipe.versions))
        )
    ).scalars().all()
    out: list[dict] = []
    for recipe in rows:
        current = next((v for v in recipe.versions if v.is_current), None)
        if current is None:
            continue
        out.append(
            {
                "slug": recipe.slug,
                "title": recipe.title,
                "category": recipe.category,
                "meta": recipe.meta,
                "gf": recipe.gf,
                "noscale": recipe.noscale,
                "status": recipe.status,
                "base_yield": recipe.base_yield,
                "yield_word": recipe.yield_word,
                "ingredients": current.ingredients or [],
                "steps": current.steps or [],
            }
        )
    return out


async def _load_diners(session: AsyncSession, ids: list[uuid.UUID]) -> list[Diner]:
    """The named diners, in the order given; 404 naming any id that does not exist."""
    return await load_diners(session, ",".join(str(i) for i in ids))


def _context(
    *,
    diners: list[dict],
    diner_count: int,
    equipment: dict,
    occasion: str | None,
    date: dt.date | None,
    make_ahead: str,
) -> dict:
    return {
        "diner_count": diner_count or len(diners),
        "equipment": equipment,
        "occasion": occasion,
        "date": date.isoformat() if date else None,
        "make_ahead": make_ahead,
    }


async def _compose(
    session: AsyncSession,
    *,
    structure: ComposeStructure,
    diner_ids: list[uuid.UUID],
    diner_count: int | None,
    equipment: EquipmentIn | None,
    make_ahead: str,
    occasion: str | None,
    date: dt.date | None,
) -> tuple[dict, list[Diner]]:
    rows = await _load_diners(session, diner_ids)
    table = as_table(rows)
    gear = (equipment or EquipmentIn()).model_dump()
    slots = _slots(structure)
    # The structure is re-validated here, not only where it was laid out: a client
    # can edit its counts between the two calls, and a menu composed against a
    # structure that does not add up should say so beside the dishes.
    shape = [issue.message for issue in validate(structure.n, slots)]
    proposal = await menu_compose.compose(
        slots,
        table,
        gear,
        make_ahead,
        occasion,
        date,
        await _notebook(session),
        diner_count=diner_count or 0,
    )
    proposal["warnings"] = shape + proposal["warnings"]
    proposal["context"] = _context(
        diners=table,
        diner_count=diner_count or 0,
        equipment=gear,
        occasion=occasion,
        date=date,
        make_ahead=make_ahead,
    )
    return proposal, rows


# A proposal keeps its nulls: `recipe_slug: null` is the slot the notebook could not
# fill, and a client has to be able to see it. (The structure routes above drop
# nulls because there an absent label is simply absent.)
@router.post("/compose", response_model=MenuProposal)
async def compose_menu(
    payload: ComposeRequest, session: AsyncSession = Depends(get_session)
) -> dict:
    """A dish per slot, from the notebook, with one line of reason each.

    No token: this reads the owner's own cards and writes nothing — the same rule as
    the structure routes, and local notebook mode has no token to send.
    """
    proposal, _ = await _compose(
        session,
        structure=payload.structure,
        diner_ids=payload.diners,
        diner_count=payload.diner_count,
        equipment=payload.equipment,
        make_ahead=payload.make_ahead,
        occasion=payload.occasion,
        date=payload.date,
    )
    return proposal


# ---------------------------------------------------------------------- events


def _snapshot(rows: list[Diner]) -> list[dict]:
    """Who was at the table, kept with the event: the diner table changes, and the
    menu was composed for these people and their constraints."""
    return [
        {"id": str(d.id), "name": d.name, "constraints": list(d.constraints or [])} for d in rows
    ]


async def _event(session: AsyncSession, event_id: uuid.UUID) -> Event:
    event = await session.get(Event, event_id)
    if event is None:
        raise HTTPException(404, f"No event with id {event_id}")
    return event


@events_router.get("", response_model=list[EventOut])
async def list_events(session: AsyncSession = Depends(get_session)) -> list[Event]:
    """Dated evenings first, newest at the top; undated drafts after them."""
    rows = await session.execute(
        select(Event).order_by(Event.at.desc().nullslast(), Event.created_at.desc())
    )
    return list(rows.scalars())


@events_router.get("/{event_id}", response_model=EventOut)
async def get_event(
    event_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> Event:
    return await _event(session, event_id)


@events_router.post(
    "", response_model=EventOut, status_code=201, dependencies=[Depends(require_token)]
)
async def create_event(
    payload: EventIn, session: AsyncSession = Depends(get_session)
) -> Event:
    """Keep an evening: its structure, who is coming, and its menu.

    A `proposal` the client already holds is stored as it is; without one the menu is
    composed here, so "birthday for eight, two celiac" is a single call.
    """
    date = payload.at.date() if payload.at else None
    if payload.proposal is None:
        proposal, rows = await _compose(
            session,
            structure=payload.structure,
            diner_ids=payload.diners,
            diner_count=payload.diner_count,
            equipment=payload.equipment,
            make_ahead=payload.make_ahead,
            occasion=payload.occasion,
            date=date,
        )
    else:
        rows = await _load_diners(session, payload.diners)
        proposal = payload.proposal.model_dump(mode="json")
        proposal["context"] = proposal.get("context") or _context(
            diners=as_table(rows),
            diner_count=payload.diner_count or 0,
            equipment=(payload.equipment or EquipmentIn()).model_dump(),
            occasion=payload.occasion,
            date=date,
            make_ahead=payload.make_ahead,
        )
    event = Event(
        title=payload.title,
        at=payload.at,
        occasion=payload.occasion,
        structure=[s.to_dict() for s in _slots(payload.structure)],
        courses=proposal["courses"],
        diners=_snapshot(rows),
        menu_proposal=proposal,
        make_ahead=payload.make_ahead,
    )
    session.add(event)
    await session.flush()
    await emit(session, EVENT, {"id": str(event.id), "action": "created"})
    return event


@events_router.post(
    "/{event_id}/swap", response_model=EventOut, dependencies=[Depends(require_token)]
)
async def swap_course(
    event_id: uuid.UUID,
    payload: SwapRequest,
    session: AsyncSession = Depends(get_session),
) -> Event:
    """Re-compose one course, holding the rest of the menu exactly as it is.

    The dish currently in the slot is excluded, and so is every other dish on the
    menu — a swap that proposes the same thing is not a swap.
    """
    event = await _event(session, event_id)
    stored = event.menu_proposal or {}
    context = stored.get("context") or {}
    gear = {**menu_compose.DEFAULT_EQUIPMENT, **(context.get("equipment") or {})}
    stored_date = context.get("date")
    date = (
        event.at.date()
        if event.at
        else (dt.date.fromisoformat(stored_date) if stored_date else None)
    )
    table = [
        {"name": d.get("name", ""), "constraints": list(d.get("constraints") or [])}
        for d in (event.diners or [])
    ]
    try:
        proposal = await menu_compose.swap(
            {"courses": event.courses or []},
            payload.slot,
            table,
            gear,
            event.make_ahead,
            event.occasion,
            date,
            await _notebook(session),
            diner_count=int(context.get("diner_count") or 0),
        )
    except IndexError as exc:
        raise HTTPException(422, str(exc)) from exc
    proposal["context"] = _context(
        diners=table,
        diner_count=int(context.get("diner_count") or 0),
        equipment=gear,
        occasion=event.occasion,
        date=date,
        make_ahead=event.make_ahead,
    )
    event.courses = proposal["courses"]
    event.menu_proposal = proposal
    await emit(session, EVENT, {"id": str(event.id), "action": "swapped", "slot": payload.slot})
    await session.refresh(event)
    return event


async def _unmet(session: AsyncSession, courses: list[dict], constraints: list[str]) -> list[str]:
    """The constraints this menu's courses do not actually meet, checked now.

    "Cooked for: Celiac" was printed from the guest list alone — nothing had ever
    checked the dishes against it. Two ways that went wrong: compose a menu without
    saying who is coming and then save the proposal naming a celiac, and the card
    claimed it; and an event's grammar check is a snapshot taken when the menu was
    composed, so editing a dish afterwards left `score 100 / issues []` standing forever
    and the card kept printing the claim. Paper outlives the software (CLAUDE.md §1, §10),
    so this is computed at print time from the recipes as they are now.
    """
    if not constraints:
        return []
    # A course with no recipe vouches for nothing. This returned "all constraints met"
    # for a menu of empty slots, so a proposal nobody had filled in yet printed
    # "Cooked for: Celiac" on a card (CLAUDE.md §1, §10).
    slugs = [c.get("recipe_slug") for c in courses if c.get("recipe_slug")]
    if len(slugs) < len(courses):
        return list(constraints)
    if not slugs:
        return list(constraints)
    rows = (
        await session.execute(
            select(Recipe)
            .where(Recipe.slug.in_(slugs))
            .options(selectinload(Recipe.versions))
        )
    ).scalars().all()
    unmet: list[str] = []
    for recipe in rows:
        current = next((v for v in recipe.versions if v.is_current), None)
        if current is None:
            continue
        result = evaluate({"gf": recipe.gf, "ingredients": current.ingredients or [],
                           "steps": current.steps or []},
                          constraints)
        for issue in result["issues"]:
            name = issue["constraint"]
            if name not in unmet:
                unmet.append(name)
    # A course whose recipe has gone missing cannot be vouched for either.
    if len({r.slug for r in rows}) < len(set(slugs)):
        return list(constraints)
    return [c for c in constraints if c in unmet]


@events_router.get("/{event_id}/menu.pdf", dependencies=[Depends(require_token)])
async def event_menu_card(
    event_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> Response:
    """The tasting-menu card for the table: one page, one line per course.

    Reasons, servings and the grammar's warnings stay on the cook's screen — a guest
    reads the courses. The constraints of everyone at the table run along the foot,
    which is the one place a menu is allowed to talk about the kitchen.
    """
    event = await _event(session, event_id)
    constraints: list[str] = []
    for diner in event.diners or []:
        for name in diner.get("constraints") or []:
            if name not in constraints:
                constraints.append(name)
    courses = list(event.courses or [])
    return Response(
        content=build_menu_card(
            event.title,
            courses,
            at=event.at,
            occasion=event.occasion,
            constraints=constraints,
            unmet=await _unmet(session, courses, constraints),
        ),
        media_type="application/pdf",
        headers={"content-disposition": 'inline; filename="menu.pdf"'},
    )


@events_router.delete(
    "/{event_id}", status_code=204, dependencies=[Depends(require_token)]
)
async def delete_event(
    event_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> Response:
    event = await _event(session, event_id)
    await session.delete(event)
    await emit(session, EVENT, {"id": str(event_id), "action": "deleted"})
    return Response(status_code=204)
