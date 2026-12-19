# kitdev/core/sanctions.py

"""Avisos de sanciones: te banean, te expulsan, te silencian o te cambian los permisos en un grupo.

Telegram avisa a tu cuenta de los cambios que afectan a tu propia pertenencia a un chat. Aquí se
reconocen (`classify`), se explican con el grupo y quién fue (`format_notice`) y se mandan al grupo de
logs (`notify`). Solo se miran cambios sobre TU cuenta, nunca sobre otras personas.
"""

import asyncio
import html
import logging
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from pyrogram.enums import ChatMemberStatus as S
from pyrogram.enums import ChatType

from kitdev.core import tz
from kitdev.core.i18n import t
from kitdev.core.logs import send_log

log = logging.getLogger("kitdev")

CHAT_TYPES = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM, ChatType.CHANNEL)
ADMIN = (S.ADMINISTRATOR, S.OWNER)
PRESENT = (S.MEMBER, S.RESTRICTED, S.ADMINISTRATOR, S.OWNER)
FOREVER = timedelta(days=366)  # Telegram trata un ban o restricción de más de 366 días (o de 0) como «para siempre»
DEDUP_SECONDS = 60

# Permisos de miembro (ChatPermissions) y privilegios de admin (ChatPrivileges): atributo de Kurigram → clave del texto
PERMS = (
    ("can_send_messages", "messages"), ("can_send_photos", "photos"), ("can_send_videos", "videos"),
    ("can_send_audios", "audios"), ("can_send_documents", "documents"), ("can_send_voice_notes", "voice_notes"),
    ("can_send_video_notes", "video_notes"), ("can_send_polls", "polls"), ("can_send_other_messages", "other"),
    ("can_add_web_page_previews", "previews"), ("can_react_to_messages", "react"), ("can_change_info", "change_info"),
    ("can_invite_users", "invite_users"), ("can_pin_messages", "pin_messages"), ("can_manage_topics", "topics"),
)
PRIVS = (
    ("can_manage_chat", "manage_chat"), ("can_delete_messages", "delete_messages"), ("can_manage_video_chats", "manage_video_chats"),
    ("can_restrict_members", "restrict_members"), ("can_promote_members", "promote_members"), ("can_change_info", "change_info"),
    ("can_invite_users", "invite_users"), ("can_post_stories", "post_stories"), ("can_edit_stories", "edit_stories"),
    ("can_delete_stories", "delete_stories"), ("can_post_messages", "post_messages"), ("can_edit_messages", "edit_messages"),
    ("can_pin_messages", "pin_messages"), ("can_manage_topics", "topics"), ("is_anonymous", "anonymous"),
)

_seen = {}  # clave del aviso → cuándo se mandó (para no repetirlo si Telegram entrega el cambio dos veces)


def _flags(obj, table):
    """{clave: True/False} de lo que el objeto dice de forma explícita (None = sin información)."""
    out = {}
    for attr, key in table:
        value = getattr(obj, attr, None) if obj is not None else None
        if value is not None:
            out[key] = bool(value)
    return out


def _until(member):
    """datetime hasta el que dura una restricción, o None si es para siempre (o no consta)."""
    dt = getattr(member, "until_date", None)
    if not isinstance(dt, datetime):
        return None
    try:
        delta = dt - (datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now())
    except Exception:
        return None
    return None if delta > FOREVER else dt


def classify(update):
    """Qué le pasó a tu cuenta en el grupo, o None si no hay nada que avisar.

    Devuelve un dict con `kind` (ban, kick, unban, mute, restrict, restrict_changed, unrestrict, promote, demote,
    admin_changed), el grupo (`chat`), quien lo hizo (`actor`, o None si Telegram no lo dice) y los detalles.
    """
    old, new = update.old_chat_member, update.new_chat_member
    # En un grupo básico, cuando te sacan Telegram manda el estado anterior pero no el nuevo: eso es «ya no estás»
    subject = new if new is not None else old
    if subject is None or not getattr(getattr(subject, "user", None), "is_self", False):
        return None  # solo cambios sobre tu cuenta
    chat = update.chat
    if chat is None or getattr(chat, "type", None) not in CHAT_TYPES:
        return None
    so, sn = (old.status if old is not None else None), (new.status if new is not None else S.LEFT)
    if sn == S.BANNED or sn == S.RESTRICTED:
        actor = getattr(new, "restricted_by", None)
    elif sn in ADMIN:
        actor = getattr(new, "promoted_by", None)
    else:
        actor = None
    actor = actor or getattr(update, "from_user", None)
    if actor is not None and getattr(actor, "is_self", False):
        return None  # lo hiciste tú (salir del grupo, quitarte un permiso...)
    info = {"chat": chat, "actor": actor, "date": getattr(update, "date", None)}

    if sn == S.BANNED and so != S.BANNED:
        return {**info, "kind": "ban", "until": _until(new)}
    if sn == S.LEFT and so == S.BANNED:
        return {**info, "kind": "unban"}
    if sn == S.LEFT and so in PRESENT:
        return None if actor is None else {**info, "kind": "kick"}
    if sn == S.RESTRICTED:
        perms = _flags(getattr(new, "permissions", None), PERMS)
        if so != S.RESTRICTED:
            kind = "mute" if perms.get("messages") is False else "restrict"
            return {**info, "kind": kind, "until": _until(new), "denied": [k for k, v in perms.items() if not v]}
        before = _flags(getattr(old, "permissions", None), PERMS)
        if perms == before and _until(new) == _until(old):
            return None
        return {**info, "kind": "restrict_changed", "until": _until(new),
                "denied": [k for k, v in perms.items() if not v],
                "now_denied": [k for k in perms if not perms[k] and before.get(k, True)],
                "now_allowed": [k for k in perms if perms[k] and not before.get(k, True)]}
    if so == S.RESTRICTED and sn == S.MEMBER:
        return {**info, "kind": "unrestrict"}
    if sn in ADMIN and so not in ADMIN:
        privs = _flags(getattr(new, "privileges", None), PRIVS)
        return {**info, "kind": "promote", "granted": [k for k, v in privs.items() if v], "title": getattr(new, "custom_title", None)}
    if so in ADMIN and sn in (S.MEMBER, S.RESTRICTED):
        return {**info, "kind": "demote"}
    if so in ADMIN and sn in ADMIN:
        after = _flags(getattr(new, "privileges", None), PRIVS)
        before = _flags(getattr(old, "privileges", None), PRIVS)
        added = [k for k in after if after[k] and not before.get(k, False)]
        removed = [k for k in after if not after[k] and before.get(k, False)]
        title_old, title_new = getattr(old, "custom_title", None), getattr(new, "custom_title", None)
        if not added and not removed and title_old == title_new:
            return None
        return {**info, "kind": "admin_changed", "added": added, "removed": removed, "title": title_new if title_old != title_new else None}
    return None


# ---------- texto del aviso ----------


def _local(dt):
    """datetime → hora local de tus ajustes, como texto."""
    try:
        if dt is None:
            return tz.local_time()
        if dt.tzinfo is None:
            dt = dt.astimezone()  # naive: hora del sistema
        return dt.astimezone(ZoneInfo(tz.current())).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(dt)


def _person(user):
    if user is None:
        return html.escape(t("sanc.unknown"))
    name = html.escape(" ".join(p for p in (getattr(user, "first_name", None), getattr(user, "last_name", None)) if p) or str(user.id))[:80]
    username = getattr(user, "username", None)
    href = f"https://t.me/{username}" if username else f"tg://user?id={user.id}"
    extra = [f"@{html.escape(username)}"] if username else []
    extra.append(f"<code>{user.id}</code>")
    bot = " 🤖" if getattr(user, "is_bot", False) else ""
    return f'<a href="{href}">{name}</a>{bot} ({" · ".join(extra)})'


def _group(chat):
    title = html.escape(getattr(chat, "title", None) or str(chat.id))[:100]
    username = getattr(chat, "username", None)
    name = f'<a href="https://t.me/{username}">{title}</a>' if username else f"<b>{title}</b>"
    return f"{name} (<code>{chat.id}</code>)"


def _names(keys, prefix="sanc.perm."):
    return ", ".join(t(prefix + k) for k in keys)


def format_notice(info):
    """El aviso en HTML: qué pasó, en qué grupo, quién fue y los detalles."""
    kind = info["kind"]
    lines = [t(f"sanc.title.{kind}"), t("sanc.group", group=_group(info["chat"])), t("sanc.by", who=_person(info["actor"]))]
    if kind in ("ban", "mute", "restrict", "restrict_changed"):
        until = info.get("until")
        lines.append(t("sanc.until", when=_local(until)) if until else t("sanc.forever"))
    if kind in ("mute", "restrict", "restrict_changed") and info.get("denied"):
        lines.append(t("sanc.denied", items=_names(info["denied"])))
    if kind == "restrict_changed":
        if info["now_denied"]:
            lines.append(t("sanc.now_denied", items=_names(info["now_denied"])))
        if info["now_allowed"]:
            lines.append(t("sanc.now_allowed", items=_names(info["now_allowed"])))
    if kind == "promote":
        if info.get("granted"):
            lines.append(t("sanc.granted", items=_names(info["granted"])))
        if info.get("title"):
            lines.append(t("sanc.admin_title", title=html.escape(info["title"])))
    if kind == "admin_changed":
        if info["added"]:
            lines.append(t("sanc.added", items=_names(info["added"])))
        if info["removed"]:
            lines.append(t("sanc.removed", items=_names(info["removed"])))
        if info.get("title"):
            lines.append(t("sanc.admin_title", title=html.escape(info["title"])))
    lines.append(t("sanc.when", when=_local(info.get("date"))))
    return "\n".join(lines)


# ---------- aviso ----------

KICK_WINDOW = 5  # segundos: una expulsión llega como «ban» y enseguida «quitar el ban» (así «expulsa» Telegram)
_pending = {}  # (grupo, quien) → tarea del aviso de ban que espera por si resulta ser una expulsión


def _duplicate(info):
    now = time.time()
    for key, moment in list(_seen.items()):
        if now - moment > DEDUP_SECONDS:
            del _seen[key]
    key = (info["chat"].id, info["kind"], getattr(info["actor"], "id", None))
    if key in _seen:
        return True
    _seen[key] = now
    return False


def _key(info):
    return (info["chat"].id, getattr(info["actor"], "id", None))


async def _send(client, info):
    if _duplicate(info):
        return False
    await send_log(client, format_notice(info), html_text=True)
    return True


async def _after_window(client, info, key):
    await asyncio.sleep(KICK_WINDOW)
    _pending.pop(key, None)
    try:
        await _send(client, info)
    except Exception as e:  # esta tarea va por su cuenta: nadie más recogería el error
        log.warning("No pude avisar de una sanción: %s", e)


async def notify(client, update):
    """Manda al grupo de logs el aviso de un cambio sobre tu cuenta (si lo hay).

    Un ban «para siempre» espera unos segundos: si enseguida llega que se lo quitaron, quien lo hizo te
    expulsó (quitar y volver a dejar entrar), y se avisa de una sola vez como expulsión.
    """
    info = classify(update)
    if info is None:
        return False
    key = _key(info)
    if info["kind"] == "ban" and not info.get("until"):
        if key in _pending:
            return False
        _pending[key] = asyncio.ensure_future(_after_window(client, info, key))
        return True
    if info["kind"] == "unban":
        task = _pending.pop(key, None)
        if task is not None and not task.done():
            task.cancel()
            info = {**info, "kind": "kick"}
    return await _send(client, info)
