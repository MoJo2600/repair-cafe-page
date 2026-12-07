"""Track disposal of completed devices.

Revision ID: 021
Revises: 020
"""

import sqlalchemy as sa
from alembic import op

revision = "021"
down_revision = "020"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("repairs") as batch_op:
        batch_op.add_column(sa.Column("disposed_at", sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column("disposed_by_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_repairs_disposed_by_id_users",
            "users",
            ["disposed_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_check_constraint(
            "ck_repairs_handover_or_disposal",
            "handed_over_at IS NULL OR disposed_at IS NULL",
        )
        batch_op.create_check_constraint(
            "ck_repairs_disposal_closed",
            "disposed_at IS NULL OR status IN ('Repariert', 'Nicht Repariert')",
        )


def downgrade():
    with op.batch_alter_table("repairs") as batch_op:
        batch_op.drop_constraint("ck_repairs_disposal_closed", type_="check")
        batch_op.drop_constraint("ck_repairs_handover_or_disposal", type_="check")
        batch_op.drop_constraint("fk_repairs_disposed_by_id_users", type_="foreignkey")
        batch_op.drop_column("disposed_by_id")
        batch_op.drop_column("disposed_at")
