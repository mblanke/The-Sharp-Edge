"""The batterie.

What the kitchen owns — pots, pans, ovens, burners, appliances, tools, knives —
with the capacity that decides how far a recipe can be scaled and the flag for gear
kept gluten-free. A recipe version lists what it needs in `equipment`:
`[{kind, name?, min_capacity_ml?, step_index?}]`.

`kind` is validated at the schema against services/equipment.EQUIPMENT_KINDS rather
than by a CHECK constraint, so adding a kind is a code change in one place.

Revision ID: 0015
Revises: 0014
Create Date: 2026-09-18
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "equipment",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("capacity_ml", sa.Float(), nullable=True),
        sa.Column("width_mm", sa.Float(), nullable=True),
        sa.Column("depth_mm", sa.Float(), nullable=True),
        sa.Column("count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("gf_dedicated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.add_column(
        "recipe_version",
        sa.Column(
            "equipment",
            JSONB().with_variant(sa.JSON(), "sqlite"),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("recipe_version", "equipment")
    op.drop_table("equipment")
