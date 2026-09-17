"""The shape of a multi-course menu, before any dish is chosen.

A menu is composed in two steps: first its *structure* — how many courses, and of
which kinds — then the dishes that fill it. This module is the first step and it is
pure arithmetic over a small vocabulary, so it is pinned by `shared/fixtures/` and
ported to Swift and TypeScript (CLAUDE.md §14): the iPad lays out a service in local
notebook mode with no server in the loop.

The vocabulary follows classical service order. `default_structure(n)` proposes a
service for a course count; the cook then quantifies per type (two appetizers, no
soup, add a cheese course) and `quantify` rebuilds the ordered slot list from those
counts. `validate` reports what is wrong with a structure rather than refusing it, so
a screen can show the issue next to the stepper that caused it.

Portions are part of the structure: an amuse-bouche is one bite whatever the menu,
and a soup at seven courses is a cup. `portion_for` names the class and
`portion_factor` gives the scaling multiplier a later step applies to the dish.
"""

from __future__ import annotations

from dataclasses import dataclass, field

MAX_COURSES = 16

#: Course types in service order. The position in this tuple *is* the order rule.
COURSE_TYPES: tuple[str, ...] = (
    "amuse",
    "appetizer",
    "soup",
    "salad",
    "fish",
    "intermezzo",
    "main",
    "cheese",
    "dessert",
    "mignardises",
)

COURSE_LABELS: dict[str, str] = {
    "amuse": "Amuse-bouche",
    "appetizer": "Appetizer",
    "soup": "Soup",
    "salad": "Salad",
    "fish": "Fish",
    "intermezzo": "Intermezzo",
    "main": "Main",
    "cheese": "Cheese",
    "dessert": "Dessert",
    "mignardises": "Mignardises",
}

#: Portion classes and the multiplier applied to a dish's base yield per diner.
PORTION_FACTORS: dict[str, float] = {
    "bite": 0.15,
    "cup": 0.5,
    "small": 0.5,
    "half": 0.6,
    "full": 1.0,
}

_RANK = {t: i for i, t in enumerate(COURSE_TYPES)}


@dataclass(frozen=True)
class Slot:
    type: str
    portion: str
    label: str | None = None

    def to_dict(self) -> dict:
        out: dict = {"type": self.type, "portion": self.portion}
        if self.label:
            out["label"] = self.label
        return out


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str  # "error" | "warning"
    message: str
    index: int | None = None

    def to_dict(self) -> dict:
        out: dict = {"code": self.code, "severity": self.severity, "message": self.message}
        if self.index is not None:
            out["index"] = self.index
        return out


# ------------------------------------------------------------------ portions


def portion_for(course_type: str, n: int) -> str:
    """The portion class of a course of this type in an n-course menu."""
    if course_type in ("amuse", "intermezzo", "mignardises"):
        return "bite"
    if course_type == "soup":
        return "cup" if n >= 5 else "full"
    if course_type in ("appetizer", "salad", "fish", "cheese"):
        return "small" if n >= 5 else "full"
    if course_type == "main":
        return "half" if n >= 7 else "full"
    if course_type == "dessert":
        return "small" if n >= 5 else "full"
    raise ValueError(f"unknown course type: {course_type}")


def portion_factor(portion: str) -> float:
    try:
        return PORTION_FACTORS[portion]
    except KeyError:
        raise ValueError(f"unknown portion: {portion}") from None


# ----------------------------------------------------------------- structure


def _base_types(n: int) -> list[str]:
    if n == 1:
        return ["main"]
    if n == 2:
        return ["main", "dessert"]
    if n == 3:
        return ["appetizer", "main", "dessert"]
    if n == 4:
        return ["appetizer", "soup", "main", "dessert"]
    if n == 5:
        return ["amuse", "appetizer", "salad", "main", "dessert"]
    if n == 6:
        return ["amuse", "appetizer", "soup", "salad", "main", "dessert"]
    if n == 7:
        return ["amuse", "appetizer", "soup", "salad", "fish", "main", "dessert"]
    if n == 8:
        return ["amuse", "appetizer", "soup", "salad", "fish", "main", "cheese", "dessert"]
    if n == 9:
        return ["amuse", "appetizer", "soup", "salad", "fish", "intermezzo", "main",
                "cheese", "dessert"]
    types = ["amuse", "appetizer", "soup", "salad", "fish", "intermezzo", "main",
             "cheese", "dessert", "mignardises"]
    # Beyond ten courses a tasting menu repeats its small courses before the main:
    # an extra appetizer, then an extra fish, alternating.
    extra = n - 10
    counts = {t: 1 for t in types}
    for i in range(extra):
        counts["appetizer" if i % 2 == 0 else "fish"] += 1
    return _ordered(counts)


def _ordered(counts: dict[str, int]) -> list[str]:
    out: list[str] = []
    for t in COURSE_TYPES:
        out.extend([t] * max(0, int(counts.get(t, 0))))
    return out


def default_structure(n: int) -> list[Slot]:
    """The classical service for an n-course menu, 1 ≤ n ≤ MAX_COURSES."""
    if not isinstance(n, int) or n < 1 or n > MAX_COURSES:
        raise ValueError(f"course count must be between 1 and {MAX_COURSES}")
    return [Slot(type=t, portion=portion_for(t, n)) for t in _base_types(n)]


def counts_of(slots: list[Slot]) -> dict[str, int]:
    """Per-type counts, every type present (zero when absent), in service order."""
    counts = {t: 0 for t in COURSE_TYPES}
    for s in slots:
        if s.type in counts:
            counts[s.type] += 1
    return counts


def quantify(n: int, counts: dict[str, int], labels: dict[str, str] | None = None) -> list[Slot]:
    """Rebuild the ordered slot list from per-type counts.

    Types the vocabulary does not know are ignored; the count is not forced to equal
    `n` — `validate` reports that so the screen can point at the stepper.
    Labels are keyed by "type" or "type#k" (0-based occurrence) and name one slot.
    """
    labels = labels or {}
    slots: list[Slot] = []
    for t in COURSE_TYPES:
        k = max(0, int(counts.get(t, 0)))
        for i in range(k):
            label = labels.get(f"{t}#{i}") or (labels.get(t) if k == 1 else None)
            slots.append(Slot(type=t, portion=portion_for(t, n), label=label))
    return slots


def validate(n: int, slots: list[Slot]) -> list[Issue]:
    """Everything wrong with a structure, in document order. Empty means valid."""
    issues: list[Issue] = []
    if n < 1 or n > MAX_COURSES:
        issues.append(Issue("count-range", "error",
                            f"A menu has between 1 and {MAX_COURSES} courses."))
    for i, s in enumerate(slots):
        if s.type not in _RANK:
            issues.append(Issue("unknown-type", "error", f"Unknown course type: {s.type}.", i))
    known = [s for s in slots if s.type in _RANK]
    if len(slots) != n:
        issues.append(Issue("count", "error",
                            f"{len(slots)} courses laid out for a {n}-course menu."))
    for i in range(1, len(known)):
        if _RANK[known[i].type] < _RANK[known[i - 1].type]:
            issues.append(Issue("order", "error",
                                f"{COURSE_LABELS[known[i].type]} cannot follow "
                                f"{COURSE_LABELS[known[i - 1].type]}.",
                                slots.index(known[i])))
            break
    mains = sum(1 for s in known if s.type == "main")
    if mains > 1 and n < 9:
        issues.append(Issue("too-many-mains", "error",
                            "One main course unless the menu runs to nine or more."))
    if known and mains == 0:
        issues.append(Issue("no-main", "warning", "No main course."))
    if n >= 3 and known and not any(s.type == "dessert" for s in known):
        issues.append(Issue("no-dessert", "warning", "No dessert."))
    return issues


def slots_from(payload: list[dict]) -> list[Slot]:
    """Slots from request JSON; portions are recomputed by the caller when needed."""
    return [Slot(type=str(p.get("type", "")), portion=str(p.get("portion", "")),
                 label=(str(p["label"]) if p.get("label") else None)) for p in payload]
