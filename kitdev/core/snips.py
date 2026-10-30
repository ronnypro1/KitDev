# kitdev/core/snips.py

import re
import sqlite3
import time

from kitdev.core.users import DB_FILE

NAME = re.compile(r"^[\w-]{1,32}$")

_conn = None


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS snips ("
            "name TEXT PRIMARY KEY, "
            "kind TEXT NOT NULL, "
            "text TEXT NOT NULL DEFAULT '', "
            "file_id TEXT, "
            "created_at INTEGER NOT NULL)"
        )
        _conn.commit()
    return _conn


def clean_name(raw):
    """Nombre en minúsculas y sin el $ inicial; None si no es válido."""
    name = (raw or "").lstrip("$").lower()
    return name if NAME.match(name) else None


def save(name, kind, text="", file_id=None):
    """Guarda o reemplaza un snip. Devuelve True si es nuevo, False si lo actualizó."""
    db = _db()
    existed = db.execute("SELECT 1 FROM snips WHERE name = ?", (name,)).fetchone() is not None
    db.execute(
        "INSERT OR REPLACE INTO snips (name, kind, text, file_id, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (name, kind, text, file_id, int(time.time())),
    )
    db.commit()
    return not existed


def get(name):
    row = _db().execute(
        "SELECT kind, text, file_id FROM snips WHERE name = ?", (name,)
    ).fetchone()
    return {"kind": row[0], "text": row[1], "file_id": row[2]} if row else None


def delete(name):
    db = _db()
    removed = db.execute("DELETE FROM snips WHERE name = ?", (name,)).rowcount > 0
    db.commit()
    return removed


def all_snips():
    """Lista de (nombre, tipo) ordenada por nombre."""
    return _db().execute("SELECT name, kind FROM snips ORDER BY name").fetchall()
