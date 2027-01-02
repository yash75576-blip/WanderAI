import subprocess
import sys

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from app.core import migrations


def test_start_up_runs_migrations_only_when_the_database_is_behind(monkeypatch, tmp_path):
    assert migrations.latest() == ScriptDirectory.from_config(Config(migrations.BACKEND / "alembic.ini")).get_current_head()
    database = create_engine(f"sqlite:///{tmp_path}/start.db")
    runs = []
    monkeypatch.setattr(migrations, "engine", database)
    monkeypatch.setattr(migrations.subprocess, "run", lambda *a, **k: runs.append(k["check"]))

    migrations.upgrade_if_needed()  # a new, empty database
    with database.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
        connection.execute(text("INSERT INTO alembic_version VALUES ('20261226_0002')"))
    migrations.upgrade_if_needed()
    assert runs == [True, True]
    with database.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = :v"), {"v": migrations.latest()})
    migrations.upgrade_if_needed()
    assert len(runs) == 2
    database.dispose()


def test_the_server_starts_without_loading_what_it_may_never_need():
    loaded = subprocess.run([sys.executable, "-c", "import sys, app.main; print(*sys.modules)"], cwd=migrations.BACKEND, capture_output=True, text=True, check=True).stdout.split()
    assert "app.main" in loaded and not {"alembic", "requests", "google.oauth2"} & set(loaded)
