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
                customer_id TEXT,
                project_name TEXT NOT NULL,
                repository_url TEXT NOT NULL,
                branch TEXT NOT NULL,
                state TEXT NOT NULL,
                created_at TEXT NOT NULL,
                message TEXT NOT NULL,
                claimed_by TEXT,
                lease_expires_at TEXT,
                attempt_count INTEGER NOT NULL DEFAULT 0,
                max_attempts INTEGER NOT NULL DEFAULT 3
            )
            """
        )
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(deployments)").fetchall()
        }
        if "customer_id" not in columns:
            connection.execute("ALTER TABLE deployments ADD COLUMN customer_id TEXT")
        if "claimed_by" not in columns:
            connection.execute("ALTER TABLE deployments ADD COLUMN claimed_by TEXT")
        if "lease_expires_at" not in columns:
            connection.execute("ALTER TABLE deployments ADD COLUMN lease_expires_at TEXT")
        if "attempt_count" not in columns:
            connection.execute("ALTER TABLE deployments ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0")
        if "max_attempts" not in columns:
            connection.execute("ALTER TABLE deployments ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 3")
        if "cancellation_requested" not in columns:
            connection.execute("ALTER TABLE deployments ADD COLUMN cancellation_requested INTEGER NOT NULL DEFAULT 0")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS deployment_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                deployment_id TEXT NOT NULL REFERENCES deployments(id) ON DELETE CASCADE,
                worker_id TEXT NOT NULL,
                level TEXT NOT NULL CHECK (level IN ('info', 'warning', 'error')),
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_deployment_logs_deployment_id ON deployment_logs(deployment_id, id)")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS deployment_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                deployment_id TEXT NOT NULL REFERENCES deployments(id) ON DELETE CASCADE,
                worker_id TEXT NOT NULL,
                cpu_percent REAL NOT NULL CHECK (cpu_percent >= 0 AND cpu_percent <= 100),
                memory_used_bytes INTEGER NOT NULL CHECK (memory_used_bytes >= 0),
                memory_limit_bytes INTEGER NOT NULL CHECK (memory_limit_bytes >= 0),
                build_duration_ms INTEGER NOT NULL CHECK (build_duration_ms >= 0),
                sampled_at TEXT NOT NULL
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_deployment_metrics_deployment_id ON deployment_metrics(deployment_id, id)")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS workers (
                worker_id TEXT PRIMARY KEY,
                version TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('online', 'offline')),
                last_seen_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_workers_last_seen ON workers(last_seen_at)")
        connection.execute("""CREATE TABLE IF NOT EXISTS customers (id TEXT PRIMARY KEY, name TEXT NOT NULL, api_key_hash TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1)""")
        connection.execute("""CREATE TABLE IF NOT EXISTS audit_events (id INTEGER PRIMARY KEY AUTOINCREMENT, actor_type TEXT NOT NULL, actor_id TEXT, event_type TEXT NOT NULL, target_id TEXT, created_at TEXT NOT NULL)""")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_audit_events_created ON audit_events(created_at DESC)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_deployments_customer_created ON deployments(customer_id, created_at DESC)")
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
            (id, customer_id, project_name, repository_url, branch, state, created_at, message)
            VALUES (:id, :customer_id, :project_name, :repository_url, :branch, :state, :created_at, :message)
            """,
            item,
        )

def insert_deployment_with_active_limit(item: Dict[str, Any], max_active: int) -> bool:
    """Atomically enforce a per-customer queued/building deployment limit."""
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT COUNT(*) AS active_count FROM deployments WHERE customer_id = ? AND state IN ('queued', 'building')",
            (item["customer_id"],),
        ).fetchone()
        if row["active_count"] >= max_active:
            return False
        connection.execute(
            """
            INSERT INTO deployments
            (id, customer_id, project_name, repository_url, branch, state, created_at, message)
            VALUES (:id, :customer_id, :project_name, :repository_url, :branch, :state, :created_at, :message)
            """,
            item,
        )
    return True



def request_deployment_cancellation(deployment_id: str, customer_id: str) -> Optional[Dict[str, Any]]:
    """Cancel queued jobs immediately or signal the active lease owner."""
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT state FROM deployments WHERE id=? AND customer_id=?", (deployment_id, customer_id)).fetchone()
        if row is None or row["state"] not in ("queued", "building"):
            return None
        if row["state"] == "queued":
            connection.execute("""UPDATE deployments SET state='cancelled', message='Cancelled by customer.', claimed_by=NULL, lease_expires_at=NULL, cancellation_requested=0 WHERE id=? AND customer_id=? AND state='queued'""", (deployment_id, customer_id))
        else:
            connection.execute("""UPDATE deployments SET cancellation_requested=1, message='Cancellation requested; waiting for worker acknowledgement.' WHERE id=? AND customer_id=? AND state='building'""", (deployment_id, customer_id))
        updated = connection.execute("SELECT * FROM deployments WHERE id=?", (deployment_id,)).fetchone()
    return dict(updated) if updated else None


def worker_cancellation_status(deployment_id: str, worker_id: str) -> Optional[bool]:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        row = connection.execute("""SELECT cancellation_requested FROM deployments WHERE id=? AND state='building' AND claimed_by=? AND lease_expires_at IS NOT NULL AND lease_expires_at >= ?""", (deployment_id, worker_id, now)).fetchone()
    return bool(row["cancellation_requested"]) if row else None


def acknowledge_deployment_cancellation(deployment_id: str, worker_id: str) -> Optional[Dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        cursor = connection.execute("""UPDATE deployments SET state='cancelled', message='Worker acknowledged cancellation.', cancellation_requested=0, claimed_by=NULL, lease_expires_at=NULL WHERE id=? AND state='building' AND claimed_by=? AND cancellation_requested=1 AND lease_expires_at IS NOT NULL AND lease_expires_at >= ?""", (deployment_id, worker_id, now))
        if cursor.rowcount != 1:
            return None
        row = connection.execute("SELECT * FROM deployments WHERE id=?", (deployment_id,)).fetchone()
    return dict(row) if row else None


def cancel_queued_deployment(deployment_id: str, customer_id: str) -> Optional[Dict[str, Any]]:
    """Atomically cancel a queued deployment for its owning customer only."""
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            """UPDATE deployments
               SET state = 'cancelled', message = 'Cancelled by customer.',
                   claimed_by = NULL, lease_expires_at = NULL
               WHERE id = ? AND customer_id = ? AND state = 'queued'""",
            (deployment_id, customer_id),
        )
        if cursor.rowcount != 1:
            return None
        row = connection.execute(
            "SELECT * FROM deployments WHERE id = ?", (deployment_id,)
        ).fetchone()
    return dict(row) if row else None


def fetch_deployment(deployment_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM deployments WHERE id = ?", (deployment_id,)
        ).fetchone()
    return dict(row) if row else None


def fetch_deployments(customer_id: str | None = None) -> List[Dict[str, Any]]:
    with get_connection() as connection:
        if customer_id is None:
            rows = connection.execute("SELECT * FROM deployments ORDER BY created_at DESC").fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM deployments WHERE customer_id = ? ORDER BY created_at DESC",
                (customer_id,),
            ).fetchall()
    return [dict(row) for row in rows]


def recover_expired_claims() -> int:
    """Return expired in-progress claims to the queue for another worker."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE deployments
            SET state = 'failed',
                message = 'Deployment stopped after reaching the maximum worker-attempt limit.',
                claimed_by = NULL,
                lease_expires_at = NULL
            WHERE state = 'building' AND lease_expires_at IS NOT NULL
              AND lease_expires_at < ? AND attempt_count >= max_attempts
            """,
            (now,),
        )
        cursor = connection.execute(
            """
            UPDATE deployments
            SET state = 'queued',
                message = 'Previous worker lease expired; deployment returned to queue.',
                claimed_by = NULL,
                lease_expires_at = NULL
            WHERE state = 'building' AND lease_expires_at IS NOT NULL
              AND lease_expires_at < ? AND attempt_count < max_attempts
            """,
            (now,),
        )
        return cursor.rowcount


def heartbeat_deployment(
    deployment_id: str, worker_id: str, lease_seconds: int
) -> Optional[Dict[str, Any]]:
    """Extend a live lease only for its current worker owner."""
    now = datetime.now(timezone.utc)
    expires = (now + timedelta(seconds=lease_seconds)).isoformat()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE deployments
            SET lease_expires_at = ?, message = ?
            WHERE id = ? AND state = 'building' AND claimed_by = ?
              AND lease_expires_at >= ?
            """,
            (
                expires,
                f"Worker {worker_id} heartbeat received; lease extended.",
                deployment_id,
                worker_id,
                now.isoformat(),
            ),
        )
        if cursor.rowcount != 1:
            return None
        row = connection.execute(
            "SELECT * FROM deployments WHERE id = ?", (deployment_id,)
        ).fetchone()
    return dict(row) if row else None


def claim_next_deployment(worker_id: str, lease_seconds: int) -> Optional[Dict[str, Any]]:
    """Recover expired leases, then atomically claim the oldest queued deployment."""
    recover_expired_claims()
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
            SET state = 'building', message = ?, claimed_by = ?, lease_expires_at = ?,
                attempt_count = attempt_count + 1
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
    worker_id: str,
) -> Optional[Dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE deployments
            SET state = ?, message = ?, claimed_by = NULL, lease_expires_at = NULL
            WHERE id = ? AND state = 'building' AND claimed_by = ?
              AND lease_expires_at IS NOT NULL AND lease_expires_at >= ?
            """,
            (state, message, deployment_id, worker_id, now),
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM deployments WHERE id = ?", (deployment_id,)
        ).fetchone()
    return dict(row) if row else None


def create_customer(customer_id: str, name: str, api_key_hash: str, created_at: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO customers (id, name, api_key_hash, created_at) VALUES (?, ?, ?, ?)",
            (customer_id, name, api_key_hash, created_at),
        )


def deactivate_customer(customer_id: str) -> bool:
    """Deactivate a customer API key without exposing or returning its secret."""
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE customers SET active = 0 WHERE id = ? AND active = 1",
            (customer_id,),
        )
        return cursor.rowcount == 1


def rotate_customer_key(customer_id: str, api_key_hash: str) -> bool:
    """Replace the active customer's key hash; the plaintext key is never stored."""
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE customers SET api_key_hash = ? WHERE id = ? AND active = 1",
            (api_key_hash, customer_id),
        )
        return cursor.rowcount == 1


def find_active_customer_by_key_hash(api_key_hash: str) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, name FROM customers WHERE api_key_hash = ? AND active = 1",
            (api_key_hash,),
        ).fetchone()
    return dict(row) if row else None

def record_audit_event(actor_type: str, actor_id: str | None, event_type: str, target_id: str | None, created_at: str) -> None:
    """Record security-relevant metadata only; never pass plaintext credentials."""
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO audit_events (actor_type, actor_id, event_type, target_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (actor_type, actor_id, event_type, target_id, created_at),
        )


def fetch_audit_events(limit: int = 100) -> List[Dict[str, Any]]:
    """Return newest audit metadata for internal diagnostics and tests."""
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT id, actor_type, actor_id, event_type, target_id, created_at FROM audit_events ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def check_database() -> bool:
    """Return whether the configured SQLite database accepts a simple query."""
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1").fetchone()
        return True
    except sqlite3.Error:
        return False


def insert_worker_log(deployment_id: str, worker_id: str, level: str, message: str, created_at: str, max_rows: int = 1000) -> Optional[Dict[str, Any]]:
    """Store a log line only for the current worker's active deployment lease."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        owner = connection.execute(
            """SELECT id FROM deployments
               WHERE id = ? AND state = 'building' AND claimed_by = ?
                 AND lease_expires_at IS NOT NULL AND lease_expires_at >= ?""",
            (deployment_id, worker_id, now),
        ).fetchone()
        if owner is None:
            return None
        connection.execute(
            """INSERT INTO deployment_logs
               (deployment_id, worker_id, level, message, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (deployment_id, worker_id, level, message, created_at),
        )
        connection.execute(
            """DELETE FROM deployment_logs
               WHERE deployment_id = ? AND id NOT IN (
                   SELECT id FROM deployment_logs WHERE deployment_id = ?
                   ORDER BY id DESC LIMIT ?
               )""",
            (deployment_id, deployment_id, max_rows),
        )
        row = connection.execute(
            """SELECT id, deployment_id, worker_id, level, message, created_at
               FROM deployment_logs WHERE deployment_id = ?
               ORDER BY id DESC LIMIT 1""",
            (deployment_id,),
        ).fetchone()
    return dict(row) if row else None


def fetch_customer_deployment_logs(deployment_id: str, customer_id: str, after_id: int = 0, limit: int = 200) -> List[Dict[str, Any]]:
    """Return log lines only when the deployment belongs to the requesting tenant."""
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT logs.id, logs.deployment_id, logs.worker_id, logs.level,
                      logs.message, logs.created_at
               FROM deployment_logs AS logs
               JOIN deployments AS deployments ON deployments.id = logs.deployment_id
               WHERE logs.deployment_id = ? AND deployments.customer_id = ?
                 AND logs.id > ?
               ORDER BY logs.id ASC LIMIT ?""",
            (deployment_id, customer_id, after_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def insert_worker_metric(deployment_id: str, worker_id: str, cpu_percent: float,
                         memory_used_bytes: int, memory_limit_bytes: int,
                         build_duration_ms: int, sampled_at: str,
                         max_rows: int = 500) -> Optional[Dict[str, Any]]:
    """Store one resource snapshot only for the active lease owner."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        owner = connection.execute(
            """SELECT id FROM deployments
               WHERE id = ? AND state = 'building' AND claimed_by = ?
                 AND lease_expires_at IS NOT NULL AND lease_expires_at >= ?""",
            (deployment_id, worker_id, now),
        ).fetchone()
        if owner is None:
            return None
        connection.execute(
            """INSERT INTO deployment_metrics
               (deployment_id, worker_id, cpu_percent, memory_used_bytes,
                memory_limit_bytes, build_duration_ms, sampled_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (deployment_id, worker_id, cpu_percent, memory_used_bytes,
             memory_limit_bytes, build_duration_ms, sampled_at),
        )
        connection.execute(
            """DELETE FROM deployment_metrics
               WHERE deployment_id = ? AND id NOT IN (
                   SELECT id FROM deployment_metrics WHERE deployment_id = ?
                   ORDER BY id DESC LIMIT ?
               )""",
            (deployment_id, deployment_id, max_rows),
        )
        row = connection.execute(
            """SELECT id, deployment_id, worker_id, cpu_percent, memory_used_bytes,
                      memory_limit_bytes, build_duration_ms, sampled_at
               FROM deployment_metrics WHERE deployment_id = ?
               ORDER BY id DESC LIMIT 1""",
            (deployment_id,),
        ).fetchone()
    return dict(row) if row else None


def fetch_customer_deployment_metrics(deployment_id: str, customer_id: str,
                                      after_id: int = 0, limit: int = 200) -> List[Dict[str, Any]]:
    """Return metric snapshots only for a deployment owned by this customer."""
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT metrics.id, metrics.deployment_id, metrics.worker_id,
                      metrics.cpu_percent, metrics.memory_used_bytes,
                      metrics.memory_limit_bytes, metrics.build_duration_ms,
                      metrics.sampled_at
               FROM deployment_metrics AS metrics
               JOIN deployments AS deployments ON deployments.id = metrics.deployment_id
               WHERE metrics.deployment_id = ? AND deployments.customer_id = ?
                 AND metrics.id > ?
               ORDER BY metrics.id ASC LIMIT ?""",
            (deployment_id, customer_id, after_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def record_worker_heartbeat(worker_id: str, version: str, seen_at: str) -> Dict[str, Any]:
    """Register or refresh a worker's last-seen timestamp."""
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO workers (worker_id, version, status, last_seen_at, created_at)
               VALUES (?, ?, 'online', ?, ?)
               ON CONFLICT(worker_id) DO UPDATE SET
                   version = excluded.version,
                   status = 'online',
                   last_seen_at = excluded.last_seen_at""",
            (worker_id, version, seen_at, seen_at),
        )
        row = connection.execute(
            "SELECT worker_id, version, status, last_seen_at, created_at FROM workers WHERE worker_id = ?",
            (worker_id,),
        ).fetchone()
    return dict(row)


def fetch_worker_statuses(stale_before: str) -> List[Dict[str, Any]]:
    """Return workers and derive offline status from a stale heartbeat."""
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT worker_id, version,
                      CASE WHEN last_seen_at < ? THEN 'offline' ELSE 'online' END AS status,
                      last_seen_at, created_at
               FROM workers ORDER BY worker_id""",
            (stale_before,),
        ).fetchall()
    return [dict(row) for row in rows]
