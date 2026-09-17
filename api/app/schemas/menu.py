"""The shape of a menu on the wire (services/menu_structure.py).

Course counts and slot lists are bounded here so the pure service never loops over
a number a client made up; `n` is bounded to 1…MAX_COURSES on every route, so an
out-of-range count is a 422 rather than a `count-range` issue.
"""

from typing import Annotated

from pydantic import BaseModel, Field

from app.services.menu_structure import MAX_COURSES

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
