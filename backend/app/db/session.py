"""Database engine and sessions."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

# prepare_threshold=None: Neon's connection pooler can clash with prepared statements.
connect_args = {"prepare_threshold": None} if "psycopg" in settings.database_url else {}

# pool_pre_ping: Neon sleeps when idle, so check a connection before reusing it.
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(engine)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
