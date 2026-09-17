"""/api/v1/menus — the structure of a menu, before any dish is chosen.

Every route here is a computation over `services/menu_structure.py`; nothing is
stored and nothing needs the token. Slots and issues are returned without their
null fields (`label`, `index`), matching the service's own `to_dict` shapes and the
Swift and TypeScript ports that read the same fixtures.
"""

from fastapi import APIRouter, Query

from app.schemas.menu import (
    CourseTypeOut,
    StructureOut,
    StructureRequest,
    ValidateOut,
    ValidateRequest,
)
from app.services.menu_structure import (
    COURSE_LABELS,
    COURSE_TYPES,
    MAX_COURSES,
    default_structure,
    quantify,
    slots_from,
    validate,
)

router = APIRouter(prefix="/menus", tags=["menus"])


@router.get("/course-types", response_model=list[CourseTypeOut])
async def course_types() -> list[dict]:
    """The vocabulary, in service order — the order the steppers are laid out in."""
    return [{"type": t, "label": COURSE_LABELS[t]} for t in COURSE_TYPES]


@router.get("/structure", response_model=StructureOut, response_model_exclude_none=True)
async def structure(n: int = Query(ge=1, le=MAX_COURSES)) -> dict:
    """The classical service for an n-course menu."""
    slots = default_structure(n)
    return {"n": n, "slots": [s.to_dict() for s in slots], "issues": []}


@router.post("/structure", response_model=StructureOut, response_model_exclude_none=True)
async def compose_structure(payload: StructureRequest) -> dict:
    """Rebuild the ordered slot list from per-type counts and say what is wrong with it.

    Issues are reported, not refused: the screen shows each one next to the stepper
    that caused it.
    """
    slots = quantify(payload.n, payload.counts, payload.labels)
    issues = validate(payload.n, slots)
    return {
        "n": payload.n,
        "slots": [s.to_dict() for s in slots],
        "issues": [i.to_dict() for i in issues],
    }


@router.post(
    "/structure/validate", response_model=ValidateOut, response_model_exclude_none=True
)
async def validate_structure(payload: ValidateRequest) -> dict:
    """Everything wrong with a slot list a client already holds. Empty means valid."""
    slots = slots_from([s.model_dump() for s in payload.slots])
    return {"issues": [i.to_dict() for i in validate(payload.n, slots)]}
