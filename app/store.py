"""SQLite persistence. A connection per call keeps it safe under FastAPI's thread pool."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from .schemas import Triage

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    text TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    sentiment TEXT NOT NULL,
    summary TEXT NOT NULL,
    suggested_reply TEXT NOT NULL,
    engine TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tickets_client ON tickets (client_id, id DESC);
"""


class TicketStore:
    def __init__(self, path: str):
        self.path = path
        with closing(self._connect()) as conn:
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def add(self, client_id: str, text: str, triage: Triage, engine: str) -> dict:
        created = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO tickets (client_id, created_at, text, category, priority, sentiment,"
                " summary, suggested_reply, engine) VALUES (?,?,?,?,?,?,?,?,?)",
                (client_id, created, text, triage.category, triage.priority, triage.sentiment,
                 triage.summary, triage.suggested_reply, engine),
            )
            ticket_id = cur.lastrowid
        return self.get(ticket_id, client_id)

    def get(self, ticket_id: int, client_id: str) -> dict | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM tickets WHERE id = ? AND client_id = ?", (ticket_id, client_id)
            ).fetchone()
        return self._public(row)

    def list(self, client_id: str, limit: int = 20) -> list[dict]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM tickets WHERE client_id = ? ORDER BY id DESC LIMIT ?",
                (client_id, limit),
            ).fetchall()
        return [self._public(r) for r in rows]

    def stats(self) -> dict:
        """Aggregate counts only; never exposes ticket text."""
        with closing(self._connect()) as conn:
            total = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
            by_category = dict(conn.execute("SELECT category, COUNT(*) FROM tickets GROUP BY category").fetchall())
            by_priority = dict(conn.execute("SELECT priority, COUNT(*) FROM tickets GROUP BY priority").fetchall())
        return {"total": total, "by_category": by_category, "by_priority": by_priority}

    @staticmethod
    def _public(row: sqlite3.Row | None) -> dict | None:
        if row is None:
            return None
        data = dict(row)
        data.pop("client_id", None)
        return data
