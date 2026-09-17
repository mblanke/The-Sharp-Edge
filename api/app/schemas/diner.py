"""Who is eating, on the wire (services/constraints.py).

A constraint name the service does not know is refused at the schema, not
ignored: a misspelt "celiac" that silently passed would put a verdict of "ok" on
a plate it must not reach.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.services.constraints import CONSTRAINTS


def known_constraints(values: list[str]) -> list[str]:
    """The given names, each once, in order; raises ValueError on an unknown one.

    The error is a PydanticCustomError (a ValueError) so that, raised inside a
    validator, its context stays JSON-serialisable in the 422 problem body.
    """
    out: list[str] = []
    for c in values:
        c = c.strip()
        if c not in CONSTRAINTS:
            raise PydanticCustomError(
                "unknown_constraint",
                "unknown constraint '{constraint}'; one of {known}",
                {"constraint": c, "known": ", ".join(CONSTRAINTS)},
            )
        if c not in out:
            out.append(c)
    return out


class DinerIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    constraints: list[str] = []
    #: False for a guest — someone who is not always at the table.
    household: bool = True

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise PydanticCustomError("blank_name", "a diner needs a name")
        return value

    @field_validator("constraints")
    @classmethod
    def _known(cls, value: list[str]) -> list[str]:
        return known_constraints(value)


class DinerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    constraints: list[str]
    household: bool
    created_at: datetime


class ConstraintIssueOut(BaseModel):
    """One thing wrong with a recipe for a constraint — the ingredient, the term
    that flagged it, and the diners it concerns."""

    constraint: str
    ingredient: str | None = None
    term: str | None = None
    reason: str
    severity: Literal["fail", "warn"]
    diners: list[str] = []


class VerdictOut(BaseModel):
    verdict: Literal["ok", "warn", "fail"]
    issues: list[ConstraintIssueOut] = []
