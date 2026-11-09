# kitdev/core/snips.py

import json
import re
import sqlite3
import time

from kitdev.core.users import DB_FILE

NAME = re.compile(r"^[\w-]{1,32}$")

MAX_ALBUM = 10  # Telegram admite hasta 10 archivos por álbum
# Telegram no deja mezclar grupos en un álbum: fotos+videos juntos, documentos solos y audios solos
ALBUM_GROUPS = {"photo": "visual", "video": "visual", "document": "document", "audio": "audio"}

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
        if "items" not in {row[1] for row in _conn.execute("PRAGMA table_info(snips)")}:
            _conn.execute("ALTER TABLE snips ADD COLUMN items TEXT")  # álbumes: lista de archivos en JSON
        _conn.commit()
    return _conn


def clean_name(raw):
    """Nombre en minúsculas y sin el $ inicial; None si no es válido."""
    name = (raw or "").lstrip("$").lower()
    return name if NAME.match(name) else None


def save(name, kind, text="", file_id=None, items=None):
    """Guarda o reemplaza un snip. Devuelve True si es nuevo, False si lo actualizó.

    Un álbum es kind="album" con `items`: [{"kind": "photo", "file_id": "..."}, ...].
    """
    db = _db()
    existed = db.execute("SELECT 1 FROM snips WHERE name = ?", (name,)).fetchone() is not None
    db.execute(
        "INSERT OR REPLACE INTO snips (name, kind, text, file_id, items, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (name, kind, text, file_id, json.dumps(items) if items else None, int(time.time())),
    )
    db.commit()
    return not existed


def get(name):
    row = _db().execute(
        "SELECT kind, text, file_id, items FROM snips WHERE name = ?", (name,)
    ).fetchone()
    if not row:
        return None
    return {"kind": row[0], "text": row[1], "file_id": row[2], "items": json.loads(row[3]) if row[3] else []}


def compatible(items):
    """¿Pueden ir estos archivos juntos en un álbum de Telegram?"""
    groups = {ALBUM_GROUPS.get(item["kind"]) for item in items}
    return None not in groups and len(groups) <= 1


def add_items(name, new_items, caption=""):
    """Agrega archivos a un snip existente. Devuelve (estado, total de archivos).

    Estados: ok, missing (no existe), incompatible (tipos que no se pueden juntar) o too_many.
    Un snip de texto pasa a ser el pie de foto del álbum.
    """
    snip = get(name)
    if not snip:
        return "missing", 0
    if snip["kind"] == "album":
        current = snip["items"]
    elif snip["kind"] in ALBUM_GROUPS:
        current = [{"kind": snip["kind"], "file_id": snip["file_id"]}]
    elif snip["kind"] == "text":
        current = []
    else:
        return "incompatible", 0  # sticker, GIF, nota de voz...: no van en álbumes
    combined = current + list(new_items)
    if len(combined) > MAX_ALBUM:
        return "too_many", len(combined)
    if not compatible(combined):
        return "incompatible", len(combined)
    text = snip["text"] or caption or ""
    if len(combined) == 1:
        save(name, combined[0]["kind"], text, combined[0]["file_id"])
    else:
        save(name, "album", text, None, combined)
    return "ok", len(combined)


def delete(name):
    db = _db()
    removed = db.execute("DELETE FROM snips WHERE name = ?", (name,)).rowcount > 0
    db.commit()
    return removed


def all_snips():
    """Lista de (nombre, tipo, nº de archivos) ordenada por nombre."""
    rows = _db().execute("SELECT name, kind, items FROM snips ORDER BY name").fetchall()
    return [(name, kind, len(json.loads(items)) if items else 1) for name, kind, items in rows]
