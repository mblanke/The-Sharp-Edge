"""/api/v1/pantry — what the household has on hand.

Items are keyed by the shopping list's merge key (services/pantry.pantry_key), so
adding "yellow onion" to a pantry that already holds "Yellow Onions" is a no-op:
the first spelling stays. Every change is announced as a `pantry.changed` kitchen
event so a "what can I make" screen on another device re-ranks.

Reading needs no token, like the shopping list. Writes do.
"""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_token
from app.db import get_session
from app.models import PantryItem, ShoppingItem
from app.schemas.pantry import PantryAdd, PantryItemOut
from app.services.events import emit
from app.services.pantry import pantry_key

router = APIRouter(prefix="/pantry", tags=["pantry"])

EVENT = "pantry.changed"


async def _all(session: AsyncSession) -> list[PantryItem]:
    rows = await session.execute(select(PantryItem).order_by(func.lower(PantryItem.name)))
    return list(rows.scalars())


async def _add_names(session: AsyncSession, names: list[str]) -> list[str]:
    """Upsert by key; returns the keys that were actually new. Does not commit."""
    wanted: dict[str, str] = {}
    for raw in names:
        name = (raw or "").strip()
        key = pantry_key(name)
        if key and key not in wanted:
            wanted[key] = name
    if not wanted:
        return []
    existing = set(
        (await session.execute(select(PantryItem.key).where(PantryItem.key.in_(wanted)))).scalars()
    )
    added = [key for key in wanted if key not in existing]
    for key in added:
        session.add(PantryItem(key=key, name=wanted[key]))
    return added


@router.get("", response_model=list[PantryItemOut])
async def get_pantry(session: AsyncSession = Depends(get_session)) -> list[PantryItem]:
    return await _all(session)


@router.post("", response_model=list[PantryItemOut], dependencies=[Depends(require_token)])
async def add_items(
    payload: PantryAdd, session: AsyncSession = Depends(get_session)
) -> list[PantryItem]:
    added = await _add_names(session, payload.names)
    if added:
        await emit(session, EVENT, {"added": added})
    return await _all(session)


@router.post(
    "/from-shopping", response_model=list[PantryItemOut], dependencies=[Depends(require_token)]
)
async def from_shopping(session: AsyncSession = Depends(get_session)) -> list[PantryItem]:
    """Everything checked off the shopping list is now in the house. The list itself
    is left alone — clearing it is `DELETE /shopping?checked_only=true`."""
    checked = (
        await session.execute(
            select(ShoppingItem.name)
            .where(ShoppingItem.checked.is_(True))
            .order_by(ShoppingItem.created_at)
        )
    ).scalars()
    added = await _add_names(session, list(checked))
    if added:
        await emit(session, EVENT, {"added": added, "source": "shopping"})
    return await _all(session)


@router.delete("/{key}", status_code=204, dependencies=[Depends(require_token)])
async def remove_item(key: str, session: AsyncSession = Depends(get_session)) -> Response:
    item = (
        await session.execute(select(PantryItem).where(PantryItem.key == key))
    ).scalar_one_or_none()
    if item is None:
        # a name rather than a key — "Yellow Onions" finds "yellow onion"
        item = (
            await session.execute(select(PantryItem).where(PantryItem.key == pantry_key(key)))
        ).scalar_one_or_none()
    if item is None:
        raise HTTPException(404, f"Nothing in the pantry under '{key}'")
    removed = item.key
    await session.delete(item)
    await emit(session, EVENT, {"removed": [removed]})
    return Response(status_code=204)
