"""Index repairs by status and intake date.

The overview polls the active repairs (status filter) and the dashboard groups
repairs by intake date; both scanned the whole table before.

Revision ID: 019
Revises: 018
"""

from alembic import op

revision = "019"
down_revision = "018"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_repairs_status", "repairs", ["status"])
    op.create_index("ix_repairs_datum", "repairs", ["datum"])


def downgrade():
    op.drop_index("ix_repairs_datum", table_name="repairs")
    op.drop_index("ix_repairs_status", table_name="repairs")
