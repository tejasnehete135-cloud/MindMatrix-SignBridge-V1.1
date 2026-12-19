from pathlib import Path

from backend.db.postgres import adapt_migration_statement, adapt_query

ROOT = Path(__file__).resolve().parents[2]


def test_migration_adapter_translates_all_existing_sql_without_editing_sources():
    migrations = sorted((ROOT / "backend" / "db" / "migrations").glob("*.sql"))
    assert [path.name for path in migrations] == [
        "001_users.sql",
        "002_settings.sql",
        "004_phrases.sql",
        "005_datasets.sql",
        "006_model_runs.sql",
        "007_platform_modules.sql",
        "008_web_sessions.sql",
    ]
    for migration in migrations:
        source = migration.read_text(encoding="utf-8")
        for statement in source.split(";"):
            if not statement.strip():
                continue
            translated = adapt_migration_statement(statement)
            assert "AUTOINCREMENT" not in translated.upper()
            assert "COLLATE NOCASE" not in translated.upper()
            assert "INSERT OR IGNORE" not in translated.upper()
    assert "AUTOINCREMENT" in (
        ROOT / "backend" / "db" / "migrations" / "001_users.sql"
    ).read_text(encoding="utf-8")


def test_postgres_query_adapter_preserves_insert_errors_and_translates_sqlite_forms():
    ordinary = adapt_query("INSERT INTO users (display_name, email) VALUES (?, ?)")
    assert ordinary == (
        "INSERT INTO users (display_name, email) VALUES (%s, %s) RETURNING id"
    )
    ignored = adapt_query("INSERT OR IGNORE INTO settings (user_id, key) VALUES (?, ?)")
    assert "ON CONFLICT DO NOTHING" in ignored
    case_insensitive = adapt_query("SELECT * FROM users WHERE email = ? COLLATE NOCASE")
    assert "LOWER(email) = LOWER(%s)" in case_insensitive
    assert adapt_query("UPDATE users SET updated_at=CURRENT_TIMESTAMP").endswith(
        "CURRENT_TIMESTAMP::text"
    )
