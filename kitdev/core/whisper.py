# kitdev/core/whisper.py

"""Mensajes secretos (susurros) por modo inline: `@tu_bot @usuario mensaje`.

El texto se guarda aquí y solo se muestra, en una ventana emergente, a la persona indicada (y a ti).
"""

import asyncio
import logging
import secrets
import re
import time

from kitdev.core import store

MAX_TEXT = 190  # las ventanas emergentes de Telegram admiten 200 caracteres
TTL = 7 * 86400  # los mensajes se borran solos a los 7 días
MAX_ROWS = 500  # tope de mensajes guardados (se descartan los más viejos)

_QUERY = re.compile(r"^(@[A-Za-z][A-Za-z0-9_]{3,}|\d{5,})\s+(.+)$", re.S)


def parse(query):
    """'@usuario mensaje' o 'ID mensaje' -> (destino, texto). None si no tiene ese formato."""
    match = _QUERY.match((query or "").strip())
    if not match:
        return None
    target, text = match.group(1), match.group(2).strip()
    return (target.lower() if target.startswith("@") else target), text


async def purge():
    await store.delete("whispers", {"created_at": ("<=", int(time.time()) - TTL)})
    extra = await store.find("whispers", order=[("created_at", "desc")], offset=MAX_ROWS, fields=["token"])
    if extra:
        await store.delete("whispers", {"token": ("in", [row["token"] for row in extra])})


async def create(target, text):
    """Store only an immutable Telegram user ID, with an unpredictable callback token."""
    if not isinstance(target, str) or not re.fullmatch(r"[1-9][0-9]{0,18}", target) or int(target) >= 2**63:
        raise ValueError("Invalid recipient ID")
    if not text or len(text) > MAX_TEXT:
        raise ValueError("Invalid whisper length")
    for _ in range(3):
        token = secrets.token_urlsafe(18)
        if await store.insert(
            "whispers", {"token": token, "target": target, "text": text, "created_at": int(time.time())}, ignore=True
        ):
            await purge()
            return token
    raise RuntimeError("Could not allocate a whisper token")


async def resolve(client, target):
    """Resolve usernames at creation, never again when a recipient reads."""
    try:
        if target.startswith("@"):
            user = await client.get_users(target)
            if not user or getattr(user, "is_deleted", False) or (getattr(user, "username", None) or "").lower() != target[1:].lower():
                return None
            target = str(user.id)
        if re.fullmatch(r"[1-9][0-9]{0,18}", target) and int(target) < 2**63:
            return target
    except Exception:
        # Do not report the query or its contents.
        pass
    return None


async def purge_loop():
    """Delete expired live records even when no new whispers are created."""
    while True:
        try:
            await purge()
        except Exception as exc:
            logging.getLogger("kitdev").warning("Whisper cleanup failed: %s", type(exc).__name__)
        await asyncio.sleep(900)


async def get(token):
    """(destino, texto, leído_en) o None si no existe o ya venció."""
    row = await store.first("whispers", {"token": token})
    if not row:
        return None
    if row["created_at"] <= time.time() - TTL:
        await delete(token)
        return None
    return row["target"], row["text"], row["read_at"]


async def delete(token):
    await store.delete("whispers", {"token": token})


async def mark_read(token):
    """Marca como leído. Devuelve True solo la primera vez."""
    changed = await store.update("whispers", {"token": token, "read_at": None}, set={"read_at": int(time.time())})
    return changed > 0


def allowed(target, user):
    """¿Es `user` la persona a la que va dirigido el mensaje?"""
    # Legacy usernames cannot establish identity; only the owner may read/delete them.
    return bool(user and re.fullmatch(r"[1-9][0-9]{0,18}", target) and str(user.id) == target)
