from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.auth import require_token
from app.db import get_session
from app.models import Conversation
from app.models.chat import Message
from app.schemas.chat import (
    BookOut,
    ChunkOut,
    ConversationFull,
    ConversationPatch,
    ConversationSummary,
    FeedbackIn,
    LibraryStatus,
)
from app.services.atlas_rag import atlas_rag
from app.services.coverage import THIN_CHUNKS, describe, indexed_chunk_counts
from app.services.shelf import resolve_path
from app.services.source_page import SourceError, extract_page, resolve_source

router = APIRouter(tags=["library"])


@router.get("/search", response_model=list[ChunkOut])
async def search(
    q: str = Query(min_length=2),
    top_k: int = Query(default=8, ge=1, le=20),
    book: str | None = None,
    fast: bool = False,
):
    """Fast retrieval from the Cooking corpus — vector + rerank, no LLM.
    `fast=true` is the first stage of a two-stage search: hybrid order, no rerank,
    ~10x quicker; clients replace it with the full result when that arrives.
    `book` restricts to one source file (client-side filter; `kind=` awaits
    chunk metadata from Atlas)."""
    chunks = await atlas_rag.retrieve(q, top_k=top_k, books=[book] if book else None, fast=fast)
    return [ChunkOut.model_validate(c) for c in chunks]


@router.get("/library/books", response_model=LibraryStatus)
async def library_books():
    """The shelf, reconciled against what is actually searchable.

    The file list and the index were never compared, so a book that failed to ingest
    looked exactly like one that worked. Several had been broken for months in silence —
    Under Pressure and The Flavor Bible still sealed in split archives, Modernist Cuisine
    represented by two chunks off a blurb file. Each entry now carries its coverage, and
    a null status means the lookup was unavailable, not that the book is missing.
    """
    health = await atlas_rag.health()
    counts = await indexed_chunk_counts()
    books: list[BookOut] = []
    mounted = False
    lib = settings.library_dir
    if lib:
        root = Path(lib)
        if root.is_dir():
            mounted = True
            for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
                if entry.name.startswith("."):
                    continue
                try:
                    size = entry.stat().st_size if entry.is_file() else None
                except OSError:
                    size = None
                status = chunks = note = None
                if counts:
                    # Sum by path prefix, not by book: a shelf entry can be one file, a
                    # folder holding one book in three formats, or a folder of many
                    # books (`_acquired` holds six) — and "not indexed" on a folder
                    # whose contents are all indexed would be the report lying.
                    # The entry is translated onto the *index's* root: the shelf is
                    # mounted at /library on Atlas while the index records
                    # /mnt/references/Cooking, so local paths must never be compared
                    # against facet keys directly.
                    prefix = f"{settings.rag_corpus_root.rstrip('/')}/{entry.name}"
                    # A book can be indexed under a *sibling* filename: a scan that OCR
                    # cannot read is transcribed to a `<stem>.txt` sidecar, and the
                    # chunks live there rather than under the PDF. Matching the exact
                    # name would report the PDF as "not indexed" while the book is in
                    # fact fully searchable — the report lying, which is the one thing
                    # it exists not to do. Same stem, same book (mirrors the .txt→.pdf
                    # indirection in services/source_page.resolve_source).
                    stem = prefix.rsplit(".", 1)[0] if entry.is_file() else prefix
                    chunks = sum(
                        n
                        for p, n in counts.items()
                        if p == prefix
                        or p.startswith(prefix + "/")
                        or (entry.is_file() and p.rsplit(".", 1)[0] == stem)
                    )
                    status = (
                        "indexed"
                        if chunks >= THIN_CHUNKS
                        else ("thin" if chunks else "missing")
                    )
                    book_id = resolve_path(prefix)
                    if book_id and status != "missing":
                        note = describe(book_id, chunks)
                    elif status == "missing":
                        note = f"{entry.name} — not indexed"
                    else:
                        note = f"only {chunks} passages — probably not really indexed"
                books.append(
                    BookOut(
                        name=entry.name,
                        kind="file" if entry.is_file() else "folder",
                        size_bytes=size,
                        status=status,
                        chunks=chunks,
                        note=note,
                    )
                )
    return LibraryStatus(mounted=mounted, library_dir=lib or None, books=books, rag_health=health)


@router.get("/conversations", response_model=list[ConversationSummary])
async def list_conversations(session: AsyncSession = Depends(get_session)):
    rows = (
        (await session.execute(select(Conversation).order_by(Conversation.created_at.desc()).limit(50)))
        .scalars()
        .all()
    )
    return [ConversationSummary.model_validate(c) for c in rows]


@router.get("/conversations/{conversation_id}", response_model=ConversationFull)
async def get_conversation(conversation_id: UUID, session: AsyncSession = Depends(get_session)):
    conversation = (
        await session.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .options(selectinload(Conversation.messages))
        )
    ).scalar_one_or_none()
    if conversation is None:
        raise HTTPException(404, "No such conversation")
    return ConversationFull.model_validate(conversation)


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationSummary,
    dependencies=[Depends(require_token)],
)
async def rename_conversation(
    conversation_id: UUID, payload: ConversationPatch, session: AsyncSession = Depends(get_session)
):
    conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(404, "No such conversation")
    conversation.title = payload.title.strip()
    await session.commit()
    return ConversationSummary.model_validate(conversation)


@router.delete("/conversations/{conversation_id}", status_code=204, dependencies=[Depends(require_token)])
async def delete_conversation(conversation_id: UUID, session: AsyncSession = Depends(get_session)):
    conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(404, "No such conversation")
    await session.delete(conversation)
    await session.commit()
    return Response(status_code=204)


@router.post(
    "/conversations/{conversation_id}/messages/{message_id}/feedback",
    status_code=204,
    dependencies=[Depends(require_token)],
)
async def message_feedback(
    conversation_id: UUID,
    message_id: UUID,
    payload: FeedbackIn,
    session: AsyncSession = Depends(get_session),
):
    """Thumbs up/down on an answer. Null clears it. Only assistant turns take a verdict."""
    message = await session.get(Message, message_id)
    if message is None or message.conversation_id != conversation_id:
        raise HTTPException(404, "No such message")
    if message.role != "assistant":
        raise HTTPException(422, "Only an answer can be rated")
    message.feedback = payload.feedback
    await session.commit()
    return Response(status_code=204)


@router.get("/library/source", dependencies=[Depends(require_token)])
async def library_source(path: str, page: int):
    """One page of a source book, as a one-page PDF.

    The point of the feature: extraction only has to be good enough to *find* the page,
    and then you read the real thing — layout, photographs and all — rather than a
    reconstruction that might have missed a line of the method.

    Requires a token. Everything else in the library is metadata or short quoted
    passages; this returns actual book content, and CLAUDE.md §1 keeps the corpus inside
    the local deployment. One page at a time, PDFs only — there is deliberately no route
    that hands over a whole book.
    """
    try:
        pdf = resolve_source(path, settings.library_dir)
        data = extract_page(pdf, page)
    except SourceError as exc:
        raise HTTPException(404, str(exc)) from exc

    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="page-{page}.pdf"',
            "Cache-Control": "private, max-age=3600",
        },
    )
