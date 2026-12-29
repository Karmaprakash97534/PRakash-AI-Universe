"""SQLite persistence for PRakash Cloud deployment metadata."""
import os
import sqlite3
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
                message TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_deployments_created_at "
            "ON deployments(created_at DESC)"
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
            "SELECT * FROM deployments WHERE id = ?",
            (deployment_id,),
        ).fetchone()
    return dict(row) if row else None


def fetch_deployments() -> List[Dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM deployments ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def update_deployment_state(
    deployment_id: str,
    state: str,
    message: str,
) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE deployments
            SET state = ?, message = ?
            WHERE id = ?
            """,
            (state, message, deployment_id),
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM deployments WHERE id = ?",
            (deployment_id,),
        ).fetchone()
    return dict(row) if row else None
