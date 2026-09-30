"""external application evidence"""

import sqlalchemy as sa
from alembic import op

revision = "5b2b812423a4"
down_revision = "1a09a2fe3a73"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "external_application_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("provider_event_id", sa.String(length=250), nullable=False),
        sa.Column("provider_thread_id", sa.String(length=250), nullable=True),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("direction", sa.String(length=20), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("sender", sa.String(length=500), nullable=True),
        sa.Column("recipients", sa.JSON(), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw_metadata", sa.JSON(), nullable=False),
        sa.Column("evidence_excerpt", sa.Text(), nullable=False),
        sa.Column("matched_job_id", sa.String(length=36), nullable=True),
        sa.Column("matched_application_id", sa.String(length=36), nullable=True),
        sa.Column("proposed_status", sa.String(length=30), nullable=True),
        sa.Column("proposed_fields", sa.JSON(), nullable=False),
        sa.Column("match_confidence", sa.String(length=20), nullable=False),
        sa.Column("match_reasons", sa.JSON(), nullable=False),
        sa.Column("candidate_job_ids", sa.JSON(), nullable=False),
        sa.Column("review_status", sa.String(length=20), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resulting_application_event_id", sa.String(length=36), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("application_snapshot", sa.JSON(), nullable=False),
        sa.Column("draft_import_batch_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["draft_import_batch_id"],
            ["import_batches.id"],
        ),
        sa.ForeignKeyConstraint(
            ["matched_application_id"],
            ["applications.id"],
        ),
        sa.ForeignKeyConstraint(
            ["matched_job_id"],
            ["jobs.id"],
        ),
        sa.ForeignKeyConstraint(
            ["resulting_application_event_id"],
            ["application_events.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", "provider_event_id"),
    )
    op.create_index(
        op.f("ix_external_application_events_matched_job_id"),
        "external_application_events",
        ["matched_job_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_external_application_events_occurred_at"),
        "external_application_events",
        ["occurred_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_external_application_events_provider"),
        "external_application_events",
        ["provider"],
        unique=False,
    )
    op.create_index(
        op.f("ix_external_application_events_provider_thread_id"),
        "external_application_events",
        ["provider_thread_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_external_application_events_review_status"),
        "external_application_events",
        ["review_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_external_application_events_review_status"),
        table_name="external_application_events",
    )
    op.drop_index(
        op.f("ix_external_application_events_provider_thread_id"),
        table_name="external_application_events",
    )
    op.drop_index(
        op.f("ix_external_application_events_provider"), table_name="external_application_events"
    )
    op.drop_index(
        op.f("ix_external_application_events_occurred_at"), table_name="external_application_events"
    )
    op.drop_index(
        op.f("ix_external_application_events_matched_job_id"),
        table_name="external_application_events",
    )
    op.drop_table("external_application_events")
