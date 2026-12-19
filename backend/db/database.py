import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import unquote, urlsplit

from backend.db.postgres import PostgresDatabase
from backend.infra.paths import app_data_dir, resource_path


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


class Database:
    def __init__(self, path=None, database_url=None):
        configured_url = database_url or (
            None if path is not None else os.environ.get("DATABASE_URL")
        )
        self._postgres = None
        if configured_url and configured_url.startswith(
            ("postgres://", "postgresql://")
        ):
            self.path = None
            self._postgres = PostgresDatabase(configured_url)
        else:
            if configured_url:
                self.path = self._sqlite_path(configured_url)
            else:
                self.path = Path(path) if path else app_data_dir() / "signbridge.db"
            if self.path != Path(":memory:"):
                self.path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate()

    @staticmethod
    def _sqlite_path(database_url):
        parsed = urlsplit(database_url)
        if parsed.scheme != "sqlite" or parsed.query or parsed.fragment:
            raise ValueError("DATABASE_URL must use sqlite or postgresql.")
        raw_path = unquote(parsed.path)
        if raw_path == "/:memory:":
            return Path(":memory:")
        if re.match(r"^/[A-Za-z]:/", raw_path) or raw_path.startswith("/./"):
            raw_path = raw_path[1:]
        elif parsed.netloc:
            raw_path = f"//{parsed.netloc}{raw_path}"
        return Path(raw_path)

    def connect(self):
        if self._postgres is not None:
            return self._postgres.connect()
        connection = sqlite3.connect(
            str(self.path),
            timeout=5.0,
            check_same_thread=False,
            factory=ClosingConnection,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    def migrate(self):
        if self._postgres is not None:
            migration_dir = resource_path("backend", "db", "migrations")
            PostgresDatabase.migrate(self._postgres, migration_dir)
            return
        with self.connect() as connection:
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_version "
                "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            migration_dir = resource_path("backend", "db", "migrations")
            migrations = sorted(migration_dir.glob("*.sql"))
            applied = {
                row["version"]
                for row in connection.execute("SELECT version FROM schema_version")
            }
            for migration in migrations:
                version = int(migration.name.split("_", 1)[0])
                if version in applied:
                    continue
                connection.execute("BEGIN")
                try:
                    connection.executescript(migration.read_text(encoding="utf-8"))
                    connection.execute(
                        "INSERT INTO schema_version (version) VALUES (?)", (version,)
                    )
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise

    def close(self):
        if self._postgres is not None:
            self._postgres.close()
