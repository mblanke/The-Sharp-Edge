"""Two or three recipes merged into one timeline that ends together.

Every recipe walks backward from a shared "plates hit the table" moment, so the entries
interleave: start the braise now, the rice in forty minutes, the salad at the end. The
conductor behind a cook room and the prep timeline behind a dinner party are both this
function with a different clock attached.

The reference implementation was TypeScript (`web/src/lib/orchestrate.ts`) and ran on one
device; this is that logic with fixtures under it, so the server can plan a room and the
iPad can plan one with no server. Pinned by `shared/fixtures/orchestrate.*.json` with a
Swift port (CLAUDE.md §14).

Deliberately not ported: the clock label. Rendering 22:10 as "6:10 pm" is a locale
question each platform already answers, and three hand-rolled formatters would disagree
about a comma.
"""

from __future__ import annotations

#: An untimed step is assumed to be prep-sized. Long enough that a timeline built from a
#: recipe with no timers is still worth reading, short enough not to dominate one.
DEFAULT_STEP_SECONDS = 180


def step_durations(steps: list[dict], default_seconds: int = DEFAULT_STEP_SECONDS) -> list[int]:
    """One duration per step; an explicit `timer_seconds` wins, including a zero."""
    out = []
    for step in steps:
        timer = step.get("timer_seconds")
        out.append(default_seconds if timer is None else int(timer))
    return out


def orchestrate(recipes: list[dict], default_seconds: int = DEFAULT_STEP_SECONDS) -> dict:
    """`{entries, total_seconds}` for recipes `[{slug, title, steps}]`.

    Each recipe ends exactly at the target, so offsets are negative seconds before
    plating. Entries are merged and sorted by start time, ties broken by the order the
    recipes were given and then by step — so a cook reads one list top to bottom.
    """
    entries: list[dict] = []
    total_seconds = 0

    for recipe in recipes:
        steps = recipe.get("steps") or []
        durations = step_durations(steps, default_seconds)
        recipe_total = sum(durations)
        total_seconds = max(total_seconds, recipe_total)
        offset = -recipe_total
        for index, step in enumerate(steps):
            entries.append(
                {
                    "slug": recipe.get("slug", ""),
                    "title": recipe.get("title", ""),
                    "step_index": index,
                    "text": step.get("text", ""),
                    "start_offset": offset,
                    "duration_seconds": durations[index],
                    "timed": step.get("timer_seconds") is not None,
                }
            )
            offset += durations[index]

    # Last occurrence wins, matching the reference implementation: two recipes sharing a
    # slug are a caller error, and this at least keeps their steps adjacent.
    order = {r.get("slug", ""): i for i, r in enumerate(recipes)}
    entries.sort(key=lambda e: (e["start_offset"], order.get(e["slug"], 0), e["step_index"]))
    return {"entries": entries, "total_seconds": total_seconds}


def current_entry(timeline: dict, target_ms: int, now_ms: int) -> int:
    """Index of the entry that should be underway, or -1 before the first one starts."""
    offset = (now_ms - target_ms) / 1000
    current = -1
    for i, entry in enumerate(timeline.get("entries") or []):
        if entry["start_offset"] <= offset:
            current = i
    return current


def start_offsets(timeline: dict) -> list[int]:
    return [e["start_offset"] for e in timeline.get("entries") or []]
