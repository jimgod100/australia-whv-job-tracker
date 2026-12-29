from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from app.config import settings


def test_collector_migration_preserves_sources_and_refuses_loss_of_selected_transport(
    monkeypatch, tmp_path: Path
):
    url = f"sqlite:///{tmp_path / 'collector.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    config = Config("alembic.ini")
    command.upgrade(config, "e32849a5d671")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text("""INSERT INTO sync_source_states
            (provider,enabled,auth_status,records_seen,records_created,records_updated,consecutive_failures,requires_reauthentication,updated_at)
            VALUES ('seek',false,'disabled',9,4,0,0,false,'2026-10-01')""")
        )
    command.upgrade(config, "head")
    command.check(config)
    with engine.begin() as connection:
        row = connection.execute(
            text("SELECT collector,collector_last_seen_at,records_seen FROM sync_source_states")
        ).one()
        assert tuple(row) == ("owned_browser", None, 9)
        connection.execute(text("UPDATE sync_source_states SET collector='ordinary_chrome'"))
    with pytest.raises(RuntimeError, match="switch ordinary Chrome"):
        command.downgrade(config, "e32849a5d671")
    with engine.begin() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "f48c29a761b2"
        connection.execute(text("UPDATE sync_source_states SET collector='owned_browser'"))
    command.downgrade(config, "e32849a5d671")
    command.upgrade(config, "head")
    command.check(config)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT records_seen FROM sync_source_states")) == 9
    engine.dispose()
