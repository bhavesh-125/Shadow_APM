
from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from backend.app.config import settings


def build_database_url() -> URL:
    password = settings.db_password.get_secret_value()

    if not password:
        raise ValueError(
            "Database password is missing. Configure SHADOWAPM_DB_PASSWORD in .env."
        )

    return URL.create(
        drivername="postgresql+psycopg",
        username=settings.db_user,
        password=password,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )


@lru_cache(maxsize=1)
def get_engine():
    """Create and cache the PostgreSQL engine only when needed."""
    return create_engine(
        build_database_url(),
        pool_pre_ping=True,
        echo=False,
    )


def SessionLocal() -> Session:
    """Create a database session using the lazy PostgreSQL engine."""
    return Session(
        bind=get_engine(),
        autoflush=False,
        autocommit=False,
    )


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
