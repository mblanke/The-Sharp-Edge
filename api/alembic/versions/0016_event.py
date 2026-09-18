"""The event row.

A dinner: its title, when it is, what the occasion is, the menu structure it was
laid out with, the courses that fill it, who is coming and the proposal the
composer produced. One row is everything a tasting-menu card and, later, a prep
timeline need.

Revision ID: 0016
Revises: 0015
Create Date: 2026-09-18
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "event",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("occasion", sa.Text(), nullable=True),
        sa.Column(
            "structure", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column(
            "courses", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column(
            "diners", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("menu_proposal", JSONB(), nullable=True),
        sa.Column(
            "make_ahead", sa.Text(), nullable=False, server_default=sa.text("'none'")
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("event")
