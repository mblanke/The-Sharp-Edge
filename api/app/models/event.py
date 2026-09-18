import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.recipe import JsonCol, utcnow


class Event(Base):
    """A dinner with a menu: the composed thing, not the kitchen log line.

    (`models/events.py` holds `KitchenEvent` — a timer starting, a step finishing.
    Different word, different table: this one is an evening on the calendar.)

    `structure` is the slot list the menu was laid out with (services/menu_structure),
    `courses` the dish per slot as the composer chose it, `diners` a snapshot of who
    is coming — a guest list changes, and the menu was composed for these people.
    `menu_proposal` keeps the whole proposal as it left the composer: the same
    courses plus its warnings, its grammar check and the brief it was composed
    under, so a swap can re-compose the way the first run did.
    """

    __tablename__ = "event"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    #: When the meal is served; null for an evening that has no date yet.
    at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    occasion: Mapped[str | None] = mapped_column(Text)
    structure: Mapped[list] = mapped_column(JsonCol, nullable=False, default=list)
    courses: Mapped[list] = mapped_column(JsonCol, nullable=False, default=list)
    diners: Mapped[list] = mapped_column(JsonCol, nullable=False, default=list)
    menu_proposal: Mapped[dict | None] = mapped_column(JsonCol)
    #: none | some | mostly | all — how much of it the cook wants done in advance.
    make_ahead: Mapped[str] = mapped_column(Text, nullable=False, default="none")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
