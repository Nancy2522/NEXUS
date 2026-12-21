import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


# Project root/database/nexus.db
PROJECT_DIR = Path(__file__).resolve().parents[2]
DATABASE_DIR = PROJECT_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "nexus.db"

MAX_EXECUTIONS = 500


@contextmanager
def get_connection():
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA busy_timeout = 30000")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def encode(value):
    return json.dumps(value, ensure_ascii=False)


def decode(value, default=None):
    if value is None:
        return default
    return json.loads(value)


def init_database():
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as db:
        db.execute("PRAGMA journal_mode = WAL")

        db.executescript("""
            CREATE TABLE IF NOT EXISTS workflows (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                nodes_json TEXT NOT NULL,
                connections_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS executions (
                id TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                workflow_name TEXT NOT NULL,
                status TEXT NOT NULL,
                mode TEXT DEFAULT 'local',
                node_count INTEGER DEFAULT 0,
                connection_count INTEGER DEFAULT 0,
                logs_json TEXT NOT NULL,
                results_json TEXT NOT NULL,
                output_json TEXT NOT NULL,
                error TEXT,
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS schema_migrations (
                name TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_executions_workflow
            ON executions(workflow_id);

            CREATE INDEX IF NOT EXISTS idx_executions_status
            ON executions(status);

            CREATE INDEX IF NOT EXISTS idx_users_email
            ON users(email);
        """)

        # Import old JSON data only once.
        migrations = [
            ("workflows_json_v1", "workflows.json", "workflows"),
            ("executions_json_v1", "executions.json", "executions"),
        ]

        for migration_name, filename, table in migrations:
            already_migrated = db.execute(
                "SELECT 1 FROM schema_migrations WHERE name = ?",
                (migration_name,)
            ).fetchone()

            if already_migrated:
                continue

            old_file = PROJECT_DIR / "backend" / "data" / filename

            if old_file.exists():
                try:
                    records = json.loads(
                        old_file.read_text(encoding="utf-8")
                    )
                except (json.JSONDecodeError, OSError) as error:
                    raise RuntimeError(
                        f"Cannot migrate {filename}. "
                        "The original file has been preserved."
                    ) from error

                if not isinstance(records, list):
                    raise RuntimeError(
                        f"{filename} must contain a JSON list."
                    )
            else:
                records = []

            if table == "workflows":
                for item in records:
                    db.execute("""
                        INSERT OR IGNORE INTO workflows
                        (id, name, description, nodes_json,
                         connections_json, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        str(item["id"]),
                        item.get("name", "Untitled"),
                        item.get("description", ""),
                        encode(item.get("nodes", [])),
                        encode(item.get("connections", [])),
                        item.get("createdAt", ""),
                        item.get("updatedAt", ""),
                    ))

            else:
                for item in reversed(records):
                    db.execute("""
                        INSERT OR IGNORE INTO executions
                        (id, workflow_id, workflow_name, status, mode,
                         node_count, connection_count, logs_json,
                         results_json, output_json, error,
                         started_at, finished_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        str(item["id"]),
                        str(item.get("workflowId", "")),
                        item.get("workflowName", ""),
                        item.get("status", "failed"),
                        item.get("mode", "local"),
                        item.get("nodeCount", 0),
                        item.get("connectionCount", 0),
                        encode(item.get("logs", [])),
                        encode(item.get("results", [])),
                        encode(item.get("output", {})),
                        item.get("error"),
                        item.get("startedAt", ""),
                        item.get("finishedAt", ""),
                    ))

            db.execute(
                "INSERT INTO schema_migrations (name) VALUES (?)",
                (migration_name,)
            )


def workflow_from_row(row):
    if row is None:
        return None

    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "nodes": decode(row["nodes_json"], []),
        "connections": decode(row["connections_json"], []),
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def execution_from_row(row):
    if row is None:
        return None

    return {
        "id": row["id"],
        "workflowId": row["workflow_id"],
        "workflowName": row["workflow_name"],
        "status": row["status"],
        "mode": row["mode"],
        "nodeCount": row["node_count"],
        "connectionCount": row["connection_count"],
        "logs": decode(row["logs_json"], []),
        "results": decode(row["results_json"], []),
        "output": decode(row["output_json"], {}),
        "error": row["error"],
        "startedAt": row["started_at"],
        "finishedAt": row["finished_at"],
    }


# ---------------- USERS ----------------

def create_user(user_id, email, password_hash, created_at):
    with get_connection() as db:
        db.execute("""
            INSERT INTO users
            (id, email, password_hash, created_at, is_active)
            VALUES (?, ?, ?, ?, 1)
        """, (user_id, email.strip().lower(), password_hash, created_at))


def get_user_by_email(email):
    with get_connection() as db:
        row = db.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.strip().lower(),)
        ).fetchone()

    return dict(row) if row else None


def get_user_by_id(user_id):
    with get_connection() as db:
        row = db.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

    return dict(row) if row else None


# ---------------- WORKFLOWS ----------------

def get_workflows():
    with get_connection() as db:
        rows = db.execute(
            "SELECT * FROM workflows ORDER BY rowid ASC"
        ).fetchall()

    return [workflow_from_row(row) for row in rows]


def get_workflow(workflow_id):
    with get_connection() as db:
        row = db.execute(
            "SELECT * FROM workflows WHERE id = ?",
            (workflow_id,)
        ).fetchone()

    return workflow_from_row(row)


def create_workflow(item):
    with get_connection() as db:
        db.execute("""
            INSERT INTO workflows
            (id, name, description, nodes_json, connections_json,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            item["id"],
            item["name"],
            item["description"],
            encode(item["nodes"]),
            encode(item["connections"]),
            item["createdAt"],
            item["updatedAt"],
        ))

    return item


def update_workflow(workflow_id, item):
    with get_connection() as db:
        cursor = db.execute("""
            UPDATE workflows
            SET name = ?, description = ?, nodes_json = ?,
                connections_json = ?, updated_at = ?
            WHERE id = ?
        """, (
            item["name"],
            item["description"],
            encode(item["nodes"]),
            encode(item["connections"]),
            item["updatedAt"],
            workflow_id,
        ))

    return cursor.rowcount > 0


def delete_workflow(workflow_id):
    with get_connection() as db:
        cursor = db.execute(
            "DELETE FROM workflows WHERE id = ?",
            (workflow_id,)
        )

    return cursor.rowcount > 0


# ---------------- EXECUTIONS ----------------

def save_execution(item):
    with get_connection() as db:
        db.execute("""
            INSERT INTO executions
            (id, workflow_id, workflow_name, status, mode,
             node_count, connection_count, logs_json, results_json,
             output_json, error, started_at, finished_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item["id"],
            item["workflowId"],
            item["workflowName"],
            item["status"],
            item.get("mode", "local"),
            item["nodeCount"],
            item["connectionCount"],
            encode(item.get("logs", [])),
            encode(item.get("results", [])),
            encode(item.get("output", {})),
            item.get("error"),
            item["startedAt"],
            item["finishedAt"],
        ))

        db.execute("""
            DELETE FROM executions
            WHERE id NOT IN (
                SELECT id FROM executions
                ORDER BY rowid DESC LIMIT ?
            )
        """, (MAX_EXECUTIONS,))


def get_executions(limit=100, offset=0):
    with get_connection() as db:
        rows = db.execute("""
            SELECT * FROM executions
            ORDER BY rowid DESC
            LIMIT ? OFFSET ?
        """, (limit, offset)).fetchall()

    return [execution_from_row(row) for row in rows]


def get_execution(execution_id):
    with get_connection() as db:
        row = db.execute(
            "SELECT * FROM executions WHERE id = ?",
            (execution_id,)
        ).fetchone()

    return execution_from_row(row)