# kitdev/core/contacts.py

"""Personas que te escriben al privado o inician el asistente.

Se guardan en la tabla `contacts` de la base de datos: unas columnas para buscar rápido (nombre,
usuario, idioma, bio...) y todo lo demás que Telegram deja ver en `data` (JSON). El perfil completo
(bio, cumpleaños, canal personal, negocio...) se pide aparte y no más de una vez por semana. Lo que
la persona oculta con su privacidad (teléfono, última conexión...) simplemente no llega.
"""

import asyncio
import json
import logging
import time
from datetime import date, datetime
from enum import Enum

from pyrogram.types import Object

from kitdev.core import store

log = logging.getLogger("kitdev")

FULL_EVERY = 7 * 86400  # segundos entre actualizaciones del perfil completo
RETRY_EVERY = 3600  # segundos antes de reintentar si pedir el perfil completo falló
MAX_DEPTH = 6  # profundidad máxima al convertir objetos de Telegram a JSON

# No se guarda el contenido de mensajes ni historias (el perfil trae el mensaje fijado, por ejemplo)
SKIP = {"raw", "pinned_message", "personal_channel_message", "stories", "first_profile_audio"}

_lock = asyncio.Lock()  # evita que dos mensajes seguidos de una persona se pisen al sumar los contadores
_tasks = set()  # tareas en segundo plano: se guardan para que no las recoja el recolector de basura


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


async def record(user, source, chat=None):
    """Guarda o actualiza a una persona. `source`: "pm" (te escribió) o "bot" (inició el asistente).

    Con `chat` (el perfil completo) se añaden también la bio, el cumpleaños y demás.
    """
    now = int(time.time())
    is_pm, is_start = source == "pm", source == "bot"
    async with _lock:
        old = await store.first("contacts", {"user_id": user.id}) or {}
        data = json.loads(old["data"]) if old.get("data") else {}
        data.update(snapshot(user))
        if chat is not None:
            data.update(snapshot(chat))
        await store.put(
            "contacts",
            {
                "user_id": user.id,
                "first_name": data.get("first_name"),
                "last_name": data.get("last_name"),
                "username": data.get("username"),
                "language_code": data.get("language_code"),
                "phone_number": data.get("phone_number"),
                "is_bot": 1 if data.get("is_bot") else 0,
                "is_premium": 1 if data.get("is_premium") else 0,
                "dc_id": data.get("dc_id"),
                "bio": data.get("bio"),
                "birthday": _birthday(data),
                "data": json.dumps(data, ensure_ascii=False),
                "first_seen": old.get("first_seen") or now,
                "updated_at": now,
                "full_at": old.get("full_at"),
                "full_try": old.get("full_try"),
                "pm_count": (old.get("pm_count") or 0) + (1 if is_pm else 0),
                "pm_first": old["pm_first"] if old.get("pm_first") is not None else (now if is_pm else None),
                "pm_last": now if is_pm else old.get("pm_last"),
                "start_count": (old.get("start_count") or 0) + (1 if is_start else 0),
                "start_first": old["start_first"] if old.get("start_first") is not None else (now if is_start else None),
                "start_last": now if is_start else old.get("start_last"),
            },
        )


async def get(user_id):
    """Fila de una persona como diccionario (con `data` ya convertido), o None."""
    row = await store.first("contacts", {"user_id": user_id})
    if not row:
        return None
    row["data"] = json.loads(row["data"] or "{}")
    return row


async def count():
    return await store.count("contacts")


async def _needs_full(user_id):
    row = await store.first("contacts", {"user_id": user_id}, fields=["full_at", "full_try"])
    if not row:
        return False
    now = time.time()
    if row["full_at"]:
        return now - row["full_at"] > FULL_EVERY
    return now - (row["full_try"] or 0) > RETRY_EVERY


async def _mark(user_id, column):
    await store.update("contacts", {"user_id": user_id}, set={column: int(time.time())})


async def _fetch_full(client, user):
    await _mark(user.id, "full_try")  # antes de pedirlo: así no se repite en paralelo ni en bucle si falla
    try:
        chat = await client.get_chat(user.id)
    except Exception as e:
        log.debug("No pude pedir el perfil completo de %s: %s", user.id, e)
        return
    if chat is None:
        return
    await record(user, None, chat=chat)
    await _mark(user.id, "full_at")


async def capture(client, user, source):
    """Guarda a la persona y, en segundo plano, pide su perfil completo si toca. Nunca lanza errores."""
    try:
        await record(user, source)
        if await _needs_full(user.id):
            task = asyncio.create_task(_fetch_full(client, user))
            _tasks.add(task)
            task.add_done_callback(_tasks.discard)
    except Exception as e:
        log.warning("No pude guardar el contacto %s: %s", getattr(user, "id", "?"), e)
