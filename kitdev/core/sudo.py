# kitdev/core/sudo.py

"""Sudo: personas que pueden usar tu userbot y tu asistente.

Hay dos niveles, guardados en la tabla `sudo` de data/kitdev.sqlite3:

- `sudo`: solo los comandos de la lista ALLOWED (consultas y moderación). Nunca los addons.
- `full` (fullsudo): todos los comandos, addons incluidos, y los ajustes del asistente.

Escriben los comandos con su propio prefijo (SUDO_PREFIX, por defecto "!"), distinto del tuyo. Solo tú
puedes añadir o quitar sudos (OWNER_ONLY). Se identifica a la persona por su ID, nunca por
su @usuario, que se puede cambiar. Un comando de sudo se ejecuta con tu cuenta, así que lleva tus
permisos de admin en cada grupo: por eso la lista ALLOWED es corta.
"""

import logging
import re
import sqlite3
import time
from pathlib import Path

from pyrogram import filters

from kitdev.config import SUDO_PREFIX
from kitdev.core import decorators

log = logging.getLogger("kitdev")

DB_FILE = Path("data/kitdev.sqlite3")
SUDO, FULL = "sudo", "full"

# Comandos que un sudo normal puede usar: consultas y moderación de grupos.
ALLOWED = frozenset(
    {
        "ping", "id", "info", "gifts", "help", "alive", "gbans", "warns",
        "toimg", "getsticker", "stickerinfo", "packinfo",
        "ban", "unban", "kick", "mute", "unmute", "warn", "unwarn", "resetwarns",
        "pin", "unpin", "del", "title",
    }
)  # fmt: skip

# Comandos que ni un fullsudo puede usar: así uno comprometido no crea más sudos ni te quita de en medio.
OWNER_ONLY = frozenset({"addsudo", "delsudo", "fullsudo"})

_conn = None
_cache = None  # {id: nivel}; la base solo la toca este proceso


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS sudo ("
            "user_id INTEGER PRIMARY KEY, level TEXT NOT NULL, "
            "name TEXT, username TEXT, added_at INTEGER NOT NULL)"
        )
        _conn.commit()
    return _conn


def _levels():
    global _cache
    if _cache is None:
        _cache = {row[0]: row[1] for row in _db().execute("SELECT user_id, level FROM sudo")}
    return _cache


def level(user_id):
    """Nivel de una persona: "sudo", "full" o None."""
    return _levels().get(user_id)


def is_full(user_id):
    return level(user_id) == FULL


def allowed(user_level, name):
    """¿Puede alguien de este nivel usar el comando `name`?"""
    if name in OWNER_ONLY or user_level not in (SUDO, FULL):
        return False
    return user_level == FULL or name in ALLOWED


def add(user_id, user_level, name=None, username=None):
    """Guarda o cambia el nivel. Devuelve el nivel anterior (o None si es nueva)."""
    previous = level(user_id)
    db = _db()
    db.execute(
        "INSERT INTO sudo (user_id, level, name, username, added_at) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET level=excluded.level, "
        "name=COALESCE(excluded.name, name), username=COALESCE(excluded.username, username)",
        (user_id, user_level, name, username, int(time.time())),
    )
    db.commit()
    _levels()[user_id] = user_level
    return previous


def remove(user_id):
    """Quita a alguien. Devuelve True si estaba."""
    db = _db()
    cursor = db.execute("DELETE FROM sudo WHERE user_id = ?", (user_id,))
    db.commit()
    _levels().pop(user_id, None)
    return cursor.rowcount > 0


def set_info(user_id, name, username):
    """Actualiza el nombre y el @usuario que se muestran en la lista."""
    db = _db()
    db.execute("UPDATE sudo SET name = ?, username = ? WHERE user_id = ?", (name, username, user_id))
    db.commit()


def rows():
    """[(id, nivel, nombre, @usuario, fecha)] por orden de alta."""
    return _db().execute("SELECT user_id, level, name, username, added_at FROM sudo ORDER BY added_at, user_id").fetchall()


def find_by_username(username):
    """ID de un sudo guardado con ese @usuario (para quitarlo aunque Telegram ya no lo resuelva)."""
    row = _db().execute("SELECT user_id FROM sudo WHERE lower(username) = lower(?)", (username.lstrip("@"),)).fetchone()
    return row[0] if row else None


# ---------- ejecución de comandos de sudo ----------


class SudoMessage:
    """Envuelve el mensaje de un sudo para reutilizar los comandos de tus plugins.

    Los plugins editan tu propio mensaje; el de otra persona no se puede editar, así que se responde
    (y las siguientes ediciones cambian esa respuesta). `sudo_level` dice quién lo usa.
    """

    def __init__(self, message, user_level):
        self.__dict__.update(_message=message, _reply=None, sudo_level=user_level)

    def __getattr__(self, name):
        return getattr(self.__dict__["_message"], name)

    async def edit_text(self, text, **kwargs):
        reply = self.__dict__["_reply"]
        if reply is None:
            self.__dict__["_reply"] = await self._message.reply_text(text, **kwargs)
        else:
            await reply.edit_text(text, **kwargs)
        return self.__dict__["_reply"]

    async def delete(self):
        """Borra tu respuesta y, solo en grupos y si puedes, el comando de la otra persona."""
        message = self.__dict__["_message"]
        targets = [self.__dict__["_reply"]]
        if message.chat and message.chat.type.value != "private":
            targets.append(message)
        for target in targets:
            if target is None:
                continue
            try:
                await target.delete()
            except Exception:
                pass


async def _is_sudo_command(_, __, message):
    user = message.from_user
    text = message.text or message.caption
    return bool(user and not user.is_bot and not message.outgoing and text and text.startswith(SUDO_PREFIX) and level(user.id))


def command_filter():
    return filters.create(_is_sudo_command)


async def _deny(message, name):
    from kitdev.core.i18n import t

    try:
        await message.reply_text(t("sudo.denied", command=f"{SUDO_PREFIX}{name}"))
    except Exception as e:
        log.debug("No pude avisar de un comando no permitido: %s", e)


async def on_message(client, message):
    """Ejecuta el comando de un sudo con tu cuenta. Corre antes que PM Permit, AFK y el resto."""
    match = re.match(rf"{re.escape(SUDO_PREFIX)}(\w+)", message.text or message.caption or "")
    if not match:
        return
    name = match.group(1).lower()
    func = decorators.FUNCS.get(name)
    if func is None:
        return  # no es un comando tuyo: que siga el flujo normal
    user_level = level(message.from_user.id)
    # Un sudo normal solo ejecuta plugins incluidos: un addon con el nombre de un comando permitido no cuenta
    from_plugin = getattr(func, "__module__", "").startswith("kitdev.plugins.")
    if not allowed(user_level, name) or (user_level != FULL and not from_plugin):
        await _deny(message, name)
        message.stop_propagation()
    if not await filters.command(name, prefixes=SUDO_PREFIX)(client, message):
        return  # p. ej. ".ban@otrobot": no es para este userbot
    await func(client, SudoMessage(message, user_level))  # la función ya trae su propio manejo de errores
    message.stop_propagation()
