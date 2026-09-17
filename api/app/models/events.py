import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.recipe import JsonCol, utcnow


def topic_of(kind: str) -> str:
    """`timer.start` → `timer`. The part before the first dot is what clients subscribe to."""
    return kind.split(".", 1)[0]


class KitchenEvent(Base):
    """One thing that happened in the kitchen — a timer started, a cook finished, an
    item checked off. Append-only; the live hub (services/events.py) fans new rows out
    to every connected screen and replays them to one that reconnects."""

    __tablename__ = "kitchen_event"
    __table_args__ = (Index("ix_kitchen_event_kind_at", "kind", "at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JsonCol, nullable=False, default=dict)
    device: Mapped[str | None] = mapped_column(Text)
    actor: Mapped[str | None] = mapped_column(Text)

    @property
    def topic(self) -> str:
        return topic_of(self.kind)
