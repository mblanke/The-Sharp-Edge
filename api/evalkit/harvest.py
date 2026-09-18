"""Proposing golden eval questions from the questions actually asked.

Real questions beat invented ones, and a question asked six different ways is the most
valuable entry in an eval set — the rephrasing is the label. This clusters near-duplicate
questions out of a conversation log and prints candidates.

It **proposes**; a human commits. Deliberately so: filling in the expectation from
whatever the system already returned would bake today's wrong answers into the ratchet,
which is the one thing a baseline must never do. Books the answers cited are printed as
a hint to check, never as an expectation.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable

from .types import Cluster, MessageSource, Msg, Shelf

JACCARD = 0.6
MIN_QUESTION_CHARS = 8

#: Anything that splits text into comparable tokens.
Tokenizer = Callable[[str], list[str]]


def similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def cluster_questions(
    questions: list[str],
    tokenize: Tokenizer,
    *,
    min_cluster: int = 1,
    limit: int = 40,
    threshold: float = JACCARD,
) -> list[Cluster]:
    """Near-duplicate questions grouped, most-asked first.

    Greedy single pass in ask order: a question joins the first cluster it is similar
    enough to, and widens that cluster's token set. Order-dependent by construction, and
    that is fine — the output is a proposal a human reads, not a metric.
    """
    groups: list[dict] = []
    for raw in questions:
        question = (raw or "").strip()
        if len(question) < MIN_QUESTION_CHARS:
            continue
        toks = set(tokenize(question))
        for group in groups:
            if similarity(toks, group["tokens"]) >= threshold:
                group["variants"].append(question)
                group["tokens"] |= toks
                break
        else:
            groups.append({"variants": [question], "tokens": toks})

    kept = [g for g in groups if len(g["variants"]) >= min_cluster]
    kept.sort(key=lambda g: -len(g["variants"]))
    return [
        Cluster(
            asked=len(g["variants"]),
            canonical=max(g["variants"], key=len),
            variants=list(dict.fromkeys(g["variants"])),
        )
        for g in kept[:limit]
    ]


def citation_hints(messages: list[Msg], shelf: Shelf) -> Counter:
    """Every book any answer cited, counted. A hint for the human, not a label."""
    hint: Counter = Counter()
    for m in messages:
        if m.role != "assistant":
            continue
        for c in m.citations or []:
            book = shelf.resolve(str(c.get("source_path") or ""))
            if book:
                hint[book] += 1
    return hint


async def harvest(
    source: MessageSource,
    shelf: Shelf,
    tokenize: Tokenizer,
    *,
    min_cluster: int = 1,
    limit: int = 40,
) -> tuple[list[Cluster], Counter]:
    messages = await source.messages()
    questions = [m.content for m in messages if m.role == "user"]
    return cluster_questions(questions, tokenize, min_cluster=min_cluster, limit=limit), citation_hints(messages, shelf)


def render(clusters: list[Cluster], hint: Counter) -> str:
    """The proposal a human pastes from, with the expectation left empty on purpose."""
    if not clusters:
        return "no questions in the log yet"
    lines = [
        f"# {len(clusters)} question clusters, most-asked first",
        "# Books your answers have cited (a hint, NOT an expectation):",
    ]
    for book, n in hint.most_common(10):
        lines.append(f"#   {book}: {n}")
    lines.append("#")
    lines.append("# Paste into the golden set and fill in expect_any YOURSELF.")
    lines.append("# Do not copy the hint blindly — that would freeze today's answers into the floor.")
    lines.append("")
    for c in clusters:
        if c.asked > 1:
            lines.append(f"    // asked {c.asked}× — {len(c.variants)} phrasings:")
            for v in c.variants:
                lines.append(f"    //   {v}")
        lines.append(f'    {{ "q": {json.dumps(c.canonical, ensure_ascii=False)}, "expect_any": [] }},')
    return "\n".join(lines)
