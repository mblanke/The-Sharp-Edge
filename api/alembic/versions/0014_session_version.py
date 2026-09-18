"""A cook knows which version it cooked, and which version it became.

`recipe_version_id` is stamped when the cook is logged, so history reads against
the words that were on screen at the time. `promoted_version_id` is set when that
cook's notes are appended as a new version — the link that makes "we changed this
last time" a thing the notebook can show. Both ON DELETE SET NULL: losing a version
must not delete the record that the cook happened.

Revision ID: 0014
Revises: 0013
Create Date: 2026-09-18
"""
from alembic import op
import sqlalchemy as sa

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cook_session", sa.Column("recipe_version_id", sa.Uuid(), nullable=True))
    op.add_column("cook_session", sa.Column("promoted_version_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_cook_session_recipe_version",
        "cook_session",
        "recipe_version",
        ["recipe_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_cook_session_promoted_version",
        "cook_session",
        "recipe_version",
        ["promoted_version_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_cook_session_promoted_version", "cook_session", type_="foreignkey")
    op.drop_constraint("fk_cook_session_recipe_version", "cook_session", type_="foreignkey")
    op.drop_column("cook_session", "promoted_version_id")
    op.drop_column("cook_session", "recipe_version_id")
