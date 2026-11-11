# kitdev/core/contacts.py

"""Personas que te escriben al privado o inician el asistente.

Se guardan en la tabla `contacts` de data/kitdev.sqlite3: unas columnas para buscar rápido (nombre,
usuario, idioma, bio...) y todo lo demás que Telegram deja ver en `data` (JSON). El perfil completo
(bio, cumpleaños, canal personal, negocio...) se pide aparte y no más de una vez por semana. Lo que
la persona oculta con su privacidad (teléfono, última conexión...) simplemente no llega.
"""

import asyncio
import json
import logging
import os
import sqlite3
import time
from datetime import date, datetime
from enum import Enum
from pathlib import Path

from pyrogram.types import Object

log = logging.getLogger("kitdev")

DB_FILE = Path("data/kitdev.sqlite3")
FULL_EVERY = 7 * 86400  # segundos entre actualizaciones del perfil completo
RETRY_EVERY = 3600  # segundos antes de reintentar si pedir el perfil completo falló
MAX_DEPTH = 6  # profundidad máxima al convertir objetos de Telegram a JSON

# No se guarda el contenido de mensajes ni historias (el perfil trae el mensaje fijado, por ejemplo)
SKIP = {"raw", "pinned_message", "personal_channel_message", "stories", "first_profile_audio"}

_conn = None
_tasks = set()  # tareas en segundo plano: se guardan para que no las recoja el recolector de basura


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS contacts ("
            "user_id INTEGER PRIMARY KEY, "
            "first_name TEXT, "
            "last_name TEXT, "
            "username TEXT, "
            "language_code TEXT, "
            "phone_number TEXT, "
            "is_bot INTEGER NOT NULL DEFAULT 0, "
            "is_premium INTEGER NOT NULL DEFAULT 0, "
            "dc_id INTEGER, "
            "bio TEXT, "
            "birthday TEXT, "
            "data TEXT NOT NULL DEFAULT '{}', "
            "first_seen INTEGER NOT NULL, "
            "updated_at INTEGER NOT NULL, "
            "full_at INTEGER, "
            "full_try INTEGER, "
            "pm_count INTEGER NOT NULL DEFAULT 0, "
            "pm_first INTEGER, "
            "pm_last INTEGER, "
            "start_count INTEGER NOT NULL DEFAULT 0, "
            "start_first INTEGER, "
            "start_last INTEGER)"
        )
        _conn.commit()
        try:
            os.chmod(DB_FILE, 0o600)
        except OSError:
            pass
    return _conn


# ---------- conversión a JSON ----------


def _plain(value, depth=0):
    """Convierte un objeto de Telegram (o parte de él) en algo que se pueda guardar como JSON."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Enum):
        return value.name.lower()
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return None
    if depth >= MAX_DEPTH:
        return None
    if isinstance(value, (list, tuple, set)):
        return [x for x in (_plain(v, depth + 1) for v in value) if x is not None]
    if isinstance(value, dict):
        return {str(k): v for k, v in ((k, _plain(v, depth + 1)) for k, v in value.items()) if v is not None}
    if isinstance(value, Object):
        out = {}
        for name, item in vars(value).items():
            if name.startswith("_") or name in SKIP:
                continue
            item = _plain(item, depth + 1)
            if item is not None and item != [] and item != {}:
                out[name] = item
        return out
    return str(value)


def snapshot(obj):
    """Todos los datos de un usuario o chat de Telegram, listos para guardar."""
    data = _plain(obj)
    return data if isinstance(data, dict) else {}


def _birthday(data):
    b = data.get("birthday")
    if not isinstance(b, dict) or not b.get("day") or not b.get("month"):
        return None
    return f"{b.get('year') or '----'}-{int(b['month']):02d}-{int(b['day']):02d}"


# ---------- guardado ----------


def record(user, source, chat=None):
    """Guarda o actualiza a una persona. `source`: "pm" (te escribió) o "bot" (inició el asistente).

    Con `chat` (el perfil completo) se añaden también la bio, el cumpleaños y demás.
    """
    now = int(time.time())
    db = _db()
    row = db.execute("SELECT data FROM contacts WHERE user_id = ?", (user.id,)).fetchone()
    data = json.loads(row[0]) if row else {}
    data.update(snapshot(user))
    if chat is not None:
        data.update(snapshot(chat))
    db.execute(
        "INSERT OR IGNORE INTO contacts (user_id, first_seen, updated_at) VALUES (?, ?, ?)",
        (user.id, now, now),
    )
    is_pm, is_start = source == "pm", source == "bot"
    db.execute(
        "UPDATE contacts SET first_name = ?, last_name = ?, username = ?, language_code = ?, "
        "phone_number = ?, is_bot = ?, is_premium = ?, dc_id = ?, bio = ?, birthday = ?, data = ?, "
        "updated_at = ?, "
        "pm_count = pm_count + ?, pm_first = COALESCE(pm_first, ?), pm_last = COALESCE(?, pm_last), "
        "start_count = start_count + ?, start_first = COALESCE(start_first, ?), "
        "start_last = COALESCE(?, start_last) "
        "WHERE user_id = ?",
        (
            data.get("first_name"),
            data.get("last_name"),
            data.get("username"),
            data.get("language_code"),
            data.get("phone_number"),
            1 if data.get("is_bot") else 0,
            1 if data.get("is_premium") else 0,
            data.get("dc_id"),
            data.get("bio"),
            _birthday(data),
            json.dumps(data, ensure_ascii=False),
            now,
            1 if is_pm else 0,
            now if is_pm else None,
            now if is_pm else None,
            1 if is_start else 0,
            now if is_start else None,
            now if is_start else None,
            user.id,
        ),
    )
    db.commit()


def get(user_id):
    """Fila de una persona como diccionario (con `data` ya convertido), o None."""
    db = _db()
    cursor = db.execute("SELECT * FROM contacts WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        return None
    result = dict(zip([c[0] for c in cursor.description], row))
    result["data"] = json.loads(result["data"] or "{}")
    return result


def count():
    return _db().execute("SELECT COUNT(*) FROM contacts").fetchone()[0]


def _needs_full(user_id):
    row = _db().execute("SELECT full_at, full_try FROM contacts WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        return False
    full_at, full_try = row
    now = time.time()
    if full_at:
        return now - full_at > FULL_EVERY
    return now - (full_try or 0) > RETRY_EVERY


def _mark(user_id, column):
    db = _db()
    db.execute(f"UPDATE contacts SET {column} = ? WHERE user_id = ?", (int(time.time()), user_id))
    db.commit()


async def _fetch_full(client, user):
    _mark(user.id, "full_try")  # antes de pedirlo: así no se repite en paralelo ni en bucle si falla
    try:
        chat = await client.get_chat(user.id)
    except Exception as e:
        log.debug("No pude pedir el perfil completo de %s: %s", user.id, e)
        return
    if chat is None:
        return
    record(user, None, chat=chat)
    _mark(user.id, "full_at")


async def capture(client, user, source):
    """Guarda a la persona y, en segundo plano, pide su perfil completo si toca. Nunca lanza errores."""
    try:
        record(user, source)
        if _needs_full(user.id):
            task = asyncio.create_task(_fetch_full(client, user))
            _tasks.add(task)
            task.add_done_callback(_tasks.discard)
    except Exception as e:
        log.warning("No pude guardar el contacto %s: %s", getattr(user, "id", "?"), e)
