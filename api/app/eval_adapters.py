"""This app's answers to evalkit's three seams.

`evalkit` knows nothing about The Sharp Edge — it asks for a shelf, a retriever and a
message source (see `evalkit/types.py`). These are the ones that read the Cooking shelf,
the Atlas rag-api and this app's conversation log. Pointing the same ratchet at another
corpus means writing three more classes like these, not forking the harness.
"""

from __future__ import annotations

from sqlalchemy import select

from evalkit.types import Msg

from .services.atlas_rag import AtlasRag
from .services.coverage import indexed_book_ids
from .services.shelf import resolve_path


class AtlasShelf:
    """Book identity for the Cooking shelf: `services/shelf.py` plus Qdrant coverage."""

    def resolve(self, source_path: str) -> str | None:
        return resolve_path(source_path)

    async def indexed_ids(self) -> set[str]:
        return await indexed_book_ids()


class AtlasRetriever:
    """Retrieval through the Atlas rag-api (§9). Owns its client; close it when done."""

    def __init__(self, rag: AtlasRag | None = None) -> None:
        self._rag = rag or AtlasRag()

    async def retrieve(self, question: str, top_k: int) -> list[dict]:
        return await self._rag.retrieve(question, top_k=top_k)

    async def aclose(self) -> None:
        await self._rag.aclose()


class DbMessages:
    """The conversation log, oldest first within each conversation."""

    def __init__(self, session_factory=None) -> None:
        self._session_factory = session_factory

    async def messages(self) -> list[Msg]:
        from .db import SessionLocal
        from .models.chat import Message

        factory = self._session_factory or SessionLocal
        async with factory() as session:
            rows = (
                await session.execute(
                    select(
                        Message.conversation_id,
                        Message.role,
                        Message.content,
                        Message.citations,
                        Message.feedback,
                    ).order_by(Message.conversation_id, Message.created_at)
                )
            ).all()
        return [
            Msg(
                conversation_id=str(conversation_id),
                role=role,
                content=content or "",
                citations=list(citations or []),
                feedback=feedback,
            )
            for conversation_id, role, content, citations, feedback in rows
        ]
