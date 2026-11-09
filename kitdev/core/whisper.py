# kitdev/core/whisper.py

"""Mensajes secretos (susurros) por modo inline: `@tu_bot @usuario mensaje`.

El texto se guarda aquí y solo se muestra, en una ventana emergente, a la persona indicada (y a ti).
"""

import hashlib
import re
import sqlite3
import time

from kitdev.core.users import DB_FILE

MAX_TEXT = 190  # las ventanas emergentes de Telegram admiten 200 caracteres
TTL = 7 * 86400  # los mensajes se borran solos a los 7 días
MAX_ROWS = 500  # tope de mensajes guardados (se descartan los más viejos)

_QUERY = re.compile(r"^(@[A-Za-z][A-Za-z0-9_]{3,}|\d{5,})\s+(.+)$", re.S)
_conn = None


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS whispers ("
            "token TEXT PRIMARY KEY, target TEXT NOT NULL, text TEXT NOT NULL, "
            "created_at INTEGER NOT NULL, read_at INTEGER)"
        )
        _conn.commit()
    return _conn


def parse(query):
    """'@usuario mensaje' o 'ID mensaje' -> (destino, texto). None si no tiene ese formato."""
    match = _QUERY.match((query or "").strip())
    if not match:
        return None
    target, text = match.group(1), match.group(2).strip()
    return (target.lower() if target.startswith("@") else target), text


def _purge(db):
    db.execute("DELETE FROM whispers WHERE created_at < ?", (int(time.time()) - TTL,))
    db.execute(
        "DELETE FROM whispers WHERE token NOT IN "
        "(SELECT token FROM whispers ORDER BY created_at DESC LIMIT ?)",
        (MAX_ROWS,),
    )


def create(target, text):
    """Guarda el mensaje y devuelve su código. Mismo destino y texto = mismo código."""
    token = hashlib.sha1(f"{target}\n{text}".encode()).hexdigest()[:12]
    db = _db()
    db.execute(
        "INSERT OR IGNORE INTO whispers (token, target, text, created_at) VALUES (?, ?, ?, ?)",
        (token, target, text, int(time.time())),
    )
    _purge(db)
    db.commit()
    return token


def get(token):
    """(destino, texto, leído_en) o None si no existe o ya venció."""
    row = _db().execute(
        "SELECT target, text, read_at, created_at FROM whispers WHERE token = ?", (token,)
    ).fetchone()
    if not row or row[3] < time.time() - TTL:
        return None
    return row[:3]


def delete(token):
    db = _db()
    db.execute("DELETE FROM whispers WHERE token = ?", (token,))
    db.commit()


def mark_read(token):
    """Marca como leído. Devuelve True solo la primera vez."""
    db = _db()
    changed = db.execute(
        "UPDATE whispers SET read_at = ? WHERE token = ? AND read_at IS NULL",
        (int(time.time()), token),
    ).rowcount
    db.commit()
    return changed > 0


def allowed(target, user):
    """¿Es `user` la persona a la que va dirigido el mensaje?"""
    if target.startswith("@"):
        return bool(user.username) and "@" + user.username.lower() == target
    return str(user.id) == target
