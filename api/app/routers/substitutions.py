"""/api/v1/substitutions — what to use instead.

A lookup in services/substitutions.py, which is a table: no token, nothing stored,
and fast enough to answer mid-cook. Constraints come either as names
(`?constraints=celiac,vegan`) or as the people at the table (`?diners=`), whose
constraints are unioned — the same two ways the recipe routes take them.

A name the table does not know is a 200 with `{term: null, options: []}`, not a
404: "no table answer" is a real answer a client shows as "ask the library", and a
404 would read as a broken route.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.routers.diners import load_diners
from app.schemas.diner import known_constraints
from app.schemas.substitution import SubstitutionOut
from app.services.substitutions import equipment_lookup, for_constraints, lookup

router = APIRouter(prefix="/substitutions", tags=["substitutions"])

NAME = Query(min_length=1, max_length=200, description="The ingredient to replace")


async def _constraints(
    session: AsyncSession, constraints: str | None, diners: str | None
) -> list[str]:
    """The union of the named constraints and the diners' own, each once.

    An unknown constraint name is a 422 rather than a silent skip: it would
    otherwise hand a celiac cook the options the misspelling failed to filter
    (CLAUDE.md §1).
    """
    wanted = [c for c in (constraints or "").split(",") if c.strip()]
    try:
        out = known_constraints(wanted)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    for diner in await load_diners(session, diners):
        for c in diner.constraints or []:
            if c not in out:
                out.append(c)
    return out


@router.get("", response_model=SubstitutionOut)
async def substitutions(
    name: str = NAME,
    constraints: str | None = None,
    diners: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """What to use instead of an ingredient, keeping only what is safe for
    whoever is eating."""
    wanted = await _constraints(session, constraints, diners)
    found = for_constraints(name, wanted) if wanted else lookup(name)
    return found or {"term": None, "options": []}


@router.get("/equipment", response_model=SubstitutionOut)
async def equipment_substitutions(name: str = NAME) -> dict:
    """What to use instead of a piece of gear. Constraints do not apply — no
    substitute pan is unsafe for a diner."""
    return equipment_lookup(name) or {"term": None, "options": []}
