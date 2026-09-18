"""/api/v1/equipment — the batterie.

What the kitchen owns. The arithmetic over it is services/equipment.py (scale
ceilings, missing gear, shared-gear GF risk); this router only keeps the list, and
the recipe routes read it.

Every change is announced as an `equipment.changed` kitchen event, so a scale
stepper on another device re-reads its ceiling. Reading needs no token, like the
pantry and the shopping list; writes do.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_token
from app.db import get_session
from app.models import Equipment
from app.schemas.equipment import EquipmentIn, EquipmentOut
from app.services.events import emit

router = APIRouter(prefix="/equipment", tags=["equipment"])

EVENT = "equipment.changed"


async def inventory(session: AsyncSession) -> list[dict]:
    """The whole batterie in the shape services/equipment.py reads. The recipe
    routes call this, so the translation from row to item lives in one place."""
    rows = (await session.execute(select(Equipment))).scalars().all()
    return [row.as_item() for row in rows]


async def _all(session: AsyncSession) -> list[Equipment]:
    rows = await session.execute(
        select(Equipment).order_by(Equipment.kind, func.lower(Equipment.name))
    )
    return list(rows.scalars())


async def _get(session: AsyncSession, equipment_id: uuid.UUID) -> Equipment:
    row = await session.get(Equipment, equipment_id)
    if row is None:
        raise HTTPException(404, f"No equipment with id {equipment_id}")
    return row


def _apply(row: Equipment, payload: EquipmentIn) -> None:
    row.kind = payload.kind
    row.name = payload.name
    row.capacity_ml = payload.capacity_ml
    row.width_mm = payload.width_mm
    row.depth_mm = payload.depth_mm
    row.count = payload.count
    row.gf_dedicated = payload.gf_dedicated
    row.notes = payload.notes


@router.get("", response_model=list[EquipmentOut])
async def list_equipment(session: AsyncSession = Depends(get_session)) -> list[Equipment]:
    """Grouped by kind, by name within each — the order the batterie is laid out in."""
    return await _all(session)


@router.post("", response_model=EquipmentOut, status_code=201, dependencies=[Depends(require_token)])
async def add_equipment(
    payload: EquipmentIn, session: AsyncSession = Depends(get_session)
) -> Equipment:
    row = Equipment()
    _apply(row, payload)
    session.add(row)
    await session.flush()
    await emit(session, EVENT, {"added": [str(row.id)], "name": row.name})
    return row


@router.put("/{equipment_id}", response_model=EquipmentOut, dependencies=[Depends(require_token)])
async def update_equipment(
    equipment_id: uuid.UUID,
    payload: EquipmentIn,
    session: AsyncSession = Depends(get_session),
) -> Equipment:
    row = await _get(session, equipment_id)
    _apply(row, payload)
    await emit(session, EVENT, {"changed": [str(row.id)], "name": row.name})
    return row


@router.delete("/{equipment_id}", status_code=204, dependencies=[Depends(require_token)])
async def delete_equipment(
    equipment_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> Response:
    row = await _get(session, equipment_id)
    name = row.name
    await session.delete(row)
    await emit(session, EVENT, {"removed": [str(equipment_id)], "name": name})
    return Response(status_code=204)
