from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.config import settings


def test_sync_migration_constraints_and_safe_downgrade(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    url = f"sqlite:///{tmp_path / 'sync-migration.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text("""
            INSERT INTO external_application_events
                (id,provider,provider_event_id,source_type,direction,recipients,subject,
                 captured_at,raw_metadata,evidence_excerpt,proposed_fields,match_confidence,
                 match_reasons,candidate_job_ids,review_status,revision,application_snapshot,created_at)
            VALUES ('fixture','gmail','fixture-event','uncertain','incoming','[]','Fictional',
                    '2026-10-02','{}','','{}','None','[]','[]','approved',1,'{}','2026-10-02')
        """)
        )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text("UPDATE external_application_events SET review_actor='system'"))
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE external_application_events SET review_actor='system', automation_rule='fixture_v1', automation_version=1"
            )
        )
    with pytest.raises(RuntimeError, match="System approvals exist"):
        command.downgrade(config, "a812c4e7b901")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "e32849a5d671"
        assert (
            connection.scalar(text("SELECT review_actor FROM external_application_events"))
            == "system"
        )
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE external_application_events SET review_actor=NULL, automation_rule=NULL, automation_version=NULL"
            )
        )
    command.downgrade(config, "a812c4e7b901")
    assert "sync_source_states" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    command.check(config)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM external_application_events")) == 1
        assert (
            connection.scalar(text("SELECT review_actor FROM external_application_events")) is None
        )
    engine.dispose()
