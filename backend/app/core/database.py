from collections.abc import Generator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def normalize_database_url(database_url: str) -> str:
    """Normalize Postgres/Supabase URLs to use psycopg3 and TLS when required."""
    url = database_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]

    if url.startswith("postgresql+psycopg://"):
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        if ("supabase.co" in host or "supabase.com" in host) and "sslmode" not in query:
            query["sslmode"] = "require"
            url = urlunsplit(
                (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
            )
    return url


def _build_engine(database_url: str) -> Engine:
    normalized_url = normalize_database_url(database_url)
    connect_args: dict[str, object] = {}

    if normalized_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    elif normalized_url.startswith("postgresql+psycopg://"):
        parts = urlsplit(normalized_url)
        host = (parts.hostname or "").lower()
        # Supabase transaction pooler (PgBouncer on port 6543) requires disabling prepared statements
        if "pooler.supabase.com" in host or parts.port == 6543:
            connect_args["prepare_threshold"] = None

    return create_engine(normalized_url, connect_args=connect_args, pool_pre_ping=True)


engine = _build_engine(settings.DATABASE_URL)

# Ensure SQLite enforces foreign key constraints (required for ON DELETE CASCADE)
if settings.DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
