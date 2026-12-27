# kitdev/core/contacts.py

"""Personas que te escriben al privado o inician el asistente.

Se guardan en la tabla contacts. Por defecto solo se registran identidad básica y contadores.
CONTACTS_PROFILE=full permite guardar los campos ampliados explícitos; off desactiva nuevas capturas.
Los registros históricos se conservan hasta que el propietario decida eliminarlos.
"""

import asyncio
import json
import logging
import time
from kitdev.core import store
from kitdev.config import CONTACTS_PROFILE

log = logging.getLogger("kitdev")

FULL_EVERY = 7 * 86400  # segundos entre actualizaciones del perfil completo
RETRY_EVERY = 3600  # segundos antes de reintentar si pedir el perfil completo falló

BASIC_FIELDS = ("first_name", "last_name", "username", "is_bot")
FULL_FIELDS = (*BASIC_FIELDS, "language_code", "is_premium", "dc_id", "phone_number", "bio", "birthday")

_lock = asyncio.Lock()  # evita que dos mensajes seguidos de una persona se pisen al sumar los contadores
_inflight = set()
MAX_PENDING = 16
_slots = asyncio.Semaphore(2)
_tasks = set()  # tareas en segundo plano: se guardan para que no las recoja el recolector de basura


def snapshot(obj):
    """Capture only named scalar profile fields, never arbitrary nested Telegram objects."""
    fields = FULL_FIELDS if CONTACTS_PROFILE == "full" else BASIC_FIELDS
    data = {}
    for name in fields:
        if not hasattr(obj, name):
            continue
        value = getattr(obj, name)
        if name == "birthday" and value is not None:
            if isinstance(value, dict):
                value = {key: value.get(key) for key in ("day", "month", "year")}
            else:
                value = {key: getattr(value, key, None) for key in ("day", "month", "year")}
            value = {key: item for key, item in value.items() if isinstance(item, int)}
        elif value is not None and not isinstance(value, (bool, int, float, str)):
            continue
        data[name] = value
    return data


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
    if CONTACTS_PROFILE == "off":
        return
    now = int(time.time())
    is_pm, is_start = source == "pm", source == "bot"
    async with _lock:
        old = await store.first("contacts", {"user_id": user.id}) or {}
        # Do not silently delete historical detailed profiles on upgrade.
        try:
            saved = json.loads(old["data"]) if old.get("data") else {}
        except (TypeError, ValueError):
            saved = {}
        data = saved if isinstance(saved, dict) else {}
        data.update(snapshot(user))
        if chat is not None and CONTACTS_PROFILE == "full":
            data.update(snapshot(chat))
        full = CONTACTS_PROFILE == "full"
        await store.put(
            "contacts",
            {
                "user_id": user.id,
                "first_name": data.get("first_name"),
                "last_name": data.get("last_name"),
                "username": data.get("username"),
                "language_code": (data.get("language_code")) if full else old.get("language_code"),
                "phone_number": (data.get("phone_number")) if full else old.get("phone_number"),
                "is_bot": 1 if data.get("is_bot") else 0,
                "is_premium": (1 if data.get("is_premium") else 0) if full else old.get("is_premium", 0),
                "dc_id": (data.get("dc_id")) if full else old.get("dc_id"),
                "bio": (data.get("bio")) if full else old.get("bio"),
                "birthday": (_birthday(data)) if full else old.get("birthday"),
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
    return (now - (row["full_at"] or 0) > FULL_EVERY
            and now - (row["full_try"] or 0) > RETRY_EVERY)


async def _mark(user_id, column):
    await store.update("contacts", {"user_id": user_id}, set={column: int(time.time())})


async def _fetch_full(client, user):
    try:
        async with _slots:
            await _mark(user.id, "full_try")
            chat = await asyncio.wait_for(client.get_chat(user.id), timeout=30)
            if chat is not None:
                await record(user, None, chat=chat)
                await _mark(user.id, "full_at")
    except Exception as e:
        log.debug("No pude pedir el perfil completo (%s)", type(e).__name__)


async def stop():
    tasks = tuple(_tasks)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


async def capture(client, user, source):
    """Guarda a la persona y, en segundo plano, pide su perfil completo si toca. Nunca lanza errores."""
    if CONTACTS_PROFILE == "off":
        return
    try:
        await record(user, source)
        if (CONTACTS_PROFILE == "full" and user.id not in _inflight
                and len(_tasks) < MAX_PENDING and await _needs_full(user.id)
                and user.id not in _inflight and len(_tasks) < MAX_PENDING):
            task = asyncio.create_task(_fetch_full(client, user))
            _inflight.add(user.id)
            _tasks.add(task)
            def done(finished):
                _tasks.discard(finished)
                _inflight.discard(user.id)
            task.add_done_callback(done)
    except Exception as e:
        log.warning("No pude guardar el contacto (%s)", type(e).__name__)
