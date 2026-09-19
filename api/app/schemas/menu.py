"""The shape of a menu on the wire (services/menu_structure.py, menu_compose.py).

Course counts and slot lists are bounded here so the pure service never loops over
a number a client made up; `n` is bounded to 1…MAX_COURSES on every route, so an
out-of-range count is a 422 rather than a `count-range` issue.
"""

import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.services.menu_structure import COURSE_TYPES, MAX_COURSES

CourseCount = Annotated[int, Field(ge=0, le=MAX_COURSES)]
Courses = Annotated[int, Field(ge=1, le=MAX_COURSES)]


class CourseTypeOut(BaseModel):
    type: str
    label: str


class SlotOut(BaseModel):
    type: str
    portion: str
    label: str | None = None


class IssueOut(BaseModel):
    code: str
    severity: str  # "error" | "warning"
    message: str
    index: int | None = None


class StructureOut(BaseModel):
    n: int
    slots: list[SlotOut]
    issues: list[IssueOut] = []


class StructureRequest(BaseModel):
    """Per-type counts, as the steppers hold them; labels keyed "type" or "type#k"."""

    n: Courses
    counts: dict[str, CourseCount] = Field(default_factory=dict, max_length=64)
    labels: dict[str, Annotated[str, Field(max_length=120)]] | None = Field(
        default=None, max_length=64
    )


class SlotIn(BaseModel):
    type: str = Field(max_length=40)
    label: str | None = Field(default=None, max_length=120)


class ValidateRequest(BaseModel):
    n: Courses
    slots: list[SlotIn] = Field(max_length=MAX_COURSES * 4)


class ValidateOut(BaseModel):
    issues: list[IssueOut] = []


# ------------------------------------------- the composed menu (services/menu_compose.py)


MakeAhead = Literal["none", "some", "mostly", "all"]
#: How many people a menu can be composed for when no diners are named.
DinerCount = Annotated[int, Field(ge=1, le=200)]


def known_course_types(slots: list[SlotIn]) -> list[SlotIn]:
    """A course type the vocabulary does not know is refused, not composed around:
    it fits no dish, so it would leave a slot empty for the wrong reason."""
    for slot in slots:
        if slot.type not in COURSE_TYPES:
            raise PydanticCustomError(
                "unknown_course_type",
                "unknown course type '{type}'; one of {known}",
                {"type": slot.type, "known": ", ".join(COURSE_TYPES)},
            )
    return slots


class ComposeStructure(BaseModel):
    """The slots to fill, either spelled out or given as per-type counts.

    Portions are always recomputed from `n` — they are a property of the menu's
    length (an amuse is one bite; a soup at seven courses is a cup), not something a
    client asserts.
    """

    n: Courses
    slots: list[SlotIn] | None = Field(default=None, max_length=MAX_COURSES * 4)
    counts: dict[str, CourseCount] | None = Field(default=None, max_length=64)
    labels: dict[str, Annotated[str, Field(max_length=120)]] | None = Field(
        default=None, max_length=64
    )

    @field_validator("slots")
    @classmethod
    def _known(cls, value: list[SlotIn] | None) -> list[SlotIn] | None:
        return None if value is None else known_course_types(value)


class EquipmentIn(BaseModel):
    """What the kitchen can run at once. One oven and four burners until the
    batterie (the equipment inventory) is the one answering."""

    ovens: Annotated[int, Field(ge=0, le=12)] = 1
    burners: Annotated[int, Field(ge=0, le=24)] = 4


class ComposeRequest(BaseModel):
    """"A five-course birthday dinner for eight, two celiac, one vegetarian, in
    October, mostly make-ahead" — the whole brief, on the wire."""

    occasion: str | None = Field(default=None, max_length=200)
    date: dt.date | None = None
    structure: ComposeStructure
    #: Diner ids; the names and constraints come from the diner table.
    diners: list[UUID] = Field(default_factory=list, max_length=200)
    #: How many are eating, when they are not all in the diner table — portions need
    #: a head count even when nobody has a constraint.
    diner_count: DinerCount | None = None
    equipment: EquipmentIn | None = None
    make_ahead: MakeAhead = "none"
    #: The notebook, today. A library dish is corpus text and goes through the tier
    #: firewall as such (CLAUDE.md §9) — a later commit.
    from_: list[Literal["notebook"]] = Field(
        default_factory=lambda: ["notebook"], alias="from", max_length=4
    )

    model_config = ConfigDict(populate_by_name=True)


class MenuFactsOut(BaseModel):
    """What the grammar reads off a dish (services/menu_grammar.classify)."""

    protein: str | None = None
    technique: str | None = None
    heat: str
    make_ahead: bool


class MenuIssueOut(BaseModel):
    code: str
    severity: str  # "fail" | "swap" | "warn"
    message: str
    #: The course it is about; absent when it is about the whole menu.
    index: int | None = None


class MenuCheckOut(BaseModel):
    """The grammar's verdict on the whole menu (services/menu_grammar.check)."""

    score: int
    issues: list[MenuIssueOut] = []
    courses: list[MenuFactsOut] = []


class MenuCourseOut(BaseModel):
    slot: SlotOut
    #: Null when the notebook held nothing for this slot — the slot stays on the menu.
    recipe_slug: str | None = None
    title: str | None = None
    reason: str | None = None
    portion: str
    #: Base servings this slot needs for the table (menu_grammar.servings_for).
    servings: int
    facts: MenuFactsOut | None = None


class MenuContextOut(BaseModel):
    """What the menu was composed for. Kept with the proposal so a swap re-composes
    on the same brief, and so a card can print "for eight, 17 October"."""

    diner_count: int = 0
    equipment: EquipmentIn = Field(default_factory=EquipmentIn)
    occasion: str | None = None
    date: dt.date | None = None
    make_ahead: MakeAhead = "none"


class MenuProposal(BaseModel):
    courses: list[MenuCourseOut]
    warnings: list[str] = []
    check: MenuCheckOut
    context: MenuContextOut | None = None


# ------------------------------------------------------------------------ events


class EventIn(BaseModel):
    """An evening worth keeping: the brief, and the menu if one is already composed.

    Without `proposal` the server composes one now, so "birthday for eight, two
    celiac" is a single call.
    """

    title: str = Field(min_length=1, max_length=200)
    at: dt.datetime | None = None
    occasion: str | None = Field(default=None, max_length=200)
    structure: ComposeStructure
    diners: list[UUID] = Field(default_factory=list, max_length=200)
    diner_count: DinerCount | None = None
    equipment: EquipmentIn | None = None
    make_ahead: MakeAhead = "none"
    #: A proposal the client already holds (from POST /menus/compose).
    proposal: MenuProposal | None = None

    @field_validator("title")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise PydanticCustomError("blank_title", "an event needs a title")
        return value


class EventDinerOut(BaseModel):
    """Who was at the table when the menu was composed — a snapshot, not a link:
    a guest list changes, and the menu was composed for these people."""

    id: UUID | None = None
    name: str
    constraints: list[str] = []


class SwapRequest(BaseModel):
    #: Which course to re-compose, 0-based in service order.
    slot: Annotated[int, Field(ge=0, le=MAX_COURSES * 4)]


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    at: dt.datetime | None = None
    occasion: str | None = None
    structure: list[SlotOut] = []
    courses: list[MenuCourseOut] = []
    diners: list[EventDinerOut] = []
    make_ahead: MakeAhead = "none"
    #: The proposal as it left the composer — the same courses, with the warnings,
    #: the grammar check and the brief it was composed under.
    menu_proposal: MenuProposal | None = None
    created_at: dt.datetime
    updated_at: dt.datetime
