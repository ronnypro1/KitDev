# kitdev/core/warns.py

import sqlite3
import time

from kitdev.core.users import DB_FILE

_conn = None


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS warns ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "chat_id INTEGER NOT NULL, "
            "user_id INTEGER NOT NULL, "
            "reason TEXT NOT NULL DEFAULT '', "
            "created_at INTEGER NOT NULL)"
        )
        _conn.execute("CREATE INDEX IF NOT EXISTS warns_user ON warns (chat_id, user_id)")
        _conn.commit()
    return _conn


def count(chat_id, user_id):
    row = _db().execute(
        "SELECT COUNT(*) FROM warns WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)
    ).fetchone()
    return row[0]


def add(chat_id, user_id, reason=""):
    """Agrega una advertencia y devuelve cuántas lleva."""
    db = _db()
    db.execute(
        "INSERT INTO warns (chat_id, user_id, reason, created_at) VALUES (?, ?, ?, ?)",
        (chat_id, user_id, reason, int(time.time())),
    )
    db.commit()
    return count(chat_id, user_id)


def reasons(chat_id, user_id):
    """Motivos de las advertencias, de la más antigua a la más reciente."""
    rows = _db().execute(
        "SELECT reason FROM warns WHERE chat_id = ? AND user_id = ? ORDER BY id",
        (chat_id, user_id),
    ).fetchall()
    return [r[0] for r in rows]


def remove_last(chat_id, user_id):
    """Quita la última advertencia. Devuelve cuántas quedan, o None si no tenía."""
    db = _db()
    row = db.execute(
        "SELECT id FROM warns WHERE chat_id = ? AND user_id = ? ORDER BY id DESC LIMIT 1",
        (chat_id, user_id),
    ).fetchone()
    if row is None:
        return None
    db.execute("DELETE FROM warns WHERE id = ?", (row[0],))
    db.commit()
    return count(chat_id, user_id)


def reset(chat_id, user_id):
    """Borra todas las advertencias. Devuelve cuántas había."""
    db = _db()
    removed = db.execute(
        "DELETE FROM warns WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)
    ).rowcount
    db.commit()
    return removed
