
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "codescribe_history.db"


def initialize_history_db():
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS repository_snapshots (
                repository TEXT PRIMARY KEY,
                branch TEXT NOT NULL,
                commit_sha TEXT NOT NULL,
                documentation TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS pending_documentation (
                repository TEXT PRIMARY KEY,
                branch TEXT NOT NULL,
                commit_sha TEXT NOT NULL,
                documentation TEXT NOT NULL,
                change_report TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)


def get_repository_snapshot(repository):
    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        row = connection.execute("""
            SELECT repository, branch, commit_sha,
                   documentation, updated_at
            FROM repository_snapshots
            WHERE repository = ?
        """, (repository,)).fetchone()

        return dict(row) if row else None


def save_repository_snapshot(repository, branch, commit_sha, documentation):
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            INSERT INTO repository_snapshots (
                repository, branch, commit_sha, documentation
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(repository) DO UPDATE SET
                branch = excluded.branch,
                commit_sha = excluded.commit_sha,
                documentation = excluded.documentation,
                updated_at = CURRENT_TIMESTAMP
        """, (repository, branch, commit_sha, documentation))


def save_pending_documentation(
    repository,
    branch,
    commit_sha,
    documentation,
    change_report
):
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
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
                created_at = CURRENT_TIMESTAMP
        """, (
            repository,
            branch,
            commit_sha,
            documentation,
            change_report
        ))


def get_pending_documentation(repository):
    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        row = connection.execute("""
            SELECT repository, branch, commit_sha,
                   documentation, change_report, created_at
            FROM pending_documentation
            WHERE repository = ?
        """, (repository,)).fetchone()

        return dict(row) if row else None


def accept_pending_documentation(repository):
    """Promote a pending proposal to the accepted repository snapshot."""

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        pending = connection.execute("""
            SELECT branch, commit_sha, documentation
            FROM pending_documentation
            WHERE repository = ?
        """, (repository,)).fetchone()

        if pending is None:
            return False

        connection.execute("""
            INSERT INTO repository_snapshots (
                repository, branch, commit_sha, documentation
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(repository) DO UPDATE SET
                branch = excluded.branch,
                commit_sha = excluded.commit_sha,
                documentation = excluded.documentation,
                updated_at = CURRENT_TIMESTAMP
        """, (
            repository,
            pending["branch"],
            pending["commit_sha"],
            pending["documentation"]
        ))

        connection.execute("""
            DELETE FROM pending_documentation
            WHERE repository = ?
        """, (repository,))

        return True


def reject_pending_documentation(repository):
    """Discard a proposal without changing the accepted snapshot."""

    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute("""
            DELETE FROM pending_documentation
            WHERE repository = ?
        """, (repository,))

        return cursor.rowcount > 0
