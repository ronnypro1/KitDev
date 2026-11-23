# kitdev/core/whisper.py

"""Mensajes secretos (susurros) por modo inline: `@tu_bot @usuario mensaje`.

El texto se guarda aquí y solo se muestra, en una ventana emergente, a la persona indicada (y a ti).
"""

import hashlib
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


async def _purge():
    await store.delete("whispers", {"created_at": ("<", int(time.time()) - TTL)})
    extra = await store.find("whispers", order=[("created_at", "desc")], offset=MAX_ROWS, fields=["token"])
    if extra:
        await store.delete("whispers", {"token": ("in", [row["token"] for row in extra])})


async def create(target, text):
    """Guarda el mensaje y devuelve su código. Mismo destino y texto = mismo código."""
    token = hashlib.sha1(f"{target}\n{text}".encode()).hexdigest()[:12]
    await store.insert(
        "whispers", {"token": token, "target": target, "text": text, "created_at": int(time.time())}, ignore=True
    )
    await _purge()
    return token


async def get(token):
    """(destino, texto, leído_en) o None si no existe o ya venció."""
    row = await store.first("whispers", {"token": token})
    if not row or row["created_at"] < time.time() - TTL:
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
    if target.startswith("@"):
        return bool(user.username) and "@" + user.username.lower() == target
    return str(user.id) == target
