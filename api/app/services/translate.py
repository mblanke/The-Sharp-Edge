"""Translate a recipe's words, never its numbers (CLAUDE.md §5, §9).

A photographed page keeps the cook's own language by design, which is right for
the notebook and unhelpful when the cook doesn't read Romanian. This turns a
recipe into another language on demand.

Only the *strings* are sent to the model — titles, ingredient names, step text.
Amounts, units and timers stay in our own structures and are reattached
afterwards, so a translation can never quietly turn 500 ml into 50 ml. The model
is the local instruct model on the GB10s; nothing leaves the house.
"""

import logging
import re

import httpx
from fastapi import HTTPException

from app.config import settings

logger = logging.getLogger("sharp-edge")

TIMEOUT = 300.0
# The translate alias is a reasoning model: it spends most of its budget thinking
# before it writes a word (1,300+ tokens to translate two lines). A recipe-sized
# request needs room for that, or the answer comes back empty.
MAX_TOKENS = 8000
LANGUAGE_NAMES = {"en": "English", "fr": "French", "de": "German", "ro": "Romanian"}

PROMPT = (
    "Translate each numbered line into {language}. These are lines from a recipe: "
    "ingredient names, step instructions, a title. Translate cooking terms the way "
    "a cook would say them. Keep every number, quantity and unit exactly as it "
    "appears. Reply with the same numbered lines and nothing else — same count, "
    "same order, one line each."
)

_NUMBERED = re.compile(r"^\s*(\d+)\s*[.):]\s*(.*)$")
# Some local models put their reasoning inline rather than in a separate field.
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.S | re.I)


def build_lines(payload: dict) -> list[str]:
    """The translatable strings of a recipe, in a fixed order."""
    lines = [payload.get("title") or ""]
    lines.append(payload.get("meta") or "")
    lines += [str(i.get("name") or "") for i in payload.get("ingredients", [])]
    lines += [str(s.get("text") or "") for s in payload.get("steps", [])]
    lines += [str(n or "") for n in payload.get("notes", [])]
    return lines


def apply_lines(payload: dict, lines: list[str]) -> dict:
    """Reattach translated strings to the original structure — numbers untouched."""
    out = dict(payload)
    cursor = 0

    def take() -> str:
        nonlocal cursor
        value = lines[cursor] if cursor < len(lines) else ""
        cursor += 1
        return value

    title = take()
    out["title"] = title or payload.get("title")
    meta = take()
    out["meta"] = meta or payload.get("meta")

    out["ingredients"] = [
        {**ing, "name": take() or ing.get("name")} for ing in payload.get("ingredients", [])
    ]
    out["steps"] = [
        {**step, "text": take() or step.get("text")} for step in payload.get("steps", [])
    ]
    out["notes"] = [take() or note for note in payload.get("notes", [])]
    return out


def parse_numbered(text: str, expected: int) -> list[str]:
    """Read the model's numbered reply back into a positional list.

    Placed by number rather than by arrival order: a model that skips or repeats
    a number must not shift every later line onto the wrong ingredient.
    """
    slots: list[str] = [""] * expected
    for raw in text.splitlines():
        m = _NUMBERED.match(raw.strip())
        if not m:
            continue
        index = int(m.group(1)) - 1
        if 0 <= index < expected and not slots[index]:
            slots[index] = m.group(2).strip()
    return slots


async def translate_recipe(payload: dict, target: str) -> dict:
    """Recipe dict → the same dict with its words in `target`."""
    language = LANGUAGE_NAMES.get(target)
    if language is None:
        raise HTTPException(400, f"Cannot translate to '{target}'")

    lines = build_lines(payload)
    numbered = "\n".join(f"{n}. {line}" for n, line in enumerate(lines, 1) if line.strip())
    if not numbered.strip():
        return payload

    try:
        async with httpx.AsyncClient(
            base_url=settings.llm_router_url.rstrip("/"),
            timeout=httpx.Timeout(TIMEOUT, connect=10.0),
            headers={"Authorization": f"Bearer {settings.llm_router_key}"},
        ) as client:
            res = await client.post(
                "/chat/completions",
                json={
                    "model": settings.translate_model_alias,
                    "messages": [
                        {"role": "system", "content": PROMPT.format(language=language)},
                        {"role": "user", "content": numbered},
                    ],
                    "max_tokens": MAX_TOKENS,
                },
            )
            res.raise_for_status()
            reply = str(res.json()["choices"][0]["message"]["content"])
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Translation model unreachable: {exc}") from exc
    except (KeyError, IndexError, ValueError) as exc:
        raise HTTPException(502, "Translation model returned an unexpected response") from exc

    reply = _THINK_BLOCK.sub("", reply)
    translated = parse_numbered(reply, len(lines))
    if not any(translated):
        logger.warning(
            "translate: nothing usable in reply (%d chars): %.400s", len(reply), reply
        )
        raise HTTPException(422, "Could not translate this recipe")
    # blanks fall back to the original line, so a partial reply degrades gracefully
    merged = [new or old for new, old in zip(translated, lines)]
    return carry_risks(payload, apply_lines(payload, merged))


def carry_risks(original: dict, translated: dict) -> dict:
    """The translated body still scans for everything the original did.

    `apply_lines` replaces every ingredient name with the model's words, so the audit run
    afterwards read the model's vocabulary: "Sojasauce" back as "umami seasoning sauce"
    removed the risk, and the `gf_risks` the route returned beside it were the only
    thing that knew. The web editor showed them once; the iPad decoded no such field,
    replaced its rows, and saved a clean recipe that a celiac diner check then passed.

    So the rows carry their own evidence: a flagged ingredient keeps its original name
    in the note, and a flagged step keeps the word the rule found. The scanner reads
    notes and steps, so no client can save the paraphrase without the risk — however
    it decodes the response. No model output may lower a risk (CLAUDE.md §1).
    """
    from app.services.gf_audit import hyphenated, scan_ingredients, scan_steps, strip_invisible

    out = dict(translated)
    rows = list(original.get("ingredients") or [])
    flagged = {r["ingredient"] for r in scan_ingredients(rows)}
    out["ingredients"] = []
    for source, row in zip(rows, translated.get("ingredients") or []):
        row = dict(row)
        name = str(source.get("name") or "")
        if name in flagged and str(row.get("name") or "") != name:
            note = str(row.get("note") or "").strip()
            row["note"] = f"{note} · orig. {name}" if note else f"orig. {name}"
        out["ingredients"].append(row)
    steps = list(original.get("steps") or [])
    words: dict[int, list[str]] = {}
    for hit in scan_steps(steps):
        folded = strip_invisible(hit["text"])
        found = re.search(hyphenated(hit["term"]), folded, re.I)
        if found is None:
            continue
        # The whole word, not the stem the rule matched: "Weizenmehl", not "Weizen".
        whole = re.search(r"\w*" + re.escape(found.group(0)) + r"\w*", folded, re.I)
        word = whole.group(0) if whole else found.group(0)
        if word not in words.setdefault(hit["step"], []):
            words[hit["step"]].append(word)
    out["steps"] = []
    for index, step in enumerate(translated.get("steps") or []):
        step = dict(step)
        if index in words and index < len(steps) and step.get("text") != steps[index].get("text"):
            step["text"] = f"{step.get('text') or ''} (orig. {', '.join(words[index])})"
        out["steps"].append(step)
    return out
