"""SQLite persistence boundary for investigations, memory, audit, and approvals."""
import json
import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any


class SQLiteStore:
    def __init__(self, path: str):
        self.path = path
        self._lock = RLock()
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def connect(self):
        conn = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")
        return conn

    def _initialize(self):
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS investigations(id TEXT PRIMARY KEY, owner TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, investigation_id TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY(investigation_id) REFERENCES investigations(id));
            CREATE INDEX IF NOT EXISTS ix_memory_owner_investigation ON memory(owner, investigation_id);
            CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, owner TEXT NOT NULL, status TEXT NOT NULL, version INTEGER NOT NULL, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, correlation_id TEXT, created_at TEXT NOT NULL, details TEXT NOT NULL);
            """)

    def save_investigation(self, investigation: dict[str, Any]) -> None:
        with self._lock, self.connect() as db:
            db.execute("INSERT OR REPLACE INTO investigations(id,owner,body,created_at) VALUES(?,?,?,?)", (investigation["investigation_id"], investigation["user_id"], json.dumps(investigation, default=str), investigation["created_at"]))

    def get_investigation(self, investigation_id: str, owner: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT body FROM investigations WHERE id=? AND owner=?", (investigation_id, owner)).fetchone()
        return json.loads(row["body"]) if row else None

    def add_memory(self, owner: str, investigation_id: str, kind: str, body: dict, created_at: str) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO memory(owner,investigation_id,kind,body,created_at) VALUES(?,?,?,?,?)", (owner, investigation_id, kind, json.dumps(body, default=str), created_at))

    def list_memory(self, owner: str, investigation_id: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT kind,body,created_at FROM memory WHERE owner=? AND investigation_id=? ORDER BY id", (owner, investigation_id)).fetchall()
        return [{"kind": row["kind"], "body": json.loads(row["body"]), "created_at": row["created_at"]} for row in rows]

    def create_approval(self, record: dict) -> None:
        with self._lock, self.connect() as db:
            db.execute("INSERT INTO approvals(id,owner,status,version,body) VALUES(?,?,?,?,?)", (record["approval_id"], record["requested_by"], record["status"], record["version"], json.dumps(record, default=str)))

    def get_approval(self, approval_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT body FROM approvals WHERE id=?", (approval_id,)).fetchone()
        return json.loads(row["body"]) if row else None

    def update_approval(self, approval_id: str, expected_version: int, record: dict) -> bool:
        with self._lock, self.connect() as db:
            cur = db.execute("UPDATE approvals SET status=?,version=?,body=? WHERE id=? AND version=?", (record["status"], record["version"], json.dumps(record, default=str), approval_id, expected_version))
            return cur.rowcount == 1

    def audit(self, actor: str, action: str, target: str, correlation_id: str, created_at: str, details: dict) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO audit(actor,action,target,correlation_id,created_at,details) VALUES(?,?,?,?,?,?)", (actor, action, target, correlation_id, created_at, json.dumps(details, default=str)))

    def list_audit(self, target: str | None = None) -> list[dict]:
        query="SELECT actor,action,target,correlation_id,created_at,details FROM audit"
        params=()
        if target is not None:
            query += " WHERE target=?"
            params=(target,)
        query += " ORDER BY id"
        with self.connect() as db:
            rows=db.execute(query,params).fetchall()
        return [{"actor":r["actor"],"action":r["action"],"target":r["target"],"correlation_id":r["correlation_id"],"created_at":r["created_at"],"details":json.loads(r["details"])} for r in rows]
