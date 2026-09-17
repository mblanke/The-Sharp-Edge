"""Diners.

Who eats here, and what they cannot eat: a name and a list of constraints from
services/constraints.CONSTRAINTS (celiac, vegetarian, vegan, the allergens).
`household` separates the people who are always at the table from guests.

Revision ID: 0013
Revises: 0012
Create Date: 2026-09-18
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "diner",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "constraints", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("household", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("diner")
