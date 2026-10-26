# kitdev/core/users.py

import os
import sqlite3
import time
from pathlib import Path

DB_FILE = Path("data/kitdev.sqlite3")
PM_KEEP_DAYS = 30

_conn = None


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "user_id INTEGER PRIMARY KEY, "
            "first_name TEXT, "
            "username TEXT, "
            "joined_at INTEGER NOT NULL, "
            "blocked INTEGER NOT NULL DEFAULT 0)"
        )
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS pm_map ("
            "chat_id INTEGER NOT NULL, "
            "message_id INTEGER NOT NULL, "
            "user_id INTEGER NOT NULL, "
            "created_at INTEGER NOT NULL, "
            "PRIMARY KEY (chat_id, message_id))"
        )
        try:
            _conn.execute("ALTER TABLE users ADD COLUMN banned INTEGER NOT NULL DEFAULT 0")
        except sqlite3.OperationalError:
            pass  # la columna ya existe
        _conn.execute(
            "DELETE FROM pm_map WHERE created_at < ?",
            (int(time.time()) - PM_KEEP_DAYS * 86400,),
        )
        _conn.commit()
        try:
            os.chmod(DB_FILE, 0o600)
        except OSError:
            pass
    return _conn


def add(user):
    """Registra a un usuario que inició el bot. Devuelve True si es nuevo."""
    if getattr(user, "is_bot", False):
        return False
    db = _db()
    cursor = db.execute(
        "INSERT OR IGNORE INTO users (user_id, first_name, username, joined_at) "
        "VALUES (?, ?, ?, ?)",
        (user.id, user.first_name, user.username, int(time.time())),
    )
    is_new = cursor.rowcount == 1
    if not is_new:
        # Ya existía: actualiza sus datos y lo reactiva (volvió a iniciar el bot)
        db.execute(
            "UPDATE users SET first_name = ?, username = ?, blocked = 0 WHERE user_id = ?",
            (user.first_name, user.username, user.id),
        )
    db.commit()
    return is_new


def count(active_only=True):
    where = " WHERE blocked = 0" if active_only else ""
    return _db().execute(f"SELECT COUNT(*) FROM users{where}").fetchone()[0]


def iter_ids(batch=1000):
    """Devuelve los IDs activos por tandas, sin cargarlos todos en memoria."""
    last = 0
    while True:
        rows = (
            _db()
            .execute(
                "SELECT user_id FROM users WHERE blocked = 0 AND user_id > ? "
                "ORDER BY user_id LIMIT ?",
                (last, batch),
            )
            .fetchall()
        )
        if not rows:
            return
        for (user_id,) in rows:
            yield user_id
        last = rows[-1][0]


def mark_blocked(user_id):
    db = _db()
    db.execute("UPDATE users SET blocked = 1 WHERE user_id = ?", (user_id,))
    db.commit()


def link_pm(chat_id, message_id, user_id):
    """Guarda de qué usuario viene un mensaje reenviado, para poder responderle."""
    db = _db()
    db.execute(
        "INSERT OR REPLACE INTO pm_map (chat_id, message_id, user_id, created_at) "
        "VALUES (?, ?, ?, ?)",
        (chat_id, message_id, user_id, int(time.time())),
    )
    db.commit()


def find_pm(chat_id, message_id):
    row = (
        _db()
        .execute(
            "SELECT user_id FROM pm_map WHERE chat_id = ? AND message_id = ?",
            (chat_id, message_id),
        )
        .fetchone()
    )
    return row[0] if row else None

def set_banned(user_id, banned=True):
    db = _db()
    db.execute(
        "UPDATE users SET banned = ? WHERE user_id = ?", (1 if banned else 0, user_id)
    )
    db.commit()


def is_banned(user_id):
    row = (
        _db()
        .execute("SELECT banned FROM users WHERE user_id = ?", (user_id,))
        .fetchone()
    )
    return bool(row and row[0])