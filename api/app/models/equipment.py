import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Integer, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.recipe import utcnow


class Equipment(Base):
    """One thing the kitchen owns.

    `kind` is one of services/equipment.EQUIPMENT_KINDS, checked at the schema;
    `capacity_ml` is what decides a recipe's scale ceiling, and `gf_dedicated`
    marks gear kept away from flour (CLAUDE.md §1 — the celiac case is the reason
    the flag exists). `count` is 0 for something owned but out of action, which
    the service reads as not having it.
    """

    __tablename__ = "equipment"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    capacity_ml: Mapped[float | None] = mapped_column(Float)
    width_mm: Mapped[float | None] = mapped_column(Float)
    depth_mm: Mapped[float | None] = mapped_column(Float)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    gf_dedicated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    def as_item(self) -> dict:
        """The shape services/equipment.py reads."""
        return {
            "kind": self.kind,
            "name": self.name,
            "capacity_ml": self.capacity_ml,
            "count": self.count,
            "gf_dedicated": self.gf_dedicated,
        }
