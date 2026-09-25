import json
import re
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.config import settings
from app.db import get_session, get_sessionmaker
from app.models import Conversation, Message, Recipe
from app.schemas.chat import AskRequest
from app.services.gf_audit import hyphenated, risks_for, scan_steps, scanned, strip_invisible
from app.services.atlas_rag import atlas_rag
from app.services.attribution import check as check_attribution
from app.services.attribution import prompt_preamble
from app.services.citations import SYSTEM_PROMPT, chunks_block, extract_citations
from app.services.llm import get_provider
from app.services.query_rewrite import standalone_query, suggest_followups

router = APIRouter(tags=["ask"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _recipe_context(
    session: AsyncSession, slug: str | None
) -> tuple[str, str, dict | None, bool, list[dict]]:
    """Returns (system-prompt context, retrieval hint, {title, slug} or None, risky,
    and the risks themselves — rows and method — for the answer to be read against)."""
    if not slug:
        return "", "", None, False, []
    recipe = (
        await session.execute(
            select(Recipe).where(Recipe.slug == slug).options(selectinload(Recipe.versions))
        )
    ).scalar_one_or_none()
    if recipe is None:
        return "", "", None, False, []
    current = next((v for v in recipe.versions if v.is_current), None)
    # The owner's `gf` flag went to the model bare. The app's own audit may disagree
    # with it — that is the whole reason the audit exists — and handing a model
    # "gf: true" with nothing beside it invites it to repeat the claim in its own
    # words, which is the app laundering an unchecked flag through an assistant
    # (CLAUDE.md §1). The risks travel with the claim they qualify.
    audit = scanned(current.ingredients if current else [],
                    current.steps if current else [])
    payload = {
        "title": recipe.title,
        "category": recipe.category,
        "base_yield": recipe.base_yield,
        "yield_word": recipe.yield_word,
        "gf": recipe.gf,
        "gf_risks": audit["risks"],
        "gf_method_risks": audit["method_risks"],
        "ingredients": current.ingredients if current else [],
        "steps": current.steps if current else [],
        "notes": current.notes if current else [],
    }
    ctx = (
        "\n\nThe user is currently looking at this recipe from their notebook; "
        "treat it as the working context and cite it as [R] when you draw on it:\n"
        + json.dumps(payload, ensure_ascii=False)
    )
    if audit["risks"] or audit["method_risks"]:
        ctx += (
            "\n\nThis recipe's own hidden-gluten audit found the risks listed in "
            "`gf_risks` and `gf_method_risks` above. Do not describe it as gluten-free "
            "without naming them, whatever the `gf` flag says."
        )
    # retrieval hint: title + key ingredient heads ground technique questions
    heads = [
        str(i.get("name", "")).split(",")[0].strip()
        for i in (current.ingredients if current else [])[:6]
    ]
    hint = f"{recipe.title}: {', '.join(h for h in heads if h)}"
    return (ctx, hint, {"title": recipe.title, "slug": recipe.slug},
            bool(audit["risks"] or audit["method_risks"]),
            risks_for(current.ingredients if current else [],
                      current.steps if current else []))


#: The app captures in en/fr/de/ro (`services/ingredients`) and this spoke English, so
#: "kann ich das ersetzen?" or "pot să înlocuiesc?" got no reference card. The words are
#: folded and ASCII for the same reason the gluten rules are (see `gf_audit`).
_GF_TRIGGERS = re.compile(
    r"substitut|replace|swap|instead of|gluten|celiac|coeliac|\bgf\b|"
    r"soy sauce|worcestershire|tamari|"
    r"ersetz|ersatz|austausch|statt|zoliakie|glutenfrei|weizen|"
    # "cœliaque" reaches here as "coeliaque": the ligature is folded by
    # `strip_invisible`, which the ASCII "coeliac" above never matched.
    r"remplac|a la place|sans gluten|c(o)?eliaque|"
    r"inlocui|in loc de|fara gluten|celiac[a-z]*\b",
    re.I,
)


def _asks_about_gluten(question: str) -> bool:
    """The trigger words, or any gluten rule at all.

    The keyword list knew "soy sauce" and not "sauce soja", "Sojasauce" or "sos de
    soia" — the spellings the gluten rules themselves list. So the rules are the
    trigger too: a question that names a thing the audit would flag gets the reference,
    in whichever of the four languages it names it."""
    folded = strip_invisible(question)
    return bool(_GF_TRIGGERS.search(folded) or scan_steps([{"text": question}]))


async def _gf_guard(session: AsyncSession, question: str, risky: bool = False) -> str:
    """The hidden-gluten reference, appended so the assistant's advice is celiac-safe.

    Triggered by the question *or* by the recipe in scope already carrying a risk. A
    keyword list is a guess at how somebody will phrase a question — "can my sister eat
    this?" is not on it, and nor was anything in the other three languages this app
    captures in. If the recipe on screen has hidden gluten in it, the reference belongs
    in the prompt whatever the question says (CLAUDE.md §1).
    """
    if not risky and not _asks_about_gluten(question):
        return ""
    recipe = (
        await session.execute(
            select(Recipe)
            .where(Recipe.slug == "gf-reference")
            .options(selectinload(Recipe.versions))
        )
    ).scalar_one_or_none()
    if recipe is None:
        return ""
    current = next((v for v in recipe.versions if v.is_current), None)
    if current is None:
        return ""
    lines = [s.get("text", "") for s in current.steps] + list(current.notes or [])
    return (
        "\n\nCeliac safety — a household member has celiac disease. When suggesting "
        "ingredients or substitutions, check them against this hidden-gluten "
        "reference and flag anything risky:\n- " + "\n- ".join(x for x in lines if x)
    )


#: A gluten-free assertion in the model's own words, and the negations that reverse it.
_GF_ASSERTION = re.compile(
    r"gluten[- ]?free|glutenfrei|sans gluten|fara gluten|\bgf\b|c(o)?eliac[- ]safe|"
    r"safe for (a |the |your |any )?(c(o)?eliac|gluten)|no gluten|without gluten|"
    r"kein gluten|pas de gluten|nu (are|contine) gluten",
    re.I,
)
_NEGATED = re.compile(
    r"\b(not|isn't|isnt|aren't|never|no longer|cannot|can't|nicht|kein|pas|nu|non|"
    r"n'est|nu este)\b[^.!?\n]{0,40}$",
    re.I,
)


def gf_correction(answer: str, risks: list[dict]) -> str:
    """What the app adds when the model has said "gluten-free" over a recipe whose own
    audit disagrees — and the answer has not named what the audit found.

    The prompt carries the risks and the instruction not to describe the recipe as
    gluten-free without naming them. A prompt is a request. An 8B local model that
    ignores it streamed "gluten-free and safe for celiacs" straight through to the
    screen, and the app persisted it verbatim with its own citation chips beside it —
    the one word every other surface is forbidden to print, laundered through an
    assistant (CLAUDE.md §1). `ungrounded` and `attribution` already read the answer
    after the fact; this is the same shape for the constraint that costs more.

    A negated assertion ("this is not gluten-free because of the soy sauce") is the
    model doing its job. So is an assertion that names every risk. Anything else
    gets the audit's findings appended, in the app's voice, into the same message.
    """
    if not risks:
        return ""
    folded = strip_invisible(answer)
    asserted = any(
        not _NEGATED.search(folded[max(0, m.start() - 60):m.start()])
        for m in _GF_ASSERTION.finditer(folded)
    )
    if not asserted:
        return ""
    missing: list[str] = []
    for r in risks:
        if re.search(hyphenated(r["term"]), folded, re.I):
            continue
        line = f"{r['ingredient'].split(',')[0].strip()} ({r['why']})"
        if line not in missing:
            missing.append(line)
    if not missing:
        return ""
    return ("\n\nNot gluten-free as written — the notebook's own hidden-gluten check "
            "found: " + " · ".join(missing) + ".")


@router.post("/ask")
async def ask(
    payload: AskRequest,
    session: AsyncSession = Depends(get_session),
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_sessionmaker),
):
    # conversation setup + user message persisted before streaming starts
    if payload.conversation_id:
        conversation = (
            await session.execute(
                select(Conversation)
                .where(Conversation.id == payload.conversation_id)
                .options(selectinload(Conversation.messages))
            )
        ).scalar_one_or_none()
    else:
        conversation = None
    if conversation is None:
        conversation = Conversation(id=uuid.uuid4(), title=payload.question[:80])
        session.add(conversation)
    history = [
        {"role": m.role, "content": m.content}
        for m in (conversation.messages if conversation.messages else [])
    ]
    session.add(Message(conversation_id=conversation.id, role="user", content=payload.question))
    await session.commit()
    conversation_id = str(conversation.id)

    provider = get_provider()
    recipe_ctx, recipe_hint, recipe_ref, recipe_risky, recipe_risks = await _recipe_context(
        session, payload.scope.recipe_slug
    )

    # Follow-ups retrieve on a standalone rewrite ("what about with lamb?" alone
    # finds nothing). Local provider only — history can carry corpus text.
    retrieval_query = await standalone_query(payload.question, history, provider)
    if recipe_hint:
        # ground technique questions in the working recipe's actual ingredients
        retrieval_query = f"{retrieval_query} ({recipe_hint})"
    chunks = await atlas_rag.retrieve(
        retrieval_query, top_k=payload.top_k, books=payload.scope.books or None
    )

    # A question can name an authority the shelf doesn't hold. Asked six times, "how does
    # Escoffier build an espagnole?" was answered six times in Escoffier's name from the
    # CIA and the FCI — there is no Escoffier here. The note goes in front of the
    # excerpts, because a correction placed after them reads as commentary on the sources
    # rather than as a constraint on the answer.
    attribution = check_attribution(payload.question, chunks)
    user_content = payload.question
    if chunks:
        preamble = prompt_preamble(attribution)
        user_content += "\n\n" + (preamble + "\n\n" if preamble else "") + (
            "Source excerpts (cite these — put the bracket number, e.g. [2], "
            "immediately after every claim you take from one):\n" + chunks_block(chunks)
        )
    gf_ctx = await _gf_guard(session, payload.question, risky=recipe_risky)
    messages = (
        [{"role": "system", "content": SYSTEM_PROMPT + gf_ctx + recipe_ctx}]
        + history
        + [{"role": "user", "content": user_content}]
    )

    async def stream():
        yield _sse("meta", {"conversation_id": conversation_id, "chunks": len(chunks)})
        answer_parts: list[str] = []
        try:
            async for token in provider.stream_chat(messages, has_corpus_chunks=bool(chunks)):
                answer_parts.append(token)
                yield _sse("token", {"t": token})
        except Exception as exc:  # surfaced to the client instead of a dead stream
            yield _sse("error", {"detail": str(exc)})
            return
        answer = "".join(answer_parts)
        # Read the answer, not only the prompt: the audit's findings follow a
        # gluten-free claim into the same message, so every client shows them.
        correction = gf_correction(answer, recipe_risks)
        if correction:
            answer += correction
            yield _sse("token", {"t": correction})
        # No fabricated fallback: an answer without [n] markers reports itself as
        # ungrounded rather than borrowing the top chunks' credibility.
        citations = extract_citations(answer, chunks, recipe=recipe_ref)
        ungrounded = bool(chunks) and not citations
        # The request-scoped session can be torn down before the stream drains;
        # persist on a session owned by the generator itself.
        message_id = uuid.uuid4()
        async with session_factory() as write_session:
            write_session.add(
                Message(
                    id=message_id,
                    conversation_id=uuid.UUID(conversation_id),
                    role="assistant",
                    content=answer,
                    citations=citations,
                )
            )
            await write_session.commit()
        sources = [
            {
                "n": i + 1,
                "title": c.get("title"),
                "source_path": c.get("source_path"),
                "heading": c.get("heading"),
                "page": c.get("page"),
                # Enough to hold a complete recipe: the source panel's "draft into
                # notebook" sends exactly this text, and a draft cut off mid-method
                # would cook wrong. 600 was a display trim from before that existed.
                "text": c.get("text", "")[:4000],
            }
            for i, c in enumerate(chunks)
        ]
        yield _sse(
            "done",
            {
                # so the client can rate this exact answer
                "message_id": str(message_id),
                "citations": citations,
                "sources": sources,
                "ungrounded": ungrounded,
                # `ungrounded` catches an answer with no citations; this catches one whose
                # citations point at an authority the shelf doesn't have.
                "attribution": attribution.as_dict(),
                # And the recipe's own audit, so a client can render it beside the
                # model's words; `gf_corrected` says the app had to add it itself.
                "gf_risks": [{"ingredient": r["ingredient"], "why": r["why"]}
                             for r in recipe_risks],
                "gf_corrected": bool(correction),
            },
        )
        # After the answer is on screen: three things a cook might ask next. A second,
        # short local call; the client renders them as chips and nothing waits on it.
        if settings.ask_followups:
            followups = await suggest_followups(payload.question, answer, provider)
            if followups:
                yield _sse("followups", {"questions": followups})

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
