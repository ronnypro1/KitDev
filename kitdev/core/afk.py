# kitdev/core/afk.py

"""Estado del modo AFK (ausente), guardado en la base de datos.

Hay una sola fila mientras estás AFK: desde cuándo, la razón, la multimedia que se envía al responder
(foto, video, GIF, sticker o nota de video) y cuántas veces se respondió. Sin fila = no estás AFK.
"""

import sqlite3
import time

from kitdev.core import settings
from kitdev.core.users import DB_FILE

MIN_COOLDOWN = 10  # segundos: el valor más bajo que se puede elegir (y el de fábrica); no hay máximo

_conn = None
_state = None
_loaded = False


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS afk ("
            "id INTEGER PRIMARY KEY CHECK (id = 1), "
            "since INTEGER NOT NULL, "
            "reason TEXT NOT NULL DEFAULT '', "
            "kind TEXT, "
            "file_id TEXT, "
            "replies INTEGER NOT NULL DEFAULT 0)"
        )
        _conn.commit()
    return _conn


def cooldown():
    """Segundos mínimos entre respuestas a la misma persona y chat (ajustable en el asistente)."""
    try:
        return max(MIN_COOLDOWN, int(settings.get("afk_cooldown")))
    except (TypeError, ValueError):
        return MIN_COOLDOWN


def _row(row):
    return {"since": row[0], "reason": row[1], "kind": row[2], "file_id": row[3], "replies": row[4]}


def state():
    """El estado actual (dict) si estás AFK, o None. Se recuerda en memoria: se consulta en cada mensaje."""
    global _state, _loaded
    if not _loaded:
        row = _db().execute("SELECT since, reason, kind, file_id, replies FROM afk WHERE id = 1").fetchone()
        _state = _row(row) if row else None
        _loaded = True
    return _state


def start(reason="", kind=None, file_id=None):
    """Activa el modo AFK. Si ya lo estabas, cambia la razón y la multimedia pero conserva la hora de inicio."""
    global _state, _loaded
    current = state()
    since = current["since"] if current else int(time.time())
    replies = current["replies"] if current else 0
    db = _db()
    db.execute(
        "INSERT OR REPLACE INTO afk (id, since, reason, kind, file_id, replies) VALUES (1, ?, ?, ?, ?, ?)",
        (since, reason, kind, file_id, replies),
    )
    db.commit()
    _state = {"since": since, "reason": reason, "kind": kind, "file_id": file_id, "replies": replies}
    _loaded = True
    return _state


def stop():
    """Desactiva el modo AFK. Devuelve el estado que tenía, o None si no estabas AFK."""
    global _state, _loaded
    current = state()
    if current is None:
        return None
    db = _db()
    db.execute("DELETE FROM afk WHERE id = 1")
    db.commit()
    _state, _loaded = None, True
    return current


def bump():
    """Suma una respuesta enviada."""
    if state() is None:
        return
    db = _db()
    db.execute("UPDATE afk SET replies = replies + 1 WHERE id = 1")
    db.commit()
    _state["replies"] += 1
