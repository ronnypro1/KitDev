# kitdev/core/gban.py

"""Baneo global (gban).

Guarda la lista de usuarios baneados en todos los grupos donde eres admin con permiso para
banear, y mantiene el ban vigente: cada cierto tiempo revisa cada grupo y vuelve a banear a
quien le hayan quitado el ban a mano. Los plugins (plugins/gban.py) aplican el ban al instante
cuando alguien de la lista aparece (entra o escribe).
"""

import asyncio
import logging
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

from kitdev.core import store
from kitdev.core.errors import report, retry_flood

log = logging.getLogger("kitdev")

GROUPS = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM)
INTERVAL = 30 * 60  # cada cuánto se revisan todos los grupos
FIRST_DELAY = 60  # espera tras arrancar antes de la primera revisión
GROUPS_TTL = 30 * 60  # cuánto se recuerda en qué grupos eres admin
PAUSE = 0.5  # segundos entre acciones, para no saturar a Telegram

_rows = {}  # user_id -> (nombre, motivo, fecha): la lista, en memoria
_ids = set()
_loaded = False
_groups = []  # [(chat_id, título)] donde puedes banear
_groups_at = 0.0
_task = None
_lock = None


# ---------- lista (base de datos; se lee al arrancar y se consulta de memoria) ----------


async def load():
    """Lee la lista de la base (al arrancar). Después se consulta de memoria, al instante."""
    global _rows, _ids, _loaded
    rows = await store.find("gbans")
    _rows = {r["user_id"]: (r["name"], r["reason"], r["created_at"]) for r in rows}
    _ids = set(_rows)
    _loaded = True


def ids():
    """IDs de todos los usuarios en la lista (en memoria, para comprobarlos al instante)."""
    return _ids


def is_gbanned(user_id):
    return user_id in _ids


async def add(user_id, name="", reason=""):
    """Agrega o actualiza a un usuario. Devuelve True si ya estaba en la lista."""
    existed = is_gbanned(user_id)
    now = int(time.time())
    await store.upsert(
        "gbans", {"user_id": user_id, "name": name, "reason": reason, "created_at": now}, update=["name", "reason"]
    )
    _rows[user_id] = (name, reason, _rows[user_id][2] if existed else now)
    _ids.add(user_id)
    return existed


async def remove(user_id):
    """Quita a un usuario de la lista. Devuelve True si estaba."""
    removed = await store.delete("gbans", {"user_id": user_id})
    _rows.pop(user_id, None)
    _ids.discard(user_id)
    return removed > 0


def get(user_id):
    """(nombre, motivo) de alguien de la lista, o None."""
    row = _rows.get(user_id)
    return (row[0], row[1]) if row else None


def all_rows():
    """[(user_id, nombre, motivo, fecha)] del más reciente al más antiguo."""
    rows = [(uid, name, reason, created) for uid, (name, reason, created) in _rows.items()]
    return sorted(rows, key=lambda row: row[3], reverse=True)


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


def _participant_unavailable(error):
    return (getattr(error, "ID", "") in {"PARTICIPANT_ID_INVALID", "PEER_ID_INVALID"}
            or type(error).__name__ in {"ParticipantIdInvalid", "PeerIdInvalid"}
            or isinstance(error, (PeerIdInvalid, KeyError, ValueError)))


async def ban_in(client, chat_id, user_id):
    """Banea en un grupo; unavailable no significa que el usuario esté baneado."""
    for attempt in range(2):
        try:
            if attempt:
                await retry_flood(client.get_users, user_id)
            await retry_flood(client.ban_chat_member, chat_id, user_id)
            return "ok"
        except (UserAdminInvalid, UserCreator):
            return "admin"
        except (ChatAdminRequired, RightForbidden):
            return "noperm"
        except (RPCError, KeyError, ValueError) as error:
            if _participant_unavailable(error):
                if not attempt:
                    continue
                # Remains on the persistent global list; an incoming message/join
                # can resolve the peer later. No misleading warning or success.
                log.debug("gban: participante no disponible en este grupo; se conserva el gban.")
                return "unavailable"
            log.warning("gban: no se pudo aplicar el baneo (%s)", getattr(error, "ID", None) or type(error).__name__)
            return "fail"
        except (OSError, asyncio.TimeoutError) as error:
            log.warning("gban: no se pudo contactar con Telegram (%s)", type(error).__name__)
            return "fail"
    return "unavailable"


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
