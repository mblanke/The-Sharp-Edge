"""Reconcile three timestamp columns with the models that describe them.

`0013_diner`, `0015_equipment` and `0016_event` each wrote `created_at` (and, on
`event`, `updated_at`) without `nullable=False`, and Alembic's `sa.Column` defaults to
nullable. The SQLAlchemy models declare `Mapped[datetime]`, which is NOT NULL. Every
other migration in the tree passes the flag explicitly — these three are the outliers,
all from the same afternoon.

Little goes wrong today, because `default=utcnow` is applied ORM-side and
`server_default=now()` covers a raw insert. What goes wrong is slower: `alembic
revision --autogenerate` emits a spurious `alter_column` on every future run until the
two agree, and `Mapped[datetime]` type-lies to anything that reads the column. Both
matter more from here on, because the stages after this one add rows to these tables
from more than one device.

Backfill first, then constrain: a row predating this can legitimately hold NULL.

Revision ID: 0017
Revises: 0016
Create Date: 2026-09-18
"""
from alembic import op
import sqlalchemy as sa

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

#: (table, column) — the three the models already promise are NOT NULL.
COLUMNS = [
    ("diner", "created_at"),
    ("equipment", "created_at"),
    ("event", "created_at"),
    ("event", "updated_at"),
]


def upgrade() -> None:
    for table, column in COLUMNS:
        op.execute(sa.text(f"UPDATE {table} SET {column} = now() WHERE {column} IS NULL"))
        op.alter_column(table, column, existing_type=sa.DateTime(timezone=True), nullable=False)


def downgrade() -> None:
    for table, column in COLUMNS:
        op.alter_column(table, column, existing_type=sa.DateTime(timezone=True), nullable=True)
