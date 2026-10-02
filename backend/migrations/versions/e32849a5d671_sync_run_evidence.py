"""Link each backfill run to its independent external evidence for observable completeness."""

import sqlalchemy as sa
from alembic import op

revision = "e32849a5d671"
down_revision = "c94e18b276a0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sync_run_evidence",
        sa.Column("run_id", sa.String(36), sa.ForeignKey("sync_runs.id"), primary_key=True),
        sa.Column(
            "external_event_id",
            sa.String(36),
            sa.ForeignKey("external_application_events.id"),
            primary_key=True,
        ),
        sa.Column("job_created", sa.Boolean(), nullable=False),
        sa.Column("auto_approved", sa.Boolean(), nullable=False),
        sa.Column("lifecycle_linked", sa.Boolean(), nullable=False),
        sa.Column("connector_verified", sa.Boolean(), nullable=False),
    )
    op.create_index(
        "ix_sync_run_evidence_external_event_id", "sync_run_evidence", ["external_event_id"]
    )
    op.create_table(
        "sync_auth_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "provider", sa.String(30), sa.ForeignKey("sync_source_states.provider"), nullable=False
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("error_code", sa.String(50)),
    )
    op.create_index("ix_sync_auth_sessions_status", "sync_auth_sessions", ["status"])


def downgrade() -> None:
    # Refuse before dropping reports when a later downgrade would erase system provenance.
    if op.get_bind().scalar(
        sa.text("SELECT count(*) FROM external_application_events WHERE review_actor='system'")
    ):
        raise RuntimeError(
            "System approvals exist; restore a pre-upgrade backup instead of downgrading"
        )
    op.drop_index("ix_sync_auth_sessions_status", table_name="sync_auth_sessions")
    op.drop_table("sync_auth_sessions")
    op.drop_index("ix_sync_run_evidence_external_event_id", table_name="sync_run_evidence")
    op.drop_table("sync_run_evidence")
