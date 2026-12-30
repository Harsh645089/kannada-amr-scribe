"""Local SQLite store for saved/approved cases (stays on the user's machine)."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "cases.db"


def _conn(path=None):
    p = Path(path or DB_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(p)
    c.execute("""CREATE TABLE IF NOT EXISTS cases(
        id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, status TEXT, label TEXT, payload TEXT)""")
    return c


def save_case(payload: dict, status: str = "draft", label: str = "", path=None) -> int:
    with _conn(path) as c:
        cur = c.execute("INSERT INTO cases(created,status,label,payload) VALUES(?,?,?,?)",
                        (datetime.now(timezone.utc).isoformat(timespec="seconds"), status, label,
                         json.dumps(payload, ensure_ascii=False, default=str)))
        return cur.lastrowid


def list_cases(path=None):
    with _conn(path) as c:
        return c.execute("SELECT id,created,status,label FROM cases ORDER BY id DESC").fetchall()


def load_case(case_id: int, path=None) -> dict | None:
    with _conn(path) as c:
        row = c.execute("SELECT payload FROM cases WHERE id=?", (case_id,)).fetchone()
    return json.loads(row[0]) if row else None


def delete_case(case_id: int, path=None) -> bool:
    """Permanently remove one saved case from the local database. Returns True if a row was deleted."""
    with _conn(path) as c:
        cur = c.execute("DELETE FROM cases WHERE id=?", (case_id,))
        return cur.rowcount > 0
