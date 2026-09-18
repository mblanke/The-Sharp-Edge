import uuid

from sqlalchemy import ForeignKey, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.services.images import public_url, thumb_url


class StepPhoto(Base):
    """One photo on one step of one recipe version. Keyed on the version, like
    annotations and translations: an edit mints a new version whose steps may no
    longer line up with the pictures, so they do not carry over.

    `step_index` is the 0-based position in the version's `steps` list.
    """

    __tablename__ = "step_photo"
    __table_args__ = (
        UniqueConstraint("recipe_version_id", "step_index", name="uq_step_photo_version_step"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    recipe_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipe_version.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Relative to the uploads volume (services/images.py).
    path: Mapped[str] = mapped_column(Text, nullable=False)

    # URLs are model properties, like Recipe.cover_url, so every model_validate
    # site picks them up.
    @property
    def url(self) -> str | None:
        return public_url(self.path)

    @property
    def thumb_url(self) -> str | None:
        return thumb_url(self.path)
