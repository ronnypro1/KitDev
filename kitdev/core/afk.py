# kitdev/core/afk.py

"""Estado del modo AFK (ausente), guardado en la base de datos.

Hay una sola fila mientras estás AFK: desde cuándo, la razón, la multimedia que se envía al responder
(foto, video, GIF, sticker o nota de video) y cuántas veces se respondió. Sin fila = no estás AFK.
"""

import time

from kitdev.core import settings, store

MIN_COOLDOWN = 10  # segundos: el valor más bajo que se puede elegir (y el de fábrica); no hay máximo

_state = None
_loaded = False


def cooldown():
    """Segundos mínimos entre respuestas a la misma persona y chat (ajustable en el asistente)."""
    try:
        return max(MIN_COOLDOWN, int(settings.get("afk_cooldown")))
    except (TypeError, ValueError):
        return MIN_COOLDOWN


async def load():
    """Lee el estado de la base (al arrancar). Después se consulta de memoria, sin esperar."""
    global _state, _loaded
    row = await store.first("afk", {"id": 1}, fields=["since", "reason", "kind", "file_id", "replies"])
    _state = dict(row) if row else None
    _loaded = True
    return _state


def state():
    """El estado actual (dict) si estás AFK, o None. Está en memoria: se consulta en cada mensaje."""
    return _state


async def start(reason="", kind=None, file_id=None):
    """Activa el modo AFK. Si ya lo estabas, cambia la razón y la multimedia pero conserva la hora de inicio."""
    global _state, _loaded
    current = state()
    since = current["since"] if current else int(time.time())
    replies = current["replies"] if current else 0
    await store.put("afk", {"id": 1, "since": since, "reason": reason, "kind": kind, "file_id": file_id, "replies": replies})
    _state = {"since": since, "reason": reason, "kind": kind, "file_id": file_id, "replies": replies}
    _loaded = True
    return _state


async def stop():
    """Desactiva el modo AFK. Devuelve el estado que tenía, o None si no estabas AFK."""
    global _state, _loaded
    current = state()
    if current is None:
        return None
    await store.delete("afk", {"id": 1})
    _state, _loaded = None, True
    return current


async def bump():
    """Suma una respuesta enviada."""
    if state() is None:
        return
    await store.update("afk", {"id": 1}, inc={"replies": 1})
    _state["replies"] += 1
