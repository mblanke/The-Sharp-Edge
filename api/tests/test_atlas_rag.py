import httpx
import pytest
from fastapi import HTTPException

from app.config import settings
from app.services.atlas_rag import AtlasRag, _in_scope


def make_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://rag.test")


CHUNKS = [
    {"text": "sous vide short ribs 48h", "source_path": "Cooking/keller-under-pressure.epub", "source_folder": "Cooking", "page": 112, "score": 0.9},
    {"text": "buffer overflow exploitation", "source_path": "Security/sans-660.pdf", "source_folder": "Security", "page": 4, "score": 0.88},
    {"text": "espagnole base", "source_path": "/mnt/references/Cooking/professional-chef.pdf", "source_folder": "", "page": 300, "score": 0.8},
    {"text": "ml pipelines", "source_path": "AI/mlops.pdf", "source_folder": "AI", "page": 9, "score": 0.7},
]


async def test_retrieve_filters_to_cooking():
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/retrieve"
        return httpx.Response(200, json={"chunks": CHUNKS})

    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    out = await rag.retrieve("short ribs", top_k=8)
    paths = [c["source_path"] for c in out]
    assert paths == [
        "Cooking/keller-under-pressure.epub",
        "/mnt/references/Cooking/professional-chef.pdf",
    ]


async def test_retrieve_caps_top_k():
    many = [
        {"text": f"c{i}", "source_path": f"Cooking/book{i}.pdf", "source_folder": "Cooking"}
        for i in range(20)
    ]

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"chunks": many})

    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    out = await rag.retrieve("x", top_k=5)
    assert len(out) == 5


async def test_retrieve_unreachable_is_502():
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    with pytest.raises(HTTPException) as exc:
        await rag.retrieve("x")
    assert exc.value.status_code == 502


async def test_health_degrades_gracefully():
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    health = await rag.health()
    assert health["ok"] is False


def test_in_scope_variants():
    assert _in_scope({"source_folder": "Cooking"}, "Cooking")
    assert _in_scope({"source_path": "Cooking/x.pdf"}, "Cooking")
    assert _in_scope({"source_path": "/mnt/references/Cooking/x.pdf"}, "Cooking")
    assert not _in_scope({"source_path": "Security/x.pdf", "source_folder": "Security"}, "Cooking")
    assert _in_scope({"source_path": "anything"}, "")  # empty folder = no filter


async def test_retrieve_scopes_the_folder_server_side():
    """rag-api grew a `source_folder` parameter, so the whole top_k budget buys cooking
    results instead of being spent on the rest of the corpus and then discarded."""
    seen: list[dict] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"chunks": CHUNKS})

    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    await rag.retrieve("espagnole", top_k=8)
    assert seen[0]["source_folder"] == settings.rag_source_folder


async def test_retrieve_book_scope_still_filters_client_side():
    """rag-api can scope to a folder but not to a single file, so book scope keeps its
    client-side filter — with extra recall, but no longer the doubled over-fetch that
    existed only to survive filtering the whole corpus down to Cooking."""
    seen_top_k: list[int] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen_top_k.append(json.loads(request.content)["top_k"])
        return httpx.Response(200, json={"chunks": CHUNKS})

    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    out = await rag.retrieve("espagnole", top_k=8, books=["professional-chef.pdf"])
    assert [c["source_path"] for c in out] == ["/mnt/references/Cooking/professional-chef.pdf"]
    assert seen_top_k[0] >= 32


async def test_retrieve_book_scope_matches_basename_case_insensitive():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"chunks": CHUNKS})

    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    out = await rag.retrieve("ribs", books=["Keller-Under-Pressure.EPUB"])
    assert [c["source_path"] for c in out] == ["Cooking/keller-under-pressure.epub"]
    # never leaks outside the Cooking folder even if the name would match
    out = await rag.retrieve("ribs", books=["sans-660.pdf"])
    assert out == []


# --- retrieval cache: a repeated question must not pay Atlas's rerank again ---


def counting(chunks_by_call=None, fail_first=False):
    """Handler that counts /retrieve calls; returns `chunks_by_call[i]` (default CHUNKS)."""
    calls = {"n": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if fail_first and calls["n"] == 1:
            raise httpx.ConnectError("boom")
        chunks = chunks_by_call[calls["n"] - 1] if chunks_by_call else CHUNKS
        return httpx.Response(200, json={"chunks": chunks})

    return handler, calls


async def test_repeat_query_served_from_cache():
    handler, calls = counting()
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    first = await rag.retrieve("Beurre blanc?", as_passages=False)
    second = await rag.retrieve("beurre  blanc", as_passages=False)
    assert second == first and first
    assert calls["n"] == 1


async def test_different_books_not_shared():
    handler, calls = counting()
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    await rag.retrieve("short ribs", as_passages=False, books=["keller-under-pressure.epub"])
    await rag.retrieve("short ribs", as_passages=False)
    assert calls["n"] == 2


async def test_empty_result_not_cached():
    handler, calls = counting(chunks_by_call=[[], CHUNKS])
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    assert await rag.retrieve("x", as_passages=False) == []
    assert await rag.retrieve("x", as_passages=False)
    assert calls["n"] == 2


async def test_unreachable_not_cached():
    handler, calls = counting(fail_first=True)
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    with pytest.raises(HTTPException):
        await rag.retrieve("x", as_passages=False)
    assert await rag.retrieve("x", as_passages=False)
    assert calls["n"] == 2


async def test_expired_entry_refetches(monkeypatch):
    import app.services.atlas_rag as mod

    now = [1000.0]
    monkeypatch.setattr(mod.time, "monotonic", lambda: now[0])
    handler, calls = counting()
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    await rag.retrieve("x", as_passages=False)
    now[0] += mod._CACHE_TTL_S + 1
    await rag.retrieve("x", as_passages=False)
    assert calls["n"] == 2


async def test_cache_is_bounded(monkeypatch):
    import app.services.atlas_rag as mod

    monkeypatch.setattr(mod, "_CACHE_MAX", 2)
    handler, calls = counting()
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    for q in ("a", "b", "c"):
        await rag.retrieve(q, as_passages=False)
    assert len(rag._cache) == 2
    await rag.retrieve("a", as_passages=False)  # evicted, so refetched
    assert calls["n"] == 4


# --- slice 3: no query expansion; a rerank-free fast stage ---


def recording():
    """Handler that records every /retrieve body and answers with CHUNKS."""
    bodies: list[dict] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        import json

        if request.url.path == "/retrieve":
            bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"chunks": CHUNKS})

    return handler, bodies


async def test_retrieve_never_asks_for_query_expansion():
    handler, bodies = recording()
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    await rag.retrieve("how does Keller cook short ribs", top_k=8)
    assert bodies and all(b["expand"] is False for b in bodies)
    assert all(b["rerank"] is True for b in bodies)


async def test_fast_stage_skips_rerank_and_extra_round_trips():
    handler, bodies = recording()
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    out = await rag.retrieve("how does Keller cook short ribs", top_k=8, fast=True)
    assert out
    assert len(bodies) == 1  # no named-book second search
    assert bodies[0]["rerank"] is False and bodies[0]["expand"] is False


async def test_fast_and_full_never_share_a_cache_entry():
    handler, bodies = recording()
    rag = AtlasRag(base_url="http://rag.test", client=make_client(handler))
    await rag.retrieve("short ribs", as_passages=False, fast=True)
    await rag.retrieve("short ribs", as_passages=False)
    assert [b["rerank"] for b in bodies] == [False, True]
