"""initial_schema"""

import sqlalchemy as sa
from alembic import op

revision = "c575b5caae34"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("normalized_name", sa.String(length=200), nullable=False),
        sa.Column("website", sa.Text(), nullable=True),
        sa.Column("careers_url", sa.Text(), nullable=True),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.Column("location", sa.String(length=200), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_name"),
    )
    op.create_index(op.f("ix_companies_name"), "companies", ["name"], unique=False)
    op.create_table(
        "document_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("filename", sa.String(length=250), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kind", "name", "filename"),
    )
    op.create_table(
        "job_sources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("company", sa.String(length=200), nullable=False),
        sa.Column("normalized_title", sa.String(length=250), nullable=False),
        sa.Column("location", sa.String(length=200), nullable=False),
        sa.Column("region", sa.String(length=100), nullable=False),
        sa.Column("suburb", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=10), nullable=False),
        sa.Column("postcode", sa.String(length=4), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=False),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("external_job_id", sa.String(length=200), nullable=True),
        sa.Column("employment_type", sa.String(length=100), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("salary_text", sa.String(length=200), nullable=True),
        sa.Column("salary_min", sa.Float(), nullable=True),
        sa.Column("salary_max", sa.Float(), nullable=True),
        sa.Column("salary_period", sa.String(length=30), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("raw_advertisement", sa.Text(), nullable=False),
        sa.Column("date_posted", sa.Date(), nullable=True),
        sa.Column("date_discovered", sa.Date(), nullable=False),
        sa.Column("closing_date", sa.Date(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("accommodation_available", sa.Boolean(), nullable=True),
        sa.Column("transport_required", sa.Boolean(), nullable=True),
        sa.Column("own_vehicle_required", sa.Boolean(), nullable=True),
        sa.Column("drivers_licence_required", sa.Boolean(), nullable=True),
        sa.Column("whv_accepted", sa.Boolean(), nullable=True),
        sa.Column("whv_evidence", sa.Text(), nullable=False),
        sa.Column("visa_subclass", sa.String(length=10), nullable=False),
        sa.Column("specified_work_status", sa.String(length=60), nullable=False),
        sa.Column("specified_work_reason", sa.Text(), nullable=False),
        sa.Column("specified_work_source", sa.Text(), nullable=False),
        sa.Column("assessed_at", sa.Date(), nullable=True),
        sa.Column("march_2027_suitability", sa.String(length=30), nullable=False),
        sa.Column("march_2027_reason", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(length=10), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("merged_into_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
        ),
        sa.ForeignKeyConstraint(
            ["merged_into_id"],
            ["jobs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_jobs_archived"), "jobs", ["archived"], unique=False)
    op.create_index(op.f("ix_jobs_category"), "jobs", ["category"], unique=False)
    op.create_index(op.f("ix_jobs_company"), "jobs", ["company"], unique=False)
    op.create_index(op.f("ix_jobs_company_id"), "jobs", ["company_id"], unique=False)
    op.create_index(
        "ix_jobs_company_title", "jobs", ["company_id", "normalized_title"], unique=False
    )
    op.create_index(op.f("ix_jobs_date_discovered"), "jobs", ["date_discovered"], unique=False)
    op.create_index(op.f("ix_jobs_date_posted"), "jobs", ["date_posted"], unique=False)
    op.create_index(op.f("ix_jobs_external_job_id"), "jobs", ["external_job_id"], unique=False)
    op.create_index(op.f("ix_jobs_location"), "jobs", ["location"], unique=False)
    op.create_index(op.f("ix_jobs_normalized_title"), "jobs", ["normalized_title"], unique=False)
    op.create_index(op.f("ix_jobs_postcode"), "jobs", ["postcode"], unique=False)
    op.create_index(op.f("ix_jobs_priority"), "jobs", ["priority"], unique=False)
    op.create_index(op.f("ix_jobs_source"), "jobs", ["source"], unique=False)
    op.create_index(op.f("ix_jobs_source_url"), "jobs", ["source_url"], unique=False)
    op.create_index(op.f("ix_jobs_state"), "jobs", ["state"], unique=False)
    op.create_index(op.f("ix_jobs_title"), "jobs", ["title"], unique=False)
    op.create_table(
        "applications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("applied_at", sa.Date(), nullable=True),
        sa.Column("application_method", sa.String(length=100), nullable=True),
        sa.Column("resume_version", sa.String(length=200), nullable=True),
        sa.Column("cover_letter_version", sa.String(length=200), nullable=True),
        sa.Column("follow_up_date", sa.Date(), nullable=True),
        sa.Column("response_date", sa.Date(), nullable=True),
        sa.Column("rejection_date", sa.Date(), nullable=True),
        sa.Column("interview_date", sa.Date(), nullable=True),
        sa.Column("offer_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["jobs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id"),
    )
    op.create_index(
        op.f("ix_applications_applied_at"), "applications", ["applied_at"], unique=False
    )
    op.create_index(
        op.f("ix_applications_follow_up_date"), "applications", ["follow_up_date"], unique=False
    )
    op.create_index(op.f("ix_applications_status"), "applications", ["status"], unique=False)
    op.create_table(
        "duplicates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("candidate_id", sa.String(length=36), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("resolution", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["jobs.id"],
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["jobs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "candidate_id"),
    )
    op.create_index(
        op.f("ix_duplicates_candidate_id"), "duplicates", ["candidate_id"], unique=False
    )
    op.create_index(op.f("ix_duplicates_job_id"), "duplicates", ["job_id"], unique=False)
    op.create_table(
        "source_evidence",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("source_id", sa.String(length=36), nullable=False),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("canonical_url", sa.Text(), nullable=True),
        sa.Column("external_job_id", sa.String(length=200), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["jobs.id"],
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["job_sources.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_evidence_source_external",
        "source_evidence",
        ["source_id", "external_job_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_source_evidence_canonical_url"), "source_evidence", ["canonical_url"], unique=False
    )
    op.create_index(op.f("ix_source_evidence_job_id"), "source_evidence", ["job_id"], unique=False)
    op.create_index(op.f("ix_source_evidence_url"), "source_evidence", ["url"], unique=False)
    op.create_table(
        "application_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("application_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_application_events_application_id"),
        "application_events",
        ["application_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_application_events_application_id"), table_name="application_events")
    op.drop_table("application_events")
    op.drop_index(op.f("ix_source_evidence_url"), table_name="source_evidence")
    op.drop_index(op.f("ix_source_evidence_job_id"), table_name="source_evidence")
    op.drop_index(op.f("ix_source_evidence_canonical_url"), table_name="source_evidence")
    op.drop_index("ix_evidence_source_external", table_name="source_evidence")
    op.drop_table("source_evidence")
    op.drop_index(op.f("ix_duplicates_job_id"), table_name="duplicates")
    op.drop_index(op.f("ix_duplicates_candidate_id"), table_name="duplicates")
    op.drop_table("duplicates")
    op.drop_index(op.f("ix_applications_status"), table_name="applications")
    op.drop_index(op.f("ix_applications_follow_up_date"), table_name="applications")
    op.drop_index(op.f("ix_applications_applied_at"), table_name="applications")
    op.drop_table("applications")
    op.drop_index(op.f("ix_jobs_title"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_state"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_source_url"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_source"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_priority"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_postcode"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_normalized_title"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_location"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_external_job_id"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_date_posted"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_date_discovered"), table_name="jobs")
    op.drop_index("ix_jobs_company_title", table_name="jobs")
    op.drop_index(op.f("ix_jobs_company_id"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_company"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_category"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_archived"), table_name="jobs")
    op.drop_table("jobs")
    op.drop_table("job_sources")
    op.drop_table("document_versions")
    op.drop_index(op.f("ix_companies_name"), table_name="companies")
    op.drop_table("companies")
