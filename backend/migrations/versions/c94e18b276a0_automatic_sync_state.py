"""Persistent provider scheduling and bounded system-review provenance."""

import sqlalchemy as sa
from alembic import op

revision = "c94e18b276a0"
down_revision = "a812c4e7b901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("external_application_events") as batch:
        batch.drop_constraint("ck_external_review_actor", type_="check")
        batch.add_column(sa.Column("automation_rule", sa.String(100), nullable=True))
        batch.add_column(sa.Column("automation_version", sa.Integer(), nullable=True))
        batch.create_check_constraint(
            "ck_external_review_actor",
            "review_actor IS NULL OR review_actor IN ('user', 'delegated_agent', 'system')",
        )
        batch.create_check_constraint(
            "ck_external_system_rule",
            "review_actor IS NULL OR review_actor != 'system' OR "
            "(automation_rule IS NOT NULL AND automation_version IS NOT NULL AND automation_version = 1)",
        )
    op.create_table(
        "sync_source_states",
        sa.Column("provider", sa.String(30), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("auth_status", sa.String(30), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("next_run_at", sa.DateTime(timezone=True)),
        sa.Column("records_seen", sa.Integer(), nullable=False),
        sa.Column("records_created", sa.Integer(), nullable=False),
        sa.Column("records_updated", sa.Integer(), nullable=False),
        sa.Column("last_error_code", sa.String(50)),
        sa.Column("last_error_message", sa.Text()),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False),
        sa.Column("requires_reauthentication", sa.Boolean(), nullable=False),
        sa.Column("lease_owner", sa.String(36)),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sync_source_states_next_run_at", "sync_source_states", ["next_run_at"])
    op.create_table(
        "sync_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "provider", sa.String(30), sa.ForeignKey("sync_source_states.provider"), nullable=False
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("since", sa.Date()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("counts", sa.JSON(), nullable=False),
        sa.Column("cursor", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(50)),
        sa.Column("error_message", sa.Text()),
    )
    op.create_index("ix_sync_runs_provider", "sync_runs", ["provider"])
    op.create_index("ix_sync_runs_status", "sync_runs", ["status"])
    op.create_table(
        "sync_worker_heartbeats",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    # Refuse a lossy downgrade: do not relabel system approvals as human reviews.
    count = op.get_bind().scalar(
        sa.text("SELECT count(*) FROM external_application_events WHERE review_actor = 'system'")
    )
    if count:
        raise RuntimeError(
            "System approvals exist; restore a pre-upgrade backup instead of downgrading"
        )
    op.drop_table("sync_worker_heartbeats")
    op.drop_index("ix_sync_runs_status", table_name="sync_runs")
    op.drop_index("ix_sync_runs_provider", table_name="sync_runs")
    op.drop_table("sync_runs")
    op.drop_index("ix_sync_source_states_next_run_at", table_name="sync_source_states")
    op.drop_table("sync_source_states")
    with op.batch_alter_table("external_application_events") as batch:
        batch.drop_constraint("ck_external_system_rule", type_="check")
        batch.drop_constraint("ck_external_review_actor", type_="check")
        batch.drop_column("automation_version")
        batch.drop_column("automation_rule")
        batch.create_check_constraint(
            "ck_external_review_actor",
            "review_actor IS NULL OR review_actor IN ('user', 'delegated_agent')",
        )
