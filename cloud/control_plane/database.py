"""SQLite persistence for PRakash Cloud deployment metadata."""
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DATABASE_PATH = os.getenv(
    "PRAKASH_CLOUD_DB",
    str(Path(__file__).resolve().parent.parent / "prakash_cloud.db"),
)


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS deployments (
                id TEXT PRIMARY KEY,
                project_name TEXT NOT NULL,
                repository_url TEXT NOT NULL,
                branch TEXT NOT NULL,
                state TEXT NOT NULL,
                created_at TEXT NOT NULL,
                message TEXT NOT NULL,
                claimed_by TEXT,
                lease_expires_at TEXT
            )
            """
        )
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(deployments)").fetchall()
        }
        if "claimed_by" not in columns:
            connection.execute("ALTER TABLE deployments ADD COLUMN claimed_by TEXT")
        if "lease_expires_at" not in columns:
            connection.execute("ALTER TABLE deployments ADD COLUMN lease_expires_at TEXT")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_deployments_created_at "
            "ON deployments(created_at DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_deployments_state_created "
            "ON deployments(state, created_at)"
        )


def insert_deployment(item: Dict[str, Any]) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO deployments
            (id, project_name, repository_url, branch, state, created_at, message)
            VALUES (:id, :project_name, :repository_url, :branch, :state, :created_at, :message)
            """,
            item,
        )


def fetch_deployment(deployment_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM deployments WHERE id = ?", (deployment_id,)
        ).fetchone()
    return dict(row) if row else None


def fetch_deployments() -> List[Dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM deployments ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def claim_next_deployment(worker_id: str, lease_seconds: int) -> Optional[Dict[str, Any]]:
    """Atomically claim the oldest queued deployment for one worker."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(seconds=lease_seconds)
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            """
            SELECT id FROM deployments
            WHERE state = 'queued'
            ORDER BY created_at ASC
            LIMIT 1
            """
        ).fetchone()
        if row is None:
            return None
        cursor = connection.execute(
            """
            UPDATE deployments
            SET state = 'building', message = ?, claimed_by = ?, lease_expires_at = ?
            WHERE id = ? AND state = 'queued'
            """,
            (
                f"Claimed by worker {worker_id}; isolated build execution is not enabled.",
                worker_id,
                expires.isoformat(),
                row["id"],
            ),
        )
        if cursor.rowcount != 1:
            return None
        claimed = connection.execute(
            "SELECT * FROM deployments WHERE id = ?", (row["id"],)
        ).fetchone()
    return dict(claimed) if claimed else None


def update_deployment_state(
    deployment_id: str,
    state: str,
    message: str,
) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE deployments SET state = ?, message = ? WHERE id = ?",
            (state, message, deployment_id),
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM deployments WHERE id = ?", (deployment_id,)
        ).fetchone()
    return dict(row) if row else None
