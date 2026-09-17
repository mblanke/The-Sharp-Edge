import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.recipe import Recipe, utcnow
from app.services.images import public_url, thumb_url


class MealPlan(Base):
    """One recipe in one meal slot on one day (CLAUDE.md §5)."""

    __tablename__ = "meal_plan"
    __table_args__ = (UniqueConstraint("date", "meal", name="uq_meal_plan_slot"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipe.id", ondelete="CASCADE"), nullable=False
    )
    meal: Mapped[str] = mapped_column(String, nullable=False)
    scaled_yield: Mapped[int] = mapped_column(Integer, nullable=False)

    recipe: Mapped[Recipe] = relationship(lazy="selectin")


class CookSession(Base):
    """One completed cook: when, at what scale, what we changed. App-only —
    never exported (no editorializing in user-facing exports)."""

    __tablename__ = "cook_session"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipe.id", ondelete="CASCADE"), nullable=False, index=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    scaled_yield: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    #: One photo of the finished dish, relative to the uploads volume.
    photo_path: Mapped[str | None] = mapped_column(Text)

    @property
    def photo_url(self) -> str | None:
        return public_url(self.photo_path)

    @property
    def photo_thumb_url(self) -> str | None:
        return thumb_url(self.photo_path)


# The shopping list itself lives in models/shopping.py (the running list the
# iOS app shares); the meal plan feeds it via the /shopping endpoints.
