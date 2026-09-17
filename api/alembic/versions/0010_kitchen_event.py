"""Kitchen event log.

A timer started on the iPad should show on the phone in the pantry; a cook logged
on one screen should refresh the other. This table is the record of those moments
and the live hub's replay source: a client that reconnects asks for everything
since the last id it saw. Postgres NOTIFY carries new ids between processes.

Revision ID: 0010
Revises: 0009
Create Date: 2026-09-17
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kitchen_event",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("payload", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("device", sa.Text(), nullable=True),
        sa.Column("actor", sa.Text(), nullable=True),
    )
    op.create_index("ix_kitchen_event_kind_at", "kitchen_event", ["kind", "at"])


def downgrade() -> None:
    op.drop_index("ix_kitchen_event_kind_at", table_name="kitchen_event")
    op.drop_table("kitchen_event")
