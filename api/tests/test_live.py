"""The live hub: the event log, the in-process bus, and both transports."""

import asyncio
import json
import uuid
from datetime import datetime, timezone
from urllib.parse import urlencode

import pytest
from sqlalchemy import select
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app
from app.models import KitchenEvent
from app.services.events import EventBus, bus, emit, normalise_topics, topic_of
from tests.conftest import TEST_TOKEN


class SSEProbe:
    """Drives the ASGI app directly. httpx's ASGITransport buffers a response until
    the app returns, and an event stream never returns on its own — this harness
    reads frames as they are sent and can hang up with `http.disconnect`."""

    def __init__(self, path: str, params: dict | None = None, headers: dict | None = None):
        query = urlencode(params or {}).encode()
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": query,
            "root_path": "",
            "headers": [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()],
            "server": ("test", 80),
            "client": ("probe", 1),
        }
        self._request_sent = False
        self._hangup = asyncio.Event()
        self._chunks: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._buffer = ""
        self.status: int | None = None
        self.headers: dict[str, str] = {}
        self._started = asyncio.Event()
        self.task = asyncio.create_task(app(scope, self._receive, self._send))

    async def _receive(self) -> dict:
        if not self._request_sent:
            self._request_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await self._hangup.wait()
        return {"type": "http.disconnect"}

    async def _send(self, message: dict) -> None:
        if message["type"] == "http.response.start":
            self.status = message["status"]
            self.headers = {k.decode(): v.decode() for k, v in message.get("headers", [])}
            self._started.set()
        elif message["type"] == "http.response.body":
            await self._chunks.put(message.get("body", b""))
            if not message.get("more_body", False):
                await self._chunks.put(None)

    async def started(self) -> "SSEProbe":
        await asyncio.wait_for(self._started.wait(), 3)
        return self

    async def _next_frame(self, timeout: float) -> str | None:
        while "\n\n" not in self._buffer:
            chunk = await asyncio.wait_for(self._chunks.get(), timeout)
            if chunk is None:
                return None
            self._buffer += chunk.decode()
        frame, _, self._buffer = self._buffer.partition("\n\n")
        return frame

    async def next_event(self, timeout: float = 3) -> dict | None:
        """The next `event:` frame's data; comments (`: ready`, `: keepalive`) are skipped."""
        while True:
            frame = await self._next_frame(timeout)
            if frame is None or not frame.startswith(":"):
                break
        if frame is None:
            return None
        lines = frame.splitlines()
        data = json.loads(next(x[6:] for x in lines if x.startswith("data: ")))
        assert f"id: {data['id']}" in lines
        assert f"event: {data['kind']}" in lines
        return data

    async def until_ready(self, timeout: float = 3) -> list[dict]:
        """Everything replayed before the `: ready` comment."""
        replayed = []
        while True:
            frame = await self._next_frame(timeout)
            assert frame is not None, "stream ended before ready"
            if frame == ": ready":
                return replayed
            lines = frame.splitlines()
            replayed.append(json.loads(next(x[6:] for x in lines if x.startswith("data: "))))

    async def nothing_for(self, seconds: float = 0.2) -> None:
        with pytest.raises(asyncio.TimeoutError):
            await self._next_frame(seconds)

    async def close(self) -> None:
        self._hangup.set()
        await asyncio.wait_for(self.task, 3)


async def post_event(client, auth, kind, payload=None, **extra):
    res = await client.post(
        "/api/v1/live/emit", json={"kind": kind, "payload": payload or {}, **extra}, headers=auth
    )
    assert res.status_code == 201, res.text
    return res.json()


# ------------------------------------------------------------------ the bus


def test_topic_is_the_part_before_the_first_dot():
    assert topic_of("timer.start") == "timer"
    assert topic_of("cook.session.finished") == "cook"
    assert topic_of("ping") == "ping"


def test_kitchen_and_empty_mean_everything():
    assert normalise_topics(None) is None
    assert normalise_topics([]) is None
    assert normalise_topics(["timer", "kitchen"]) is None
    assert normalise_topics([" timer ", "", "cook"]) == {"timer", "cook"}


async def test_bus_routes_by_topic_and_drops_repeats():
    local = EventBus(remember=2)
    timers = local.subscribe(["timer"])
    everything = local.subscribe(["kitchen"])
    event = {"id": str(uuid.uuid4()), "kind": "timer.start"}
    other = {"id": str(uuid.uuid4()), "kind": "cook.finished"}

    assert local.publish(event) is True
    assert local.publish(event) is False  # the LISTEN echo of our own emit
    assert local.publish(other) is True
    assert await timers.get() == event
    assert timers._queue.empty()
    assert await everything.get() == event
    assert await everything.get() == other

    # the memory is bounded: two newer ids push the first one out
    local.publish({"id": str(uuid.uuid4()), "kind": "x"})
    assert local.publish(event) is True

    assert local.subscribers == 2
    timers.close()
    everything.close()
    assert local.subscribers == 0


def test_listen_needs_postgres_and_the_switch(monkeypatch):
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.config import settings
    from app.services.events import should_listen

    sqlite = create_async_engine("sqlite+aiosqlite://")
    postgres = create_async_engine("postgresql+asyncpg://u:p@db/x")
    monkeypatch.setattr(settings, "live_listen", True)
    assert should_listen(sqlite) is False
    assert should_listen(postgres) is True
    monkeypatch.setattr(settings, "live_listen", False)
    assert should_listen(postgres) is False


# ------------------------------------------------------------------- emit


async def test_emit_writes_a_row_and_returns_it(client, auth, session_factory):
    body = await post_event(client, auth, "timer.start", {"seconds": 90}, device="ipad")
    assert body["kind"] == "timer.start"
    assert body["topic"] == "timer"
    assert body["payload"] == {"seconds": 90}
    assert body["device"] == "ipad"
    assert body["actor"] is None
    uuid.UUID(body["id"])
    assert datetime.fromisoformat(body["at"]).tzinfo is not None

    async with session_factory() as session:
        rows = (await session.execute(select(KitchenEvent))).scalars().all()
    assert [(r.kind, r.payload, r.device) for r in rows] == [("timer.start", {"seconds": 90}, "ipad")]


async def test_emit_requires_a_token_and_a_well_formed_kind(client, auth):
    res = await client.post("/api/v1/live/emit", json={"kind": "timer.start"})
    assert res.status_code == 401
    assert res.headers["content-type"].startswith("application/problem+json")
    for bad in ("", "Timer.Start", "timer start", "timer..start", "a" * 65):
        res = await client.post("/api/v1/live/emit", json={"kind": bad}, headers=auth)
        assert res.status_code == 422, bad


async def test_emit_service_publishes_to_the_bus(session_factory):
    subscription = bus.subscribe(["cook"])
    try:
        async with session_factory() as session:
            row = await emit(session, "cook.finished", {"slug": "goulash"}, actor="owner")
        event = await asyncio.wait_for(subscription.get(), 1)
    finally:
        subscription.close()
    assert event["id"] == str(row.id)
    assert event["payload"] == {"slug": "goulash"}
    assert event["actor"] == "owner"


# -------------------------------------------------------------------- SSE


async def test_sse_streams_an_emitted_event(client, auth):
    probe = await SSEProbe("/api/v1/live/sse", {"topics": "timer"}, auth).started()
    try:
        assert probe.status == 200
        assert probe.headers["content-type"].startswith("text/event-stream")
        assert probe.headers["x-accel-buffering"] == "no"
        assert probe.headers["cache-control"] == "no-cache"
        assert await probe.until_ready() == []

        sent = await post_event(client, auth, "timer.start", {"seconds": 600})
        got = await probe.next_event()
        assert got == sent
    finally:
        await probe.close()


async def test_sse_topic_filter_excludes_other_topics(client, auth):
    probe = await SSEProbe("/api/v1/live/sse", {"topics": "timer,cook"}, auth).started()
    try:
        await probe.until_ready()
        await post_event(client, auth, "shopping.checked")
        await post_event(client, auth, "timers.start")  # a different topic, not a prefix
        cook = await post_event(client, auth, "cook.finished")
        assert (await probe.next_event())["id"] == cook["id"]
        await probe.nothing_for()
    finally:
        await probe.close()


async def test_sse_without_topics_receives_everything(client, auth):
    probe = await SSEProbe("/api/v1/live/sse", headers=auth).started()
    try:
        await probe.until_ready()
        a = await post_event(client, auth, "timer.start")
        b = await post_event(client, auth, "shopping.checked")
        assert [(await probe.next_event())["id"], (await probe.next_event())["id"]] == [a["id"], b["id"]]
    finally:
        await probe.close()


async def test_sse_since_replays_after_an_event_id_then_streams(client, auth):
    first = await post_event(client, auth, "timer.start", {"n": 1})
    second = await post_event(client, auth, "timer.stop", {"n": 2})
    await post_event(client, auth, "cook.finished", {"n": 3})  # filtered by topic
    third = await post_event(client, auth, "timer.start", {"n": 4})

    probe = await SSEProbe(
        "/api/v1/live/sse", {"topics": "timer", "since": first["id"]}, auth
    ).started()
    try:
        assert [e["id"] for e in await probe.until_ready()] == [second["id"], third["id"]]
        live = await post_event(client, auth, "timer.stop", {"n": 5})
        assert (await probe.next_event())["id"] == live["id"]
    finally:
        await probe.close()


async def test_sse_since_accepts_a_timestamp_and_last_event_id(client, auth):
    first = await post_event(client, auth, "timer.start")
    second = await post_event(client, auth, "cook.finished")

    probe = await SSEProbe("/api/v1/live/sse", {"since": first["at"]}, auth).started()
    try:
        assert [e["id"] for e in await probe.until_ready()] == [second["id"]]
    finally:
        await probe.close()

    # the header EventSource sends on reconnect works the same way
    probe = await SSEProbe(
        "/api/v1/live/sse", headers={**auth, "Last-Event-ID": first["id"]}
    ).started()
    try:
        assert [e["id"] for e in await probe.until_ready()] == [second["id"]]
    finally:
        await probe.close()

    # a naive timestamp is read as UTC; one in the future replays nothing
    later = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    probe = await SSEProbe("/api/v1/live/sse", {"since": later}, auth).started()
    try:
        assert await probe.until_ready() == []
    finally:
        await probe.close()


async def test_sse_since_unknown_id_replays_nothing_and_garbage_is_422(client, auth):
    probe = await SSEProbe("/api/v1/live/sse", {"since": str(uuid.uuid4())}, auth).started()
    try:
        assert await probe.until_ready() == []
    finally:
        await probe.close()

    res = await client.get("/api/v1/live/sse", params={"since": "yesterday"}, headers=auth)
    assert res.status_code == 422
    assert res.headers["content-type"].startswith("application/problem+json")


async def test_sse_requires_a_token(client):
    res = await client.get("/api/v1/live/sse")
    assert res.status_code == 401
    assert res.headers["content-type"].startswith("application/problem+json")
    res = await client.get("/api/v1/live/sse", headers={"Authorization": "Bearer nope"})
    assert res.status_code == 401


async def test_sse_subscription_is_released_on_disconnect(client, auth):
    before = bus.subscribers
    probe = await SSEProbe("/api/v1/live/sse", headers=auth).started()
    await probe.until_ready()
    assert bus.subscribers == before + 1
    await probe.close()
    assert bus.subscribers == before


# -------------------------------------------------------------- WebSocket


def _wire(kind: str, payload: dict | None = None) -> dict:
    return {
        "id": str(uuid.uuid4()),
        "at": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "topic": topic_of(kind),
        "payload": payload or {},
        "device": None,
        "actor": None,
    }


def test_websocket_receives_events_for_its_topics():
    with TestClient(app) as tc:
        with tc.websocket_connect(f"/api/v1/live?topics=timer&token={TEST_TOKEN}") as ws:
            assert ws.receive_json() == {"type": "ready", "topics": ["timer"]}
            other = _wire("cook.finished")
            wanted = _wire("timer.start", {"seconds": 45})
            tc.portal.call(bus.publish, other)
            tc.portal.call(bus.publish, wanted)
            assert ws.receive_json() == wanted

        # the bearer header works too, and no topics means everything
        with tc.websocket_connect(
            "/api/v1/live", headers={"Authorization": f"Bearer {TEST_TOKEN}"}
        ) as ws:
            assert ws.receive_json() == {"type": "ready", "topics": ["kitchen"]}
            anything = _wire("shopping.checked")
            tc.portal.call(bus.publish, anything)
            assert ws.receive_json() == anything

    assert bus.subscribers == 0


def test_websocket_rejects_a_missing_or_wrong_token():
    with TestClient(app) as tc:
        for url in ("/api/v1/live", "/api/v1/live?token=nope"):
            with pytest.raises(WebSocketDisconnect) as info:
                with tc.websocket_connect(url):
                    pass
            assert info.value.code == 1008
