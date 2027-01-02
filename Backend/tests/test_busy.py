import asyncio
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.core import database
from app.main import app


def test_a_crowd_waits_for_the_database_instead_of_failing(monkeypatch, tmp_path):
    """Once, requests waiting for a connection took every worker thread, and the ones holding connections got stuck."""
    engine = create_engine(f"sqlite:///{tmp_path}/busy.db", poolclass=QueuePool, pool_size=3, max_overflow=0, pool_timeout=3)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(engine))
    monkeypatch.setattr(database, "db_turns", asyncio.Semaphore(3))
    small = FastAPI()
    Db = Annotated[Session, Depends(database.get_db)]

    def signed_in(db: Db) -> None:
        db.execute(text("select 1"))

    @small.get("/", dependencies=[Depends(signed_in)])
    def page(db: Db) -> int:
        return db.scalar(text("select 1"))

    async def crowd() -> list[int]:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(small, raise_app_exceptions=False), base_url="http://test") as client:
            return [r.status_code for r in await asyncio.gather(*(client.get("/") for _ in range(150)))]

    assert set(asyncio.run(crowd())) == {200}
    engine.dispose()


def test_as_many_connections_as_requests_that_may_use_them():
    assert database.engine.pool.size() + database.engine.pool._max_overflow > database.MAX_DB_REQUESTS


def test_health_check_needs_no_worker_thread():
    assert asyncio.iscoroutinefunction(next(r.endpoint for r in app.routes if r.path == "/health"))
