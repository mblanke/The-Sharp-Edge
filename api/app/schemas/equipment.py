"""The batterie on the wire (services/equipment.py).

`kind` is checked against the service's own vocabulary rather than a database
constraint, so a misspelt "pott" is a 422 naming the seven kinds instead of a row
that no recipe need will ever match.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.equipment import EQUIPMENT_KINDS

#: Capacities and dimensions are bounded so the ceiling arithmetic never runs on a
#: number a client made up: 200 L is larger than any domestic vessel.
Capacity = Annotated[float, Field(gt=0, le=200_000)]
Dimension = Annotated[float, Field(gt=0, le=5_000)]


def known_kind(value: str) -> str:
    value = value.strip()
    if value not in EQUIPMENT_KINDS:
        raise ValueError(f"unknown kind '{value}'; one of {', '.join(EQUIPMENT_KINDS)}")
    return value


class EquipmentIn(BaseModel):
    kind: str
    name: str = Field(min_length=1, max_length=120)
    capacity_ml: Capacity | None = None
    width_mm: Dimension | None = None
    depth_mm: Dimension | None = None
    #: 0 for something owned but out of action — the service reads it as absent.
    count: int = Field(default=1, ge=0, le=1000)
    gf_dedicated: bool = False
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("kind")
    @classmethod
    def _kind(cls, value: str) -> str:
        return known_kind(value)

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("equipment needs a name")
        return value


class EquipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str
    name: str
    capacity_ml: float | None = None
    width_mm: float | None = None
    depth_mm: float | None = None
    count: int
    gf_dedicated: bool
    notes: str | None = None
    created_at: datetime


class EquipmentNeed(BaseModel):
    """One thing a recipe version needs. `step_index` is 0-based into `steps`."""

    kind: str
    name: str | None = Field(default=None, max_length=120)
    min_capacity_ml: Capacity | None = None
    step_index: int | None = Field(default=None, ge=0)

    @field_validator("kind")
    @classmethod
    def _kind(cls, value: str) -> str:
        return known_kind(value)


class CeilingOut(BaseModel):
    """How far the recipe scales before it outgrows the largest vessel.

    `max_factor` is null when the kitchen has no vessel with a capacity or the
    recipe has no measurable volume; `complete` is false when the volume was
    guessed for a row the density table does not know.
    """

    max_factor: float | None = None
    limiting: str | None = None
    capacity_ml: float | None = None
    volume_ml: float
    complete: bool


class CrossContaminationOut(BaseModel):
    step_index: int | None = None
    kind: str
    name: str


class EquipmentCheckOut(BaseModel):
    """What the kitchen lacks for this recipe, and — only when someone at the table
    is celiac — the shared gear that keeps gluten around."""

    missing: list[EquipmentNeed] = []
    cross_contamination: list[CrossContaminationOut] = []
