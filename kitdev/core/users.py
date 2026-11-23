# kitdev/core/users.py

import time

from kitdev.core import store
from kitdev.core.store import DB_FILE  # noqa: F401  (se sigue pudiendo importar de aquí)

PM_KEEP_DAYS = 30


async def load():
    """Limpia el mapa de mensajes reenviados viejos (al arrancar)."""
    await store.delete("pm_map", {"created_at": ("<", int(time.time()) - PM_KEEP_DAYS * 86400)})


async def add(user):
    """Registra a un usuario que inició el bot. Devuelve True si es nuevo."""
    if getattr(user, "is_bot", False):
        return False
    is_new = await store.insert(
        "users",
        {"user_id": user.id, "first_name": user.first_name, "username": user.username, "joined_at": int(time.time())},
        ignore=True,
    )
    if not is_new:
        # Ya existía: actualiza sus datos y lo reactiva (volvió a iniciar el bot)
        await store.update(
            "users", {"user_id": user.id}, set={"first_name": user.first_name, "username": user.username, "blocked": 0}
        )
    return bool(is_new)


async def count(active_only=True):
    return await store.count("users", {"blocked": 0} if active_only else None)


async def iter_ids(batch=1000):
    """Devuelve los IDs activos por tandas, sin cargarlos todos en memoria."""
    last = 0
    while True:
        rows = await store.find(
            "users",
            {"blocked": 0, "user_id": (">", last)},
            order=[("user_id", "asc")],
            limit=batch,
            fields=["user_id"],
        )
        if not rows:
            return
        for row in rows:
            yield row["user_id"]
        last = rows[-1]["user_id"]


async def mark_blocked(user_id):
    await store.update("users", {"user_id": user_id}, set={"blocked": 1})


async def link_pm(chat_id, message_id, user_id):
    """Guarda de qué usuario viene un mensaje reenviado, para poder responderle."""
    await store.put(
        "pm_map", {"chat_id": chat_id, "message_id": message_id, "user_id": user_id, "created_at": int(time.time())}
    )


async def find_pm(chat_id, message_id):
    row = await store.first("pm_map", {"chat_id": chat_id, "message_id": message_id}, fields=["user_id"])
    return row["user_id"] if row else None


async def set_banned(user_id, banned=True):
    await store.update("users", {"user_id": user_id}, set={"banned": 1 if banned else 0})


async def is_banned(user_id):
    row = await store.first("users", {"user_id": user_id}, fields=["banned"])
    return bool(row and row["banned"])
