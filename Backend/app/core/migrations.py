"""Brings the database up to date when the server starts, without loading Alembic when there is nothing to do.

A free server wakes up with a tenth of a processor, where starting Alembic alone takes about ten seconds.
"""
import re
import subprocess
import sys
from pathlib import Path

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import engine

BACKEND = Path(__file__).resolve().parents[2]


def latest() -> str:
    """The migration that no other migration builds on."""
    files = [f.read_text(encoding="utf-8") for f in (BACKEND / "alembic" / "versions").glob("*.py")]
    found = {key: {m[1] for f in files if (m := re.search(rf'^{key}\b[^=]*= "(.+?)"', f, re.M))} for key in ("revision", "down_revision")}
    (last,) = found["revision"] - found["down_revision"]
    return last


def current(database: Engine) -> str | None:
    try:
        with database.connect() as connection:
            return connection.scalar(text("SELECT version_num FROM alembic_version"))
    except SQLAlchemyError:  # a new database, or one that cannot be reached. Alembic reports the second clearly.
        return None


def upgrade_if_needed() -> None:
    if current(engine) != latest():
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)
