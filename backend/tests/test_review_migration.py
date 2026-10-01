from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, Table, create_engine, select, text
from sqlalchemy.exc import IntegrityError

from app.config import settings


def test_actor_migration_roundtrip_preserves_legacy_evidence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Never use settings' ordinary database or the personal Compose stack.
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    config = Config("alembic.ini")
    command.upgrade(config, "5b2b812423a4")
    engine = create_engine(url)
    legacy = Table("external_application_events", MetaData(), autoload_with=engine)
    original = {
        "id": "fixture-legacy",
        "provider": "gmail",
        "provider_event_id": "fixture-message-preserved",
        "provider_thread_id": "fixture-thread-preserved",
        "source_type": "sent_email",
        "direction": "outgoing",
        "recipients": [],
        "subject": "Fictional application",
        "occurred_at": datetime(2026, 9, 15, tzinfo=UTC),
        "captured_at": datetime(2026, 9, 30, tzinfo=UTC),
        "raw_metadata": {},
        "evidence_excerpt": "Fictional evidence",
        "proposed_fields": {"applied_at": "2026-09-15"},
        "match_confidence": "High",
        "match_reasons": [],
        "candidate_job_ids": [],
        "review_status": "approved",
        "revision": 2,
        "application_snapshot": {},
        "created_at": datetime(2026, 9, 30, tzinfo=UTC),
    }
    with engine.begin() as connection:
        connection.execute(legacy.insert().values(**original))
        before = dict(connection.execute(select(legacy)).one()._mapping)
    for _ in range(2):
        command.upgrade(config, "head")
        command.current(config)
        command.check(config)
        current = Table("external_application_events", MetaData(), autoload_with=engine)
        with engine.connect() as connection:
            row = dict(connection.execute(select(current)).one()._mapping)
            assert {key: row[key] for key in before} == before
            assert row["review_actor"] is None and row["review_note"] is None
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(
                text("UPDATE external_application_events SET review_actor='unbounded-actor'")
            )
        command.downgrade(config, "5b2b812423a4")
        with engine.connect() as connection:
            assert dict(connection.execute(select(legacy)).one()._mapping) == before
    command.upgrade(config, "head")
    command.check(config)
    engine.dispose()
