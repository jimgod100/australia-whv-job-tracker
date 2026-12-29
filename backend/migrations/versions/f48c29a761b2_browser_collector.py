"""Select one collector per provider without replacing application history."""

import sqlalchemy as sa
from alembic import op

revision = "f48c29a761b2"
down_revision = "e32849a5d671"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sync_source_states",
        sa.Column("collector", sa.String(30), nullable=False, server_default="owned_browser"),
    )
    op.add_column(
        "sync_source_states", sa.Column("collector_last_seen_at", sa.DateTime(timezone=True))
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT count(*) FROM sync_source_states WHERE collector='ordinary_chrome'")
    ):
        raise RuntimeError("Disable and switch ordinary Chrome collectors before downgrading")
    op.drop_column("sync_source_states", "collector_last_seen_at")
    op.drop_column("sync_source_states", "collector")
