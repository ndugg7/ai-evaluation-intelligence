"""
Read-only SQLite access layer using parameterized queries exclusively.
All analytical endpoints open SQLite with `mode=ro` URI semantics so no public API call
can mutate the shared evaluation dataset.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.config import DATABASE_PATH


def _readonly_uri(db_path: Path) -> str:
    resolved = db_path.resolve().as_posix()
    return f"file:{resolved}?mode=ro"


@contextmanager
def get_readonly_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or DATABASE_PATH
    if not path.exists():
        raise FileNotFoundError(f"Evaluation database not found at {path}")
    conn = sqlite3.connect(_readonly_uri(path), uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    try:
        yield conn
    finally:
        conn.close()


def fetch_all(sql: str, params: tuple[Any, ...] | list[Any] = (), db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_readonly_conn(db_path) as conn:
        cur = conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]


def fetch_one(sql: str, params: tuple[Any, ...] | list[Any] = (), db_path: Path | None = None) -> dict[str, Any] | None:
    with get_readonly_conn(db_path) as conn:
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None


def fetch_scalar(sql: str, params: tuple[Any, ...] | list[Any] = (), db_path: Path | None = None) -> Any:
    with get_readonly_conn(db_path) as conn:
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row is not None else None
