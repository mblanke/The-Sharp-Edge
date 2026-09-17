"""Photos: a cover per recipe, one per cook, one per step.

Every path is relative to the uploads volume and named by the photo's own hash
(services/images.py); the rows only record which photo belongs where. Step photos
hang off the version, not the recipe — an edit produces a new version whose steps
may no longer match the pictures.

Revision ID: 0011
Revises: 0010
Create Date: 2026-09-17
"""
from alembic import op
import sqlalchemy as sa

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("recipe", sa.Column("cover_path", sa.Text(), nullable=True))
    op.add_column("cook_session", sa.Column("photo_path", sa.Text(), nullable=True))
    op.create_table(
        "step_photo",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "recipe_version_id",
            sa.Uuid(),
            sa.ForeignKey("recipe_version.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("step_index", sa.Integer(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.UniqueConstraint("recipe_version_id", "step_index", name="uq_step_photo_version_step"),
    )


def downgrade() -> None:
    op.drop_table("step_photo")
    op.drop_column("cook_session", "photo_path")
    op.drop_column("recipe", "cover_path")
