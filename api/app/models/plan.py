import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.recipe import Recipe, RecipeVersion, utcnow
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
    #: The version that was on screen, stamped when the cook is logged. Null for
    #: sessions logged before the stamp existed, and if that version is ever
    #: deleted — a cook happened either way.
    recipe_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("recipe_version.id", ondelete="SET NULL")
    )
    #: The version this cook's notes became, once promoted. Set once.
    promoted_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("recipe_version.id", ondelete="SET NULL")
    )

    cooked_version: Mapped[RecipeVersion | None] = relationship(
        foreign_keys=[recipe_version_id], lazy="selectin"
    )
    promoted: Mapped[RecipeVersion | None] = relationship(
        foreign_keys=[promoted_version_id], lazy="selectin"
    )

    @property
    def photo_url(self) -> str | None:
        return public_url(self.photo_path)

    @property
    def photo_thumb_url(self) -> str | None:
        return thumb_url(self.photo_path)

    # The wire carries version *numbers* — "v3", the thing a cook recognises —
    # not the row ids (models are the only place that knows both).
    @property
    def version(self) -> int | None:
        return self.cooked_version.version if self.cooked_version is not None else None

    @property
    def promoted_version(self) -> int | None:
        return self.promoted.version if self.promoted is not None else None


# The shopping list itself lives in models/shopping.py (the running list the
# iOS app shares); the meal plan feeds it via the /shopping endpoints.
