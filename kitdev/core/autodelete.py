# kitdev/core/autodelete.py

"""Autoborrado: la respuesta de un comando tuyo se borra sola a los 2 o 5 segundos (se elige en los ajustes del asistente).

Se borra el mensaje del comando una vez que terminó bien (en tu cuenta es el mismo que editas con el resultado; con
sudo, tu respuesta y, en grupos y si puedes, el comando del sudo). No se borra:

- lo que falla (para que alcances a leer el error),
- los comandos que muestran información o contenido que quieres conservar (KEEP),
- los comandos de los addons, salvo que su autor lo pida con `@cmd("nombre", "descripción", keep=False)`.

Solo cuenta lo que entra por tus comandos o por sudo (`entry`): el bot asistente y otros usos internos no borran nada.
"""

import asyncio
import contextvars
import functools
import logging

from kitdev.core import settings

log = logging.getLogger("kitdev")

KEY = "autodelete"
OPTIONS = (2, 5)  # segundos entre los que se elige

# Comandos que muestran información o contenido: su respuesta es lo que quieres ver o enviar, así que no se borra
KEEP = frozenset(
    {
        "alive", "help", "info", "id", "gifts", "dev", "getdb", "listdb",
        "snip", "snips", "gbans", "warns", "approved", "aprobados", "listsudo", "addons", "install",
        "mypacks", "packinfo", "stickerinfo", "getsticker", "kang", "tiny", "tosticker", "toimg",
    }
)  # fmt: skip

_ENTRY = contextvars.ContextVar("kitdev_autodelete_entry", default=False)
_tasks = set()


def seconds():
    """0 = apagado; 2 o 5 = segundos que tarda en borrarse la respuesta."""
    value = settings.get(KEY)
    return value if value in OPTIONS else 0


def set_seconds(value):
    settings.put(KEY, value if value in OPTIONS else 0)


def keeps(name, kind, keep=None):
    """¿Este comando conserva su respuesta? `keep` lo fija el autor (True/False); si no, mandan KEEP y el tipo."""
    if keep is not None:
        return bool(keep)
    return kind == "addon" or name in KEEP


def entry(func):
    """Marca que el comando entra por tus comandos o por sudo: solo entonces `done` puede programar el borrado."""

    @functools.wraps(func)
    async def run(client, message):
        token = _ENTRY.set(True)
        try:
            return await func(client, message)
        finally:
            _ENTRY.reset(token)

    return run


def done(keep, message):
    """El comando terminó bien: si toca, programa el borrado de su respuesta."""
    delay = seconds()
    if keep or not delay or not _ENTRY.get():
        return
    task = asyncio.create_task(_delete_later(message, delay))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _delete_later(message, delay):
    await asyncio.sleep(delay)
    try:
        await message.delete()
    except Exception as e:  # ya no existe, no hay permiso... no es importante
        log.debug("Autoborrado: no se pudo borrar la respuesta: %s", e)
