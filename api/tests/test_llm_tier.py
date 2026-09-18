import pytest

from app.services.citations import chunks_block, extract_citations
from app.services.llm import AnthropicProvider, TierViolation


async def test_anthropic_refuses_corpus_chunks():
    provider = AnthropicProvider()
    with pytest.raises(TierViolation):
        async for _ in provider.stream_chat([{"role": "user", "content": "x"}], has_corpus_chunks=True):
            pass


async def test_the_menu_composer_carries_no_corpus_while_the_library_is_a_hook():
    """The composer's brief is notebook titles — the owner's own writing — so it may
    truthfully declare `has_corpus_chunks=False`. That stays true only while
    `library_candidates` returns nothing: a shelf dish is corpus text, and the commit
    that adds one must flip the flag (and stay on the local router) for every call
    that carries it."""
    from app.services import menu_compose
    from app.services.menu_structure import Slot

    notebook = [
        {
            "slug": "pavlova", "title": "Berry Pavlova", "category": "Baking & Desserts",
            "gf": True, "status": "active", "noscale": False,
            "ingredients": [{"amount": 4, "unit": "", "name": "eggs"}],
            "steps": [{"text": "Bake low and slow."}],
        }
    ]

    class Recorder:
        def __init__(self):
            self.calls: list[dict] = []

        async def stream_chat(self, messages, *, has_corpus_chunks=False):
            self.calls.append({"messages": messages, "has_corpus_chunks": has_corpus_chunks})
            yield '[{"slug": "pavlova", "reason": "light"}]'

    slot = Slot("dessert", "small")
    assert await menu_compose.library_candidates(slot, {}) == []

    provider = Recorder()
    proposal = await menu_compose.compose(
        [slot], [], None, "none", None, None, notebook, None, diner_count=4, provider=provider
    )
    assert [c["recipe_slug"] for c in proposal["courses"]] == ["pavlova"]
    assert provider.calls and all(c["has_corpus_chunks"] is False for c in provider.calls)

    # and the cloud tier still refuses anything that does carry the shelf
    with pytest.raises(TierViolation):
        async for _ in AnthropicProvider().stream_chat(
            provider.calls[0]["messages"], has_corpus_chunks=True
        ):
            pass


def test_extract_citations_first_use_order_and_bounds():
    chunks = [
        {"title": "A", "source_path": "Cooking/a.pdf", "page": 1},
        {"title": "B", "source_path": "Cooking/b.pdf", "page": 2},
    ]
    answer = "Use B first [2], then A [1], B again [2], bogus [9]."
    cites = extract_citations(answer, chunks)
    assert [c["n"] for c in cites] == [2, 1]
    assert cites[0]["title"] == "B"


def test_chunks_block_numbering():
    block = chunks_block(
        [
            {"title": "Under Pressure", "heading": "Short Ribs", "page": 112, "text": "48h at 62C"},
            {"source_path": "Cooking/x.pdf", "text": "espagnole"},
        ]
    )
    assert block.startswith("[1] Under Pressure — Short Ribs p.112")
    assert "[2] Cooking/x.pdf" in block
