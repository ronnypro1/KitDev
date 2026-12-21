# kitdev/core/sanctions.py

"""Avisos de sanciones: te banean, te expulsan, te silencian o te cambian los permisos en un grupo.

Telegram avisa a tu cuenta de los cambios que afectan a tu propia pertenencia a un chat. Aquí se
reconocen (`classify`), se explican con el grupo y quién fue (`format_notice`) y se mandan al grupo de
logs (`notify`). Solo se miran cambios sobre TU cuenta, nunca sobre otras personas.
"""

import asyncio
import html
import logging
import os
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from pyrogram import raw, utils
from pyrogram.enums import ChatMemberStatus as S
from pyrogram.enums import ChatType
from pyrogram.types import Chat, ChatMember, ChatMemberUpdated

from kitdev.core import tz
from kitdev.core.i18n import t
from kitdev.core.logs import send_log

log = logging.getLogger("kitdev")

CHAT_TYPES = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM, ChatType.CHANNEL)
ADMIN = (S.ADMINISTRATOR, S.OWNER)
PRESENT = (S.MEMBER, S.RESTRICTED, S.ADMINISTRATOR, S.OWNER)
FOREVER = timedelta(days=366)  # Telegram trata un ban o restricción de más de 366 días (o de 0) como «para siempre»
DEDUP_SECONDS = 60
DEBUG = bool(os.environ.get("KITDEV_SANC_DEBUG"))  # con KITDEV_SANC_DEBUG=1 en el .env, la consola cuenta qué ve esta función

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
    name = html.escape((" ".join(p for p in (getattr(user, "first_name", None), getattr(user, "last_name", None)) if p) or str(user.id))[:80])
    username = getattr(user, "username", None)
    href = f"https://t.me/{username}" if username else f"tg://user?id={user.id}"
    extra = [f"@{html.escape(username)}"] if username else []
    extra.append(f"<code>{user.id}</code>")
    bot = " 🤖" if getattr(user, "is_bot", False) else ""
    return f'<a href="{href}">{name}</a>{bot} ({" · ".join(extra)})'


def _group(chat):
    title = html.escape((getattr(chat, "title", None) or str(chat.id))[:100])
    username = getattr(chat, "username", None)
    name = f'<a href="https://t.me/{username}">{title}</a>' if username else f"<b>{title}</b>"
    return f"{name} (<code>{chat.id}</code>)"


# Agrupa solo permisos que realmente estén presentes: las restricciones parciales
# conservan el nombre de cada permiso, sin inferir otros que Telegram no informó.
MEDIA = ("photos", "videos", "audios", "documents", "voice_notes", "video_notes")


def _permission_names(keys):
    keys = list(dict.fromkeys(keys))
    if all(k in keys for k in MEDIA):
        keys = [k for k in keys if k not in MEDIA]
        keys.insert(1 if keys and keys[0] == "messages" else 0, "media")
    return [t("sanc.short." + k) for k in keys]


def _permission_table(sections):
    """Bordes monoespaciados compatibles con HTML de Telegram; sin repetir permisos."""
    blocks = []
    for label, keys in sections:
        if not keys:
            continue
        rows = [t("sanc.table." + label)]
        line = ""
        for name in _permission_names(keys):
            if line and len(line) + len(name) + 2 > 28:
                rows.append(line)
                line = name
            else:
                line = f"{line}, {name}" if line else name
        if line:
            rows.append(line)
        blocks.append(rows)
    if not blocks:
        return ""
    width = max(len(row) for block in blocks for row in block)
    lines = ["┌" + "─" * (width + 2) + "┐"]
    for index, block in enumerate(blocks):
        if index:
            lines.append("├" + "─" * (width + 2) + "┤")
        lines.extend("│ " + row.ljust(width) + " │" for row in block)
    lines.append("└" + "─" * (width + 2) + "┘")
    return "<pre>" + html.escape("\n".join(lines)) + "</pre>"


def format_notice(info):
    """El aviso en HTML: grupo, responsable, duración y permisos sin duplicados."""
    kind = info["kind"]
    title = kind
    if kind == "restrict" or (kind == "restrict_changed" and info.get("now_denied") and not info.get("now_allowed")):
        title = "permissions_removed"
    elif kind == "restrict_changed" and info.get("now_allowed") and not info.get("now_denied"):
        title = "permissions_restored"
    lines = [t(f"sanc.title.{title}"), t("sanc.group", group=_group(info["chat"]))]
    if kind != "gone":
        lines.append(t("sanc.by", who=_person(info["actor"])))
    if kind == "gone":
        if info.get("until"):
            lines.append(t("sanc.until", when=_local(info["until"])))
        lines.append(t("sanc.gone_detail"))
    if kind in ("ban", "mute", "restrict", "restrict_changed"):
        until = info.get("until")
        lines.append(t("sanc.until", when=_local(until)) if until else t("sanc.forever"))

    sections = []
    if kind in ("mute", "restrict", "restrict_changed"):
        denied = info.get("denied", [])
        removed = info.get("now_denied", []) if kind == "restrict_changed" else []
        still_denied = [k for k in denied if k not in removed]
        if removed and still_denied:
            sections.extend([("removed", removed), ("still_denied", still_denied)])
        else:
            sections.append(("denied", denied or removed))
        if kind == "restrict_changed":
            sections.append(("restored", info.get("now_allowed", [])))
    elif kind == "promote":
        sections.append(("granted", info.get("granted", [])))
    elif kind == "admin_changed":
        sections.extend([("granted", info.get("added", [])), ("removed", info.get("removed", []))])

    table = _permission_table(sections)
    if table:
        lines.append(table)
    if kind in ("promote", "admin_changed") and info.get("title"):
        lines.append(t("sanc.admin_title", title=html.escape(info["title"])))
    lines.append(t("sanc.when", when=_local(info.get("date"))))
    return "\n".join(lines)


# ---------- aviso ----------

KICK_WINDOW = 5  # segundos: una expulsión llega como «ban» y enseguida «quitar el ban» (así «expulsa» Telegram)
_pending = {}  # (grupo, quien) → tarea del aviso de ban que espera por si resulta ser una expulsión
_gone_pending = {}  # (grupo, «gone») → tarea del aviso «perdiste el acceso» que espera por si llega uno con autor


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
    if info["kind"] in ("ban", "kick", "unban"):
        task = _gone_pending.pop((info["chat"].id, "gone"), None)  # ya sabemos quién fue: el aviso sin autor sobra
        if task is not None and not task.done():
            task.cancel()
    if _duplicate(info):
        return False
    await send_log(client, format_notice(info), html_text=True, disable_web_page_preview=True)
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
    dbg("evento de miembro en %s: %s", getattr(update.chat, "id", "?"), info and info["kind"])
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


# ---------- segunda vía: tus propios derechos en cada supergrupo ----------
#
# Telegram no siempre manda a una cuenta normal el evento «cambió tu estado en el grupo» (a los bots y a los
# administradores sí). Pero cualquier novedad de un supergrupo trae tu estado actual: tus restricciones y tus
# derechos de administrador. Aquí se vigilan: si cambian, se consulta quién lo hizo y se avisa igual.

FRESH = 300  # segundos: una restricción ya activa al arrancar solo se avisa si es así de reciente
GONE_WINDOW = 6  # segundos de espera por si llega un aviso con autor antes que el de «perdiste el acceso»
_RESTRICT_FLAGS = (
    "view_messages", "send_messages", "send_media", "send_stickers", "send_gifs", "send_games", "send_inline",
    "embed_links", "send_polls", "change_info", "invite_users", "pin_messages", "manage_topics", "send_photos",
    "send_videos", "send_roundvideos", "send_audios", "send_voices", "send_docs", "send_plain", "send_reactions",
)
_UNSEEN = object()
_sigs = {}  # id del canal → (mis restricciones, mis derechos de admin) la última vez que lo vi
_members = {}  # id del canal → mi ChatMember la última vez que lo consulté
_checking = set()


def dbg(message, *args):
    if DEBUG:
        log.info("[sanciones] " + message, *args)


def _bytes(obj):
    return obj.write() if obj is not None else b""


def _restricted(channel):
    rights = getattr(channel, "banned_rights", None)
    return rights is not None and any(getattr(rights, flag, False) for flag in _RESTRICT_FLAGS)


def _chat_of(channel):
    return Chat(
        id=utils.get_channel_id(channel.id),
        type=ChatType.SUPERGROUP if getattr(channel, "megagroup", False) else ChatType.CHANNEL,
        title=getattr(channel, "title", None),
        username=getattr(channel, "username", None),
    )


def _delta(dt):
    return dt - (datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now())


def _past(dt, margin=60):
    """¿Esa fecha ya pasó (o pasa en menos de `margin` segundos)?"""
    if not isinstance(dt, datetime):
        return False
    try:
        return _delta(dt) < timedelta(seconds=margin)
    except Exception:
        return False


async def scan(client, chats):
    """Mira los grupos que trae una novedad de Telegram (`chats`) y avisa si tu estado en alguno cambió."""
    for channel in list(chats.values()):
        try:
            if isinstance(channel, raw.types.ChannelForbidden):
                await _lost(client, channel)
            elif isinstance(channel, raw.types.Channel):
                await _watch(client, channel)
        except Exception as e:
            log.warning("No pude revisar tu estado en un grupo: %s", e)


async def _watch(client, channel):
    if getattr(channel, "left", False):
        _sigs.pop(channel.id, None)
        return
    sig = (_bytes(getattr(channel, "banned_rights", None)), _bytes(getattr(channel, "admin_rights", None)))
    prev = _sigs.get(channel.id, _UNSEEN)
    _sigs[channel.id] = sig
    if prev == sig:
        return
    if prev is _UNSEEN:
        if not _restricted(channel):
            return  # primera vez que lo veo y no tengo restricciones: nada con qué comparar
        dbg("primera vez que veo %s y estás restringido: miro si es reciente", channel.id)
        await _inspect(client, channel, fresh_only=True)
    else:
        dbg("tus derechos cambiaron en %s", channel.id)
        await _inspect(client, channel, fresh_only=False)


async def _inspect(client, channel, fresh_only):
    if channel.id in _checking:
        return
    _checking.add(channel.id)
    try:
        chat = _chat_of(channel)
        member = await client.get_chat_member(chat.id, "me")
        old = _members.get(channel.id)
        _members[channel.id] = member
        has_date = member.status in (S.RESTRICTED, S.BANNED, S.ADMINISTRATOR) and getattr(member, "joined_date", None)
        when = member.joined_date if has_date else None
        if fresh_only:
            try:
                recent = when is not None and -timedelta(seconds=60) < -_delta(when) < timedelta(seconds=FRESH)
            except Exception:
                recent = False
            if not recent:
                dbg("en %s la restricción no es reciente: no aviso", chat.id)
                return
        if old is not None and old.status == S.RESTRICTED and _past(getattr(old, "until_date", None)):
            dbg("en %s la restricción caducó sola: no aviso", chat.id)
            return
        if old is None:
            old = ChatMember(status=S.MEMBER, user=member.user)
        actor = getattr(member, "restricted_by", None) or getattr(member, "promoted_by", None)
        info = classify(ChatMemberUpdated(chat=chat, from_user=actor, date=when, old_chat_member=old, new_chat_member=member))
        dbg("en %s: %s → %s (%s)", chat.id, old.status.name, member.status.name, info and info["kind"])
        if info is not None:
            await _send(client, info)
    finally:
        _checking.discard(channel.id)


async def _lost(client, forbidden):
    """Un grupo que antes veías ya no es accesible: te sacaron, te banearon o dejó de existir."""
    if forbidden.id not in _sigs:
        return  # solo los que vi en esta sesión: no avisar de grupos viejos
    _sigs.pop(forbidden.id, None)
    _members.pop(forbidden.id, None)
    chat = _chat_of(forbidden)
    until = None
    if getattr(forbidden, "until_date", None):
        dt = utils.timestamp_to_datetime(forbidden.until_date)
        if timedelta(0) < _delta(dt) <= FOREVER:
            until = dt
    key = (chat.id, "gone")
    dbg("perdiste el acceso a %s (hasta: %s)", chat.id, until)
    if key in _gone_pending:
        return
    info = {"kind": "gone", "chat": chat, "actor": None, "date": None, "until": until}
    _gone_pending[key] = asyncio.ensure_future(_after_gone(client, info, key))


async def _after_gone(client, info, key):
    await asyncio.sleep(GONE_WINDOW)
    _gone_pending.pop(key, None)
    try:
        await _send(client, info)
    except Exception as e:
        log.warning("No pude avisar de una sanción: %s", e)


async def on_service(client, message):
    """Mensaje de servicio «X sacó a Y» donde Y eres tú: da el autor cuando Telegram lo entrega."""
    gone = getattr(message, "left_chat_member", None)
    actor = getattr(message, "from_user", None)
    if gone is None or not getattr(gone, "is_self", False) or actor is None or getattr(actor, "is_self", False):
        return False
    dbg("mensaje de servicio: %s te sacó de %s", getattr(actor, "id", "?"), message.chat.id)
    if message.chat.type not in CHAT_TYPES:
        return False
    return await _send(client, {"kind": "kick", "chat": message.chat, "actor": actor, "date": getattr(message, "date", None)})
