from app.core.database import normalize_database_url


def test_normalize_sqlite_unchanged() -> None:
    assert normalize_database_url("sqlite:///./weathergpt.db") == "sqlite:///./weathergpt.db"


def test_normalize_postgres_scheme_and_supabase_ssl() -> None:
    raw = "postgres://postgres.abc:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
    result = normalize_database_url(raw)
    assert result.startswith("postgresql+psycopg://")
    assert "sslmode=require" in result


def test_normalize_preserves_existing_sslmode() -> None:
    raw = "postgresql://user:pass@db.xyz.supabase.co:5432/postgres?sslmode=verify-full"
    result = normalize_database_url(raw)
    assert result.startswith("postgresql+psycopg://")
    assert "sslmode=verify-full" in result
    assert result.count("sslmode=") == 1
