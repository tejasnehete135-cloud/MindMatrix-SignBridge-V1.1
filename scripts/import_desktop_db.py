import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from backend.config import load_environment
from backend.db.database import Database

load_environment()

TABLE_ORDER = (
    "users",
    "settings",
    "phrases",
    "datasets",
    "dataset_categories",
    "dataset_collection_sessions",
    "dataset_samples",
    "dataset_review_history",
    "dataset_exports",
    "model_runs",
    "model_versions",
    "model_metrics",
    "active_model_pointer",
    "platform_preferences",
    "recognition_history_sessions",
    "practice_attempts",
    "feedback_notes",
)
AUTO_ID_TABLES = {
    "users",
    "phrases",
    "datasets",
    "dataset_categories",
    "dataset_collection_sessions",
    "dataset_samples",
    "dataset_review_history",
    "dataset_exports",
    "model_runs",
    "model_versions",
    "model_metrics",
    "recognition_history_sessions",
    "practice_attempts",
    "feedback_notes",
}


def _read_only_connection(path):
    uri = path.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only=ON")
    return connection


def _source_tables(connection):
    return {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }


def _source_columns(connection, table):
    return [row["name"] for row in connection.execute(f'PRAGMA table_info("{table}")')]


def _source_primary_key(connection, table):
    rows = connection.execute(f'PRAGMA table_info("{table}")').fetchall()
    return [
        row["name"] for row in sorted(rows, key=lambda item: item["pk"]) if row["pk"]
    ]


def _target_columns(connection, table, postgres):
    if postgres:
        rows = connection.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema=current_schema() AND table_name=? "
            "ORDER BY ordinal_position",
            (table,),
        ).fetchall()
        return [row["column_name"] for row in rows]
    return [row["name"] for row in connection.execute(f'PRAGMA table_info("{table}")')]


def _row_dict(row):
    return dict(row)


def _same_values(existing, row, columns):
    return all(existing.get(column) == row.get(column) for column in columns)


def _import_table(source, target, table, postgres, dry_run):
    source_columns = _source_columns(source, table)
    primary_key = _source_primary_key(source, table)
    if not primary_key:
        raise ValueError(f"Source table {table} has no primary key.")
    rows = [_row_dict(row) for row in source.execute(f'SELECT * FROM "{table}"')]
    target_columns = _target_columns(target, table, postgres)
    unknown_columns = set(source_columns) - set(target_columns)
    if unknown_columns:
        raise ValueError(
            f"Source table {table} has columns absent from the target: "
            + ", ".join(sorted(unknown_columns))
        )

    report = {
        "source_rows": len(rows),
        "target_rows_before": target.execute(
            f'SELECT COUNT(*) FROM "{table}"'
        ).fetchone()[0],
        "imported": 0,
        "unchanged": 0,
        "conflicts": 0,
    }
    if dry_run:
        return report

    columns = [column for column in source_columns if column in target_columns]
    placeholders = ", ".join("?" for _ in columns)
    column_sql = ", ".join(f'"{column}"' for column in columns)
    statement = (
        f'INSERT OR IGNORE INTO "{table}" ({column_sql}) VALUES ({placeholders})'
    )
    key_clause = " AND ".join(f'"{column}"=?' for column in primary_key)
    for row in rows:
        existing_row = target.execute(
            f'SELECT * FROM "{table}" WHERE {key_clause}',
            tuple(row[column] for column in primary_key),
        ).fetchone()
        existing = _row_dict(existing_row) if existing_row else None
        if existing is not None:
            if (
                table == "active_model_pointer"
                and existing.get("model_version_id") is None
                and row.get("model_version_id") is not None
            ):
                target.execute(
                    "UPDATE active_model_pointer SET model_version_id=?, updated_at=? "
                    "WHERE id=?",
                    (
                        row["model_version_id"],
                        row["updated_at"],
                        row["id"],
                    ),
                )
                report["imported"] += 1
                continue
            report[
                "unchanged" if _same_values(existing, row, columns) else "conflicts"
            ] += 1
            continue

        result = target.execute(statement, tuple(row[column] for column in columns))
        if result.rowcount == 1:
            report["imported"] += 1
        else:
            report["conflicts"] += 1
    return report


def import_database(source_path, target_database, *, dry_run=False):
    source_path = Path(source_path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"Desktop database does not exist: {source_path}")
    if (
        target_database._postgres is None
        and target_database.path.resolve() == source_path
    ):
        raise ValueError("Source and target database must be different files.")

    report = {
        "dry_run": bool(dry_run),
        "sessions_imported": False,
        "tables": {},
    }
    with _read_only_connection(source_path) as source:
        available = _source_tables(source)
        with target_database.connect() as target:
            for table in TABLE_ORDER:
                if table not in available:
                    continue
                report["tables"][table] = _import_table(
                    source,
                    target,
                    table,
                    target_database._postgres is not None,
                    dry_run,
                )
                if table == "users" and report["tables"][table]["conflicts"]:
                    raise ValueError(
                        "Conflicting user records were found; the import was rolled back "
                        "to prevent cross-user data mixing."
                    )
            if not dry_run and target_database._postgres is not None:
                for table in TABLE_ORDER:
                    if table not in AUTO_ID_TABLES:
                        continue
                    target.execute(
                        "SELECT setval(pg_get_serial_sequence(?, 'id'), "
                        f'COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM "{table}"',
                        (table,),
                    )
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Import a desktop SQLite database into the web database."
    )
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report table counts without importing data.",
    )
    parser.add_argument(
        "--database-url",
        help="Target DATABASE_URL; defaults to the environment configuration.",
    )
    args = parser.parse_args(argv)
    target_url = args.database_url or os.environ.get(
        "DATABASE_URL",
        "sqlite:///./data/signbridge-web.db",
    )
    target = Database(database_url=target_url)
    try:
        result = import_database(args.source, target, dry_run=args.dry_run)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
        print(f"Import failed: {exc}", file=sys.stderr)
        return 1
    finally:
        target.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
