"""Turning rated answers into golden questions.

`harvest` proposes questions but refuses to fill in the expectation from what the system
returned — that would bake today's wrong answers into the ratchet. A thumbs up changes
that: a human looked at the answer and its citations and said *this was right*. That
verdict is the missing label, so a thumbs-up answer's cited books become the expectation
for its question. A thumbs-down is kept separately as a lead: either the eval is missing
a question or the shelf is missing a book.
"""

from __future__ import annotations

from .types import MessageSource, Msg, Promotion, Rated, Shelf

MIN_QUESTION_CHARS = 8


def books_cited(citations: list[dict], shelf: Shelf) -> list[str]:
    """Shelf ids from an answer's citations, in first-cited order.

    A citation the shelf does not recognise — the working recipe, a stale path — resolves
    to nothing and drops out rather than becoming a book nobody owns.
    """
    out: list[str] = []
    for c in citations or []:
        book = shelf.resolve(str(c.get("source_path") or ""))
        if book and book not in out:
            out.append(book)
    return out


def rated_from(messages: list[Msg]) -> list[Rated]:
    """Each rated assistant turn paired with the user turn just before it."""
    rated: list[Rated] = []
    last_user: dict[str, str] = {}
    for m in messages:
        if m.role == "user":
            last_user[m.conversation_id] = m.content
        elif m.role == "assistant" and m.feedback and m.conversation_id in last_user:
            rated.append(Rated(last_user[m.conversation_id], list(m.citations or []), m.feedback))
    return rated


def promote(rated: list[Rated], existing: set[str], shelf: Shelf) -> Promotion:
    """Which rated pairs become golden questions. Pure, given a shelf.

    `existing` is the set of question texts already in the golden set, lower-cased.
    """
    result = Promotion()
    seen: set[str] = set()
    for r in rated:
        q = " ".join(r.question.split()).strip()
        if len(q) < MIN_QUESTION_CHARS:
            continue
        books = books_cited(r.citations, shelf)
        if r.feedback == "down":
            result.poor.append((q, books))
            continue
        if r.feedback != "up":
            continue
        key = q.lower()
        if key in existing or key in seen:
            result.skipped_known += 1
            continue
        if not books:
            # A good answer with no shelf citation is not a retrieval case.
            result.skipped_uncited += 1
            continue
        seen.add(key)
        result.candidates.append({"q": q, "expect_any": books})
    return result


async def promote_from(source: MessageSource, shelf: Shelf, existing: set[str]) -> Promotion:
    """Read a conversation log and promote what a human rated well."""
    return promote(rated_from(await source.messages()), existing, shelf)


def render(result: Promotion) -> str:
    """The proposal a human reads before committing anything."""
    lines: list[str] = []
    if result.poor:
        lines.append(f"# {len(result.poor)} answers rated poor — leads, not entries:")
        for q, books in result.poor:
            lines.append(f"#   {q}  (cited: {', '.join(books) or 'nothing'})")
        lines.append("")
    lines.append(
        f"# {len(result.candidates)} new golden questions from thumbs-up answers "
        f"({result.skipped_known} already in the set, {result.skipped_uncited} uncited)"
    )
    import json

    for c in result.candidates:
        lines.append(f"    {json.dumps(c, ensure_ascii=False)},")
    return "\n".join(lines)
