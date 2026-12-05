import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent / "codescribe_history.db"


@contextmanager
def _connect():
    database_url = os.getenv("DATABASE_URL")

    if database_url:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as error:
            raise RuntimeError(
                "DATABASE_URL is configured, but psycopg 3 is not installed."
            ) from error

        try:
            connection = psycopg.connect(database_url, row_factory=dict_row)
        except psycopg.Error as error:
            raise RuntimeError(
                "Could not connect to PostgreSQL using DATABASE_URL."
            ) from error

        with connection:
            yield connection
        return

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        yield connection


def _execute(connection, query, parameters=()):
    if not isinstance(connection, sqlite3.Connection):
        query = query.replace("?", "%s")
    return connection.execute(query, parameters)


def _current_timestamp(connection):
    return (
        "CURRENT_TIMESTAMP"
        if isinstance(connection, sqlite3.Connection)
        else "CURRENT_TIMESTAMP::text"
    )


def initialize_history_db():
    with _connect() as connection:
        timestamp_default = _current_timestamp(connection)

        connection.execute(f"""
            CREATE TABLE IF NOT EXISTS repository_snapshots (
                repository TEXT PRIMARY KEY,
                branch TEXT NOT NULL,
                commit_sha TEXT NOT NULL,
                documentation TEXT NOT NULL,
                updated_at TEXT DEFAULT {timestamp_default}
            )
        """)

        connection.execute(f"""
            CREATE TABLE IF NOT EXISTS pending_documentation (
                repository TEXT PRIMARY KEY,
                branch TEXT NOT NULL,
                commit_sha TEXT NOT NULL,
                documentation TEXT NOT NULL,
                change_report TEXT NOT NULL,
                created_at TEXT DEFAULT {timestamp_default}
            )
        """)


def get_repository_snapshot(repository):
    with _connect() as connection:
        row = _execute(connection, """
            SELECT repository, branch, commit_sha,
                   documentation, updated_at
            FROM repository_snapshots
            WHERE repository = ?
        """, (repository,)).fetchone()

        return dict(row) if row else None


def save_repository_snapshot(repository, branch, commit_sha, documentation):
    with _connect() as connection:
        _execute(connection, f"""
            INSERT INTO repository_snapshots (
                repository, branch, commit_sha, documentation
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(repository) DO UPDATE SET
                branch = excluded.branch,
                commit_sha = excluded.commit_sha,
                documentation = excluded.documentation,
                updated_at = {_current_timestamp(connection)}
        """, (repository, branch, commit_sha, documentation))


def save_pending_documentation(
    repository,
    branch,
    commit_sha,
    documentation,
    change_report
):
    with _connect() as connection:
        _execute(connection, f"""
            INSERT INTO pending_documentation (
                repository, branch, commit_sha,
                documentation, change_report
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(repository) DO UPDATE SET
                branch = excluded.branch,
                commit_sha = excluded.commit_sha,
                documentation = excluded.documentation,
                change_report = excluded.change_report,
                created_at = {_current_timestamp(connection)}
        """, (
            repository,
            branch,
            commit_sha,
            documentation,
            change_report
        ))


def get_pending_documentation(repository):
    with _connect() as connection:
        row = _execute(connection, """
            SELECT repository, branch, commit_sha,
                   documentation, change_report, created_at
            FROM pending_documentation
            WHERE repository = ?
        """, (repository,)).fetchone()

        return dict(row) if row else None


def accept_pending_documentation(repository):
    """Promote a pending proposal to the accepted repository snapshot."""

    with _connect() as connection:
        pending = _execute(connection, """
            SELECT branch, commit_sha, documentation
            FROM pending_documentation
            WHERE repository = ?
        """, (repository,)).fetchone()

        if pending is None:
            return False

        _execute(connection, f"""
            INSERT INTO repository_snapshots (
                repository, branch, commit_sha, documentation
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(repository) DO UPDATE SET
                branch = excluded.branch,
                commit_sha = excluded.commit_sha,
                documentation = excluded.documentation,
                updated_at = {_current_timestamp(connection)}
        """, (
            repository,
            pending["branch"],
            pending["commit_sha"],
            pending["documentation"]
        ))

        _execute(connection, """
            DELETE FROM pending_documentation
            WHERE repository = ?
        """, (repository,))

        return True


def reject_pending_documentation(repository):
    """Discard a proposal without changing the accepted snapshot."""

    with _connect() as connection:
        cursor = _execute(connection, """
            DELETE FROM pending_documentation
            WHERE repository = ?
        """, (repository,))

        return cursor.rowcount > 0
