from asyncio import Semaphore
from collections.abc import AsyncGenerator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from app.core.config import settings


class Base(DeclarativeBase):
    pass


# Requests that may use the database at once. The others wait their turn without taking a worker thread (there are 40).
# If they waited inside threads, the requests holding connections could not get a thread to finish and everything froze.
MAX_DB_REQUESTS = 30
db_turns = Semaphore(MAX_DB_REQUESTS)

is_sqlite = settings.database_url.startswith("sqlite")
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    max_overflow=MAX_DB_REQUESTS,  # on top of the usual 5, which leaves some for background work
    connect_args={"check_same_thread": False} if is_sqlite else {},
)

if is_sqlite:
    # SQLite only honours ON DELETE CASCADE when asked to.
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys = ON")

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


async def get_db() -> AsyncGenerator[Session, None]:
    async with db_turns:
        db = SessionLocal()
        try:
            yield db
        finally:
            await run_in_threadpool(db.close)
