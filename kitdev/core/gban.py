# kitdev/core/gban.py

"""Baneo global (gban).

Guarda la lista de usuarios baneados en todos los grupos donde eres admin con permiso para
banear, y mantiene el ban vigente: cada cierto tiempo revisa cada grupo y vuelve a banear a
quien le hayan quitado el ban a mano. Los plugins (plugins/gban.py) aplican el ban al instante
cuando alguien de la lista aparece (entra o escribe).
"""

import asyncio
import logging
import sqlite3
import time

from pyrogram import enums
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.errors import (
    ChatAdminRequired,
    PeerIdInvalid,
    RightForbidden,
    RPCError,
    UserAdminInvalid,
    UserCreator,
)

from kitdev.core.errors import report, retry_flood
from kitdev.core.users import DB_FILE

log = logging.getLogger("kitdev")

GROUPS = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM)
INTERVAL = 30 * 60  # cada cuánto se revisan todos los grupos
FIRST_DELAY = 60  # espera tras arrancar antes de la primera revisión
GROUPS_TTL = 30 * 60  # cuánto se recuerda en qué grupos eres admin
PAUSE = 0.5  # segundos entre acciones, para no saturar a Telegram

_conn = None
_ids = None
_groups = []  # [(chat_id, título)] donde puedes banear
_groups_at = 0.0
_task = None
_lock = None


# ---------- lista (SQLite) ----------


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS gbans ("
            "user_id INTEGER PRIMARY KEY, "
            "name TEXT NOT NULL DEFAULT '', "
            "reason TEXT NOT NULL DEFAULT '', "
            "created_at INTEGER NOT NULL)"
        )
        _conn.commit()
    return _conn


def ids():
    """IDs de todos los usuarios en la lista (en memoria, para comprobarlos al instante)."""
    global _ids
    if _ids is None:
        _ids = {row[0] for row in _db().execute("SELECT user_id FROM gbans")}
    return _ids


def is_gbanned(user_id):
    return user_id in ids()


def add(user_id, name="", reason=""):
    """Agrega o actualiza a un usuario. Devuelve True si ya estaba en la lista."""
    db = _db()
    existed = is_gbanned(user_id)
    db.execute(
        "INSERT INTO gbans (user_id, name, reason, created_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET name = excluded.name, reason = excluded.reason",
        (user_id, name, reason, int(time.time())),
    )
    db.commit()
    ids().add(user_id)
    return existed


def remove(user_id):
    """Quita a un usuario de la lista. Devuelve True si estaba."""
    db = _db()
    removed = db.execute("DELETE FROM gbans WHERE user_id = ?", (user_id,)).rowcount
    db.commit()
    ids().discard(user_id)
    return removed > 0


def get(user_id):
    """(nombre, motivo) de alguien de la lista, o None."""
    row = _db().execute("SELECT name, reason FROM gbans WHERE user_id = ?", (user_id,)).fetchone()
    return row


def all_rows():
    """[(user_id, nombre, motivo, fecha)] del más reciente al más antiguo."""
    return _db().execute(
        "SELECT user_id, name, reason, created_at FROM gbans ORDER BY created_at DESC"
    ).fetchall()


# ---------- grupos y baneos ----------


async def admin_groups(client, force=False):
    """Grupos donde eres dueño o admin con permiso para banear: [(chat_id, título)]."""
    global _groups, _groups_at
    if not force and _groups_at and time.time() - _groups_at < GROUPS_TTL:
        return _groups
    found = []
    async for dialog in client.get_dialogs():
        chat = dialog.chat
        if chat.type not in GROUPS:
            continue
        try:
            me = await retry_flood(client.get_chat_member, chat.id, "me")
        except RPCError:
            continue
        rights = getattr(me, "privileges", None)
        if me.status == ChatMemberStatus.OWNER or (
            me.status == ChatMemberStatus.ADMINISTRATOR and rights and rights.can_restrict_members
        ):
            found.append((chat.id, chat.title or str(chat.id)))
        await asyncio.sleep(0.2)
    _groups, _groups_at = found, time.time()
    return found


def known_group(chat_id):
    """False solo si ya se sabe que ahí no puedes banear (así no se intenta en vano)."""
    if not _groups_at:
        return True
    return any(chat_id == cid for cid, _ in _groups)


async def ban_in(client, chat_id, user_id):
    """Banea en un grupo. Devuelve "ok", "admin" (la persona es admin), "noperm" o "fail"."""
    try:
        await retry_flood(client.ban_chat_member, chat_id, user_id)
        return "ok"
    except (UserAdminInvalid, UserCreator):
        return "admin"
    except (ChatAdminRequired, RightForbidden):
        return "noperm"
    except (PeerIdInvalid, KeyError, ValueError):
        # Telegram aún no conoce a esa persona en esta sesión: se le pide que la vea y se reintenta
        try:
            await client.get_users(user_id)
            await retry_flood(client.ban_chat_member, chat_id, user_id)
            return "ok"
        except (UserAdminInvalid, UserCreator):
            return "admin"
        except (ChatAdminRequired, RightForbidden):
            return "noperm"
        except Exception as e:
            log.warning("gban: no pude banear a %s en %s: %s", user_id, chat_id, e)
            return "fail"
    except RPCError as e:
        log.warning("gban: no pude banear a %s en %s: %s", user_id, chat_id, e)
        return "fail"


async def unban_in(client, chat_id, user_id):
    try:
        await retry_flood(client.unban_chat_member, chat_id, user_id)
        return True
    except (RPCError, KeyError, ValueError):
        return False


# ---------- verificación en segundo plano ----------


async def sweep(client):
    """Revisa todos los grupos y vuelve a banear a quien siga en la lista pero ya no esté baneado.

    Devuelve (grupos revisados, [(título, user_id)] de los bans reaplicados).
    """
    global _lock
    if _lock is None:
        _lock = asyncio.Lock()
    async with _lock:
        listed = set(ids())
        if not listed:
            return 0, []
        groups = await admin_groups(client, force=True)
        fixed = []
        for chat_id, title in groups:
            banned = set()
            try:
                async for member in client.get_chat_members(
                    chat_id, filter=enums.ChatMembersFilter.BANNED
                ):
                    if member.user:
                        banned.add(member.user.id)
            except RPCError:
                continue  # ya no eres admin ahí
            for user_id in listed - banned:
                if await ban_in(client, chat_id, user_id) == "ok":
                    fixed.append((title, user_id))
                await asyncio.sleep(PAUSE)
            await asyncio.sleep(PAUSE)
        return len(groups), fixed


async def _loop(client):
    await asyncio.sleep(FIRST_DELAY)
    while True:
        try:
            checked, fixed = await sweep(client)
            if fixed:
                from kitdev.core.i18n import t
                from kitdev.core.logs import send_log

                users = len({user_id for _, user_id in fixed})
                await send_log(client, t("gban.log_fixed", count=len(fixed), users=users, groups=checked))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            report(e, "verificación de gban", notify=False)
        await asyncio.sleep(INTERVAL)


def start_auto(client):
    global _task
    if _task is None or _task.done():
        _task = asyncio.create_task(_loop(client))
    return _task


def stop_auto():
    if _task is not None and not _task.done():
        _task.cancel()
