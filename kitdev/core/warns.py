# kitdev/core/warns.py

import time

from kitdev.core import store


async def count(chat_id, user_id):
    return await store.count("warns", {"chat_id": chat_id, "user_id": user_id})


async def add(chat_id, user_id, reason=""):
    """Agrega una advertencia y devuelve cuántas lleva."""
    await store.insert(
        "warns", {"chat_id": chat_id, "user_id": user_id, "reason": reason, "created_at": int(time.time())}
    )
    return await count(chat_id, user_id)


async def reasons(chat_id, user_id):
    """Motivos de las advertencias, de la más antigua a la más reciente."""
    rows = await store.find(
        "warns", {"chat_id": chat_id, "user_id": user_id}, order=[("id", "asc")], fields=["reason"]
    )
    return [row["reason"] for row in rows]


async def remove_last(chat_id, user_id):
    """Quita la última advertencia. Devuelve cuántas quedan, o None si no tenía."""
    row = await store.first(
        "warns", {"chat_id": chat_id, "user_id": user_id}, order=[("id", "desc")], fields=["id"]
    )
    if row is None:
        return None
    await store.delete("warns", {"id": row["id"]})
    return await count(chat_id, user_id)


async def reset(chat_id, user_id):
    """Borra todas las advertencias. Devuelve cuántas había."""
    return await store.delete("warns", {"chat_id": chat_id, "user_id": user_id})
