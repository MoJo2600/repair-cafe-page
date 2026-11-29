"""Group runtime settings keys and drop app_url.

Runtime settings are stored as "<group>.<field>" (app/services/runtime_settings.py).
The organisation settings become the group "general". app_url is replaced by
the PUBLIC_URL environment variable, which already had to name the same URL.

Revision ID: 020
Revises: 019
"""

import logging
import os

import sqlalchemy as sa
from alembic import op

revision = "020"
down_revision = "019"
branch_labels = None
depends_on = None

_GENERAL_KEYS = ("org_name", "org_website", "repair_handover_enabled")

# "key" is a reserved word in MariaDB; table constructs quote it.
app_config = sa.table("app_config", sa.column("key", sa.String), sa.column("value", sa.Text))

logger = logging.getLogger("alembic.runtime.migration")


def _rename(old: str, new: str) -> None:
    op.execute(app_config.update().where(app_config.c.key == old).values(key=new))


def upgrade():
    app_url = (
        op.get_bind()
        .execute(sa.select(app_config.c.value).where(app_config.c.key == "app_url"))
        .scalar()
    )
    public_url = os.environ.get("PUBLIC_URL", "").rstrip("/")
    if app_url and app_url.rstrip("/") != public_url:
        logger.warning(
            "Removed the app URL setting %r; QR codes now use PUBLIC_URL (%r). "
            "Set PUBLIC_URL if labels should link to %r.",
            app_url,
            public_url,
            app_url,
        )
    op.execute(app_config.delete().where(app_config.c.key == "app_url"))
    for key in _GENERAL_KEYS:
        _rename(key, f"general.{key}")


def downgrade():
    for key in _GENERAL_KEYS:
        _rename(f"general.{key}", key)
    op.execute(app_config.delete().where(app_config.c.key.like("label_printer.%")))
    op.bulk_insert(app_config, [{"key": "app_url", "value": ""}])
