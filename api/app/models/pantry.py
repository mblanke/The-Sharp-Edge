import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.recipe import utcnow


class PantryItem(Base):
    """One ingredient the household has on hand.

    `key` is the shopping merge key (services/pantry.pantry_key), which is what a
    recipe's ingredients are matched against; `name` is whatever the cook typed
    first, kept for display.
    """

    __tablename__ = "pantry_item"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
