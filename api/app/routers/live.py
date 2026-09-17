"""The live hub: what happens on one screen shows up on the others.

Two transports over one bus. WebSocket for the apps; Server-Sent Events as the
fallback for anything that cannot hold a socket, with `since` (or `Last-Event-ID`)
replaying what a reconnecting client missed. A subscription is armed before the
replay is read, so nothing emitted in between falls through the gap.
"""

from __future__ import annotations

import asyncio
import json
import secrets
from contextlib import suppress

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth import require_token, token_configured
from app.config import settings
from app.db import get_session, get_sessionmaker
from app.services.events import EVERYTHING, Subscription, as_wire, bus, emit, replay

router = APIRouter(prefix="/live", tags=["live"])

#: Idle seconds between SSE comment lines that keep proxies from closing the stream.
KEEPALIVE_SECONDS = 15.0


class EmitRequest(BaseModel):
    """A generic event from a client. `kind` is dotted, topic first: `timer.start`."""

    kind: str = Field(pattern=r"^[a-z0-9_]+(\.[a-z0-9_]+)*$", max_length=64)
    payload: dict = Field(default_factory=dict)
    device: str | None = Field(default=None, max_length=64)


def parse_topics(raw: str | None) -> list[str]:
    return [t.strip() for t in (raw or "").split(",") if t.strip()]


def _sse(event: dict) -> str:
    return (
        f"id: {event['id']}\nevent: {event['kind']}\n"
        f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    )


@router.post("/emit", status_code=201, dependencies=[Depends(require_token)])
async def emit_event(payload: EmitRequest, session: AsyncSession = Depends(get_session)) -> dict:
    row = await emit(session, payload.kind, payload.payload, device=payload.device)
    return as_wire(row)


@router.get("/sse", dependencies=[Depends(require_token)])
async def live_sse(
    request: Request,
    topics: str | None = None,
    since: str | None = None,
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_sessionmaker),
):
    wanted = parse_topics(topics)
    cursor = since or request.headers.get("last-event-id")
    subscription = bus.subscribe(wanted)
    replayed: list[dict] = []
    try:
        if cursor:
            async with session_factory() as session:
                replayed = await replay(session, cursor, wanted)
    except ValueError as exc:
        subscription.close()
        raise HTTPException(422, str(exc)) from exc
    except BaseException:
        subscription.close()
        raise

    async def stream():
        try:
            seen = {event["id"] for event in replayed}
            for event in replayed:
                yield _sse(event)
            yield ": ready\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(subscription.get(), timeout=KEEPALIVE_SECONDS)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if event["id"] in seen:
                    continue  # emitted during the replay read; already sent
                yield _sse(event)
        finally:
            subscription.close()

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _ws_authorised(websocket: WebSocket, token: str | None) -> bool:
    """Bearer header, or `?token=` — a browser's WebSocket cannot set headers.
    Fails closed on the placeholder token, like require_token."""
    if not token_configured():
        return False
    header = websocket.headers.get("authorization", "")
    candidate = token or (header[7:] if header.lower().startswith("bearer ") else "")
    return bool(candidate) and secrets.compare_digest(candidate, settings.api_token)


async def _pump(subscription: Subscription, websocket: WebSocket) -> None:
    async for event in subscription:
        await websocket.send_json(event)


async def _watch(websocket: WebSocket) -> None:
    """Read until the client goes away. Inbound frames are ignored — emitting goes
    through POST /live/emit so every event is on disk before it is announced."""
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return


@router.websocket("")
async def live_ws(websocket: WebSocket, topics: str | None = None, token: str | None = None):
    if not _ws_authorised(websocket, token):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await websocket.accept()
    wanted = parse_topics(topics)
    subscription = bus.subscribe(wanted)
    try:
        await websocket.send_json({"type": "ready", "topics": wanted or [EVERYTHING]})
        tasks = {
            asyncio.create_task(_pump(subscription, websocket)),
            asyncio.create_task(_watch(websocket)),
        }
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        for task in pending:
            with suppress(asyncio.CancelledError):
                await task
        for task in done:
            if not task.cancelled():
                task.exception()  # a closed socket; nothing to do with it
    except WebSocketDisconnect:
        pass
    finally:
        subscription.close()
