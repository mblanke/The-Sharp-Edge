"""The kitchen event log and its live fan-out.

`emit()` writes one row and announces it twice: to this process's `EventBus`, and
through `pg_notify` to every other process on the same database. `listen_forever()`
is the other side of that bridge — a LISTEN on a dedicated connection that turns each
notification back into a bus publish. The bus drops any id it has already seen, so an
event emitted here and echoed back by Postgres reaches a subscriber once.

Topics: an event's topic is the part of its kind before the first dot (`timer.start`
→ `timer`); subscribing to `kitchen` — or to nothing — receives everything.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections import deque
from collections.abc import Iterable
from datetime import datetime, timezone

from sqlalchemy import and_, or_, select, text, tuple_
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.config import settings
from app.models.events import KitchenEvent, topic_of

__all__ = [
    "CHANNEL",
    "EVERYTHING",
    "EventBus",
    "Subscription",
    "as_wire",
    "bus",
    "emit",
    "listen_forever",
    "normalise_topics",
    "replay",
    "should_listen",
    "topic_of",
]

logger = logging.getLogger("sharp-edge.events")

#: Postgres NOTIFY channel; the payload is the event id.
CHANNEL = "kitchen"
#: The topic that receives every event.
EVERYTHING = "kitchen"
#: Most rows a single replay returns.
REPLAY_LIMIT = 500
#: Idle seconds before the LISTEN connection is pinged to prove it is alive.
LISTEN_HEARTBEAT_SECONDS = 60.0


def _aware(at: datetime) -> datetime:
    # SQLite hands timestamps back naive; they were written in UTC.
    return at if at.tzinfo is not None else at.replace(tzinfo=timezone.utc)


def as_wire(row: KitchenEvent) -> dict:
    """The shape every transport sends — one dict, JSON-safe."""
    return {
        "id": str(row.id),
        "at": _aware(row.at).isoformat(),
        "kind": row.kind,
        "topic": topic_of(row.kind),
        "payload": row.payload or {},
        "device": row.device,
        "actor": row.actor,
    }


def normalise_topics(topics: Iterable[str] | None) -> frozenset[str] | None:
    """None means everything; so does an empty list or one that names `kitchen`."""
    wanted = frozenset(t.strip() for t in (topics or ()) if t and t.strip())
    if not wanted or EVERYTHING in wanted:
        return None
    return wanted


class Subscription:
    """One subscriber's queue. Close it when the client goes away."""

    def __init__(self, owner: EventBus, queue: asyncio.Queue) -> None:
        self._owner = owner
        self._queue = queue

    async def get(self) -> dict:
        return await self._queue.get()

    def __aiter__(self) -> Subscription:
        return self

    async def __anext__(self) -> dict:
        return await self._queue.get()

    def close(self) -> None:
        self._owner._drop(self._queue)

    async def __aenter__(self) -> Subscription:
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.close()


class EventBus:
    """In-process fan-out. One per process, fed by `emit()` directly and by the
    Postgres listener; remembers recent ids so the two feeds never double-deliver."""

    def __init__(self, remember: int = 1024) -> None:
        self._queues: dict[asyncio.Queue, frozenset[str] | None] = {}
        self._seen: deque[str] = deque(maxlen=remember)
        self._seen_set: set[str] = set()

    def subscribe(self, topics: Iterable[str] | None = None) -> Subscription:
        queue: asyncio.Queue = asyncio.Queue()
        self._queues[queue] = normalise_topics(topics)
        return Subscription(self, queue)

    def _drop(self, queue: asyncio.Queue) -> None:
        self._queues.pop(queue, None)

    @property
    def subscribers(self) -> int:
        return len(self._queues)

    def publish(self, event: dict) -> bool:
        """Deliver to every matching subscriber. False when the id was already seen."""
        event_id = str(event["id"])
        if event_id in self._seen_set:
            return False
        if len(self._seen) == self._seen.maxlen:
            self._seen_set.discard(self._seen[0])
        self._seen.append(event_id)
        self._seen_set.add(event_id)
        topic = topic_of(event["kind"])
        for queue, wanted in list(self._queues.items()):
            if wanted is None or topic in wanted:
                queue.put_nowait(event)
        return True


bus = EventBus()


def _is_postgres(session: AsyncSession) -> bool:
    dialect = getattr(getattr(session, "bind", None), "dialect", None)
    return getattr(dialect, "name", "") == "postgresql"


async def emit(
    session: AsyncSession,
    kind: str,
    payload: dict | None = None,
    *,
    device: str | None = None,
    actor: str | None = None,
) -> KitchenEvent:
    """Record one event and announce it. Commits the session: an event is a fact
    about something that has already happened, and nothing is announced before it
    is on disk."""
    if not kind or not kind.strip():
        raise ValueError("an event needs a kind")
    row = KitchenEvent(kind=kind.strip(), payload=dict(payload or {}), device=device, actor=actor)
    session.add(row)
    await session.flush()
    wire = as_wire(row)
    if _is_postgres(session):
        await session.execute(text(f"SELECT pg_notify('{CHANNEL}', :id)"), {"id": wire["id"]})
    await session.commit()
    bus.publish(wire)
    return row


async def replay(
    session: AsyncSession,
    since: str,
    topics: Iterable[str] | None = None,
    *,
    limit: int = REPLAY_LIMIT,
) -> list[dict]:
    """Events after `since` — an event id or an ISO-8601 timestamp — oldest first.

    An id that is no longer in the table replays nothing rather than failing the
    stream: the client is reconnecting, and a stale cursor is not its mistake.
    Raises ValueError when `since` is neither an id nor a timestamp.
    """
    query = select(KitchenEvent).order_by(KitchenEvent.at, KitchenEvent.id).limit(limit)
    cursor = _parse_since(since)
    if isinstance(cursor, uuid.UUID):
        anchor = await session.get(KitchenEvent, cursor)
        if anchor is None:
            return []
        query = query.where(
            tuple_(KitchenEvent.at, KitchenEvent.id) > tuple_(_aware(anchor.at), anchor.id)
        )
    else:
        query = query.where(KitchenEvent.at > cursor)
    wanted = normalise_topics(topics)
    if wanted is not None:
        query = query.where(or_(*[_kind_in_topic(t) for t in sorted(wanted)]))
    rows = (await session.execute(query)).scalars().all()
    return [as_wire(r) for r in rows]


def _kind_in_topic(topic: str):
    escaped = topic.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return or_(KitchenEvent.kind == topic, KitchenEvent.kind.like(f"{escaped}.%", escape="\\"))


def _parse_since(since: str) -> uuid.UUID | datetime:
    since = since.strip()
    try:
        return uuid.UUID(since)
    except ValueError:
        pass
    try:
        parsed = datetime.fromisoformat(since)
    except ValueError as exc:
        raise ValueError("since must be an event id or an ISO-8601 timestamp") from exc
    return _aware(parsed)


# ------------------------------------------------------------- Postgres LISTEN


def should_listen(engine: AsyncEngine) -> bool:
    """LISTEN needs Postgres and the LIVE_LISTEN switch; tests run on SQLite and
    single-process deployments can turn it off — the in-process bus still works."""
    return bool(settings.live_listen) and engine.dialect.name == "postgresql"


async def listen_forever(
    engine: AsyncEngine,
    session_factory: async_sessionmaker[AsyncSession],
    *,
    retry_seconds: float = 5.0,
) -> None:
    """Hold a LISTEN on the kitchen channel for the life of the process, reconnecting
    whenever the connection drops. Each notification is an event id; the row is read
    back and published on the bus."""
    while True:
        try:
            await _listen_once(engine, session_factory)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning(
                "kitchen LISTEN dropped; reconnecting in %ss", retry_seconds, exc_info=True
            )
            await asyncio.sleep(retry_seconds)


async def _listen_once(
    engine: AsyncEngine, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    notifications: asyncio.Queue[str] = asyncio.Queue()

    def on_notify(_connection, _pid, _channel, payload: str) -> None:
        notifications.put_nowait(payload)

    async with engine.connect() as connection:
        raw = await connection.get_raw_connection()
        driver = raw.driver_connection  # the asyncpg connection itself
        await driver.add_listener(CHANNEL, on_notify)
        logger.info("kitchen LISTEN connected")
        try:
            while True:
                try:
                    event_id = await asyncio.wait_for(
                        notifications.get(), timeout=LISTEN_HEARTBEAT_SECONDS
                    )
                except asyncio.TimeoutError:
                    await driver.execute("SELECT 1")  # a dead socket raises here
                    continue
                await _publish_from_db(session_factory, event_id)
        finally:
            try:
                await driver.remove_listener(CHANNEL, on_notify)
            except Exception:  # the connection is usually the thing that broke
                pass


async def _publish_from_db(
    session_factory: async_sessionmaker[AsyncSession], event_id: str
) -> None:
    try:
        key = uuid.UUID(event_id)
    except ValueError:
        logger.warning("ignoring a kitchen notification that is not an event id: %r", event_id)
        return
    async with session_factory() as session:
        row = await session.get(KitchenEvent, key)
    if row is not None:
        bus.publish(as_wire(row))
