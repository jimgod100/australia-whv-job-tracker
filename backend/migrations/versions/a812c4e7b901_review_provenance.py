"""Bounded evidence review provenance; legacy actor remains unknown."""

import sqlalchemy as sa
from alembic import op

revision = "a812c4e7b901"
down_revision = "5b2b812423a4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("external_application_events") as batch:
        batch.add_column(sa.Column("review_actor", sa.String(20), nullable=True))
        batch.add_column(sa.Column("review_note", sa.String(1000), nullable=True))
        batch.create_check_constraint(
            "ck_external_review_actor",
            "review_actor IS NULL OR review_actor IN ('user', 'delegated_agent')",
        )


def downgrade() -> None:
    with op.batch_alter_table("external_application_events") as batch:
        batch.drop_constraint("ck_external_review_actor", type_="check")
        batch.drop_column("review_note")
        batch.drop_column("review_actor")
