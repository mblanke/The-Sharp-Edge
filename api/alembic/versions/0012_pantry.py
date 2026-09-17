"""The pantry.

What the household has on hand, one row per ingredient, keyed by the shopping
list's merge key so "Yellow Onions" and "yellow onion, diced" are one item. Feeds
"what can I make" (services/pantry.py); the name keeps the cook's own spelling.

Revision ID: 0012
Revises: 0011
Create Date: 2026-09-17
"""
from alembic import op
import sqlalchemy as sa

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pantry_item",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("key", sa.Text(), nullable=False, unique=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "added_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )


def downgrade() -> None:
    op.drop_table("pantry_item")
