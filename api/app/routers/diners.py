"""/api/v1/diners — who eats here.

A diner is a name and a list of constraints. The recipe routes take diner ids
(`GET /recipes?diners=a,b`, `GET /recipes/{slug}/constraints?diners=`) and
evaluate the current version against everyone named; the helpers that turn a
comma-separated id list into rows live here so both routes fail the same way.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_token
from app.db import get_session
from app.models import Diner
from app.schemas.diner import DinerIn, DinerOut

router = APIRouter(prefix="/diners", tags=["diners"])


def parse_diner_ids(raw: str | None) -> list[uuid.UUID]:
    """`a,b` → ids, in order and each once. 422 on anything that is not a UUID."""
    out: list[uuid.UUID] = []
    for part in (raw or "").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            value = uuid.UUID(part)
        except ValueError:
            raise HTTPException(422, f"'{part}' is not a diner id") from None
        if value not in out:
            out.append(value)
    return out


async def load_diners(session: AsyncSession, raw: str | None) -> list[Diner]:
    """The diners named in a `?diners=` parameter, in the order given. 404 names
    every id that does not exist — the client sent it, so it can fix it."""
    ids = parse_diner_ids(raw)
    if not ids:
        return []
    rows = (await session.execute(select(Diner).where(Diner.id.in_(ids)))).scalars().all()
    found = {d.id: d for d in rows}
    missing = [str(i) for i in ids if i not in found]
    if missing:
        raise HTTPException(404, f"No diner with id {', '.join(missing)}")
    return [found[i] for i in ids]


def as_table(diners: list[Diner]) -> list[dict]:
    """The shape services/constraints.evaluate_for_diners reads."""
    return [{"name": d.name, "constraints": list(d.constraints or [])} for d in diners]


async def _get(session: AsyncSession, diner_id: uuid.UUID) -> Diner:
    diner = await session.get(Diner, diner_id)
    if diner is None:
        raise HTTPException(404, f"No diner with id {diner_id}")
    return diner


@router.get("", response_model=list[DinerOut])
async def list_diners(session: AsyncSession = Depends(get_session)) -> list[Diner]:
    """The household first, then guests; by name within each."""
    rows = await session.execute(
        select(Diner).order_by(Diner.household.desc(), func.lower(Diner.name))
    )
    return list(rows.scalars())


@router.post("", response_model=DinerOut, status_code=201, dependencies=[Depends(require_token)])
async def create_diner(payload: DinerIn, session: AsyncSession = Depends(get_session)) -> Diner:
    diner = Diner(name=payload.name, constraints=payload.constraints, household=payload.household)
    session.add(diner)
    await session.commit()
    return diner


@router.put("/{diner_id}", response_model=DinerOut, dependencies=[Depends(require_token)])
async def update_diner(
    diner_id: uuid.UUID, payload: DinerIn, session: AsyncSession = Depends(get_session)
) -> Diner:
    diner = await _get(session, diner_id)
    diner.name = payload.name
    diner.constraints = payload.constraints
    diner.household = payload.household
    await session.commit()
    return diner


@router.delete("/{diner_id}", status_code=204, dependencies=[Depends(require_token)])
async def delete_diner(
    diner_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> Response:
    diner = await _get(session, diner_id)
    await session.delete(diner)
    await session.commit()
    return Response(status_code=204)
