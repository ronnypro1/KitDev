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
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from types import SimpleNamespace

from pyrogram import raw, utils
from pyrogram.enums import ChatMemberStatus as S
from pyrogram.enums import ChatType
from pyrogram.types import Chat

from kitdev.core import settings, tz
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
    # El epoch de Telegram (until_date=0) significa indefinido, no caducado.
    return None if dt.timestamp() <= 0 or delta > FOREVER else dt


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
    actor = getattr(update, "from_user", None) or actor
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
        return {**info, "kind": "unrestrict",
                "now_allowed": [k for k, v in _flags(getattr(old, "permissions", None), PERMS).items() if not v]}
    if sn in ADMIN and so not in ADMIN:
        privs = _flags(getattr(new, "privileges", None), PRIVS)
        return {**info, "kind": "promote", "granted": [k for k, v in privs.items() if v], "title": getattr(new, "custom_title", None),
                "current": [k for k, v in privs.items() if v], "current_title": getattr(new, "custom_title", None)}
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
        return {**info, "kind": "admin_changed", "added": added, "removed": removed, "title": title_new if title_old != title_new else None,
                "current": [k for k, v in after.items() if v], "current_title": title_new}
    return None


# ---------- texto del aviso ----------


def _local(dt):
    """datetime → hora local de tus ajustes, como texto."""
    try:
        if dt is None:
            return tz.local_time()
        if dt.tzinfo is None:
            dt = dt.astimezone()  # naive: hora del sistema
        zone = tz.current()
        # UTC needs no external timezone database. Keep the same display format
        # even if timezone data cannot be loaded (older Python/Termux).
        try:
            target = timezone.utc if zone == "UTC" else ZoneInfo(zone)
        except Exception:
            target = timezone.utc
        return dt.astimezone(target).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(dt)


def _date_html(dt):
    """Fecha nativa de Telegram, en la zona horaria y formato de cada lector."""
    if dt is None:
        dt = datetime.now().astimezone()
    fallback = html.escape(_local(dt))
    try:
        stamp = int(dt.timestamp())
        # Límites admitidos por las entidades de fecha de Telegram.
        if 0 <= stamp <= int(time.time()) + 1098 * 86400:
            return f'<tg-time unix="{stamp}" format="Dt">{fallback}</tg-time>'
    except (AttributeError, TypeError, ValueError, OverflowError, OSError):
        pass
    return fallback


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


def _notice_rows(info):
    """Filas comunes a la tabla nativa y al texto de reserva."""
    kind = info["kind"]
    title = kind
    if kind == "restrict" or (kind == "mute" and len(info.get("denied", [])) > 1) or (
        kind == "restrict_changed" and info.get("now_denied") and not info.get("now_allowed")
    ):
        title = "permissions_removed"
    elif kind == "unrestrict" or (kind == "restrict_changed" and info.get("now_allowed") and not info.get("now_denied")):
        title = "permissions_restored"
    elif kind == "admin_changed" and info.get("removed") and not info.get("added"):
        title = "admin_removed"
    elif kind == "admin_changed" and info.get("added") and not info.get("removed"):
        title = "admin_granted"

    rows = [(t("sanc.field.group"), _group(info["chat"]))]
    if kind != "gone":
        rows.append((t("sanc.field.by"), _person(info["actor"])))
    if kind in ("ban", "mute", "restrict", "restrict_changed") or (kind == "gone" and info.get("until")):
        until = info.get("until")
        rows.append((t("sanc.field.duration"), _date_html(until) if until else t("sanc.field.forever")))
    if kind == "gone":
        rows.append((t("sanc.field.detail"), html.escape(t("sanc.gone_detail"))))

    def permissions(label, keys):
        if keys:
            names = _permission_names(keys)
            rows.append((t("sanc.field." + label), html.escape(", ".join(names))))

    if kind in ("mute", "restrict", "restrict_changed"):
        denied = info.get("denied", [])
        removed = info.get("now_denied", [])
        still_denied = [k for k in denied if k not in removed]
        if removed and still_denied:
            permissions("removed", removed)
            permissions("still_denied", still_denied)
        else:
            permissions("denied", denied or removed)
        permissions("restored", info.get("now_allowed", []))
    elif kind == "unrestrict":
        permissions("restored", info.get("now_allowed", []))
    elif kind == "promote":
        permissions("granted", info.get("granted", []))
    elif kind == "admin_changed":
        permissions("granted", info.get("added", []))
        permissions("removed", info.get("removed", []))
    if kind in ("promote", "admin_changed") and info.get("title"):
        rows.append((t("sanc.field.title"), html.escape(info["title"])))
    rows.append((t("sanc.field.date"), _date_html(info.get("date"))))
    return t(f"sanc.title.{title}"), rows


def format_notice(info, rich=False):
    """Tabla nativa de mensajes ricos (Bot API 10.3); texto breve si no es compatible."""
    title, rows = _notice_rows(info)
    if not rich:
        return "\n".join([title] + [f"<b>{html.escape(label)}:</b> {value}" for label, value in rows])
    cells = "".join(
        f'<tr><td align="left" valign="middle"><b>{html.escape(label)}</b></td>'
        f'<td align="left" valign="middle">{value}</td></tr>'
        for label, value in rows
    )
    return f"<p>{title}</p><table bordered compact>{cells}</table>"


# ---------- aviso ----------

KICK_WINDOW = 5  # segundos: una expulsión llega como «ban» y enseguida «quitar el ban» (así «expulsa» Telegram)
_pending = {}  # (grupo, quien) → tarea del aviso de ban que espera por si resulta ser una expulsión
_gone_pending = {}  # (grupo, «gone») → tarea del aviso «perdiste el acceso» que espera por si llega uno con autor


_last_permissions = {}  # chat -> estado del último aviso; no depende de quién lo informó


def _duplicate(info):
    now = time.monotonic()
    for key, moment in list(_seen.items()):
        if now - moment > DEDUP_SECONDS:
            del _seen[key]
    for chat_id, (_, moment) in list(_last_permissions.items()):
        if now - moment > DEDUP_SECONDS:
            del _last_permissions[chat_id]

    kind, chat_id = info["kind"], info["chat"].id
    if kind in ("mute", "restrict", "restrict_changed", "unrestrict"):
        until = info.get("until")
        signature = ("member", tuple(sorted(info.get("denied", []))), int(until.timestamp()) if until else None)
    elif kind in ("promote", "admin_changed", "demote"):
        signature = ("admin", tuple(sorted(info.get("current", info.get("granted", [])))),
                     info.get("current_title"), kind == "demote")
    else:
        _last_permissions.pop(chat_id, None)
        key = (chat_id, kind, getattr(info["actor"], "id", None))
        if key in _seen:
            return True
        _seen[key] = now
        return False

    previous = _last_permissions.get(chat_id)
    if previous and previous[0] == signature:
        return True  # el evento y la revisión del mismo estado pueden llegar juntos
    _last_permissions[chat_id] = (signature, now)
    return False  # quitar → devolver → quitar son tres cambios, aunque ocurran en el mismo minuto


def _key(info):
    return (info["chat"].id, getattr(info["actor"], "id", None))


async def _send(client, info):
    if info["kind"] in ("ban", "kick", "unban"):
        task = _gone_pending.pop((info["chat"].id, "gone"), None)  # ya sabemos quién fue: el aviso sin autor sobra
        if task is not None and not task.done():
            task.cancel()
    if _duplicate(info):
        return False
    await send_log(client, format_notice(info), html_text=True, disable_web_page_preview=True,
                   rich_html=format_notice(info, rich=True))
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
    subject = update.new_chat_member or update.old_chat_member
    if subject is not None and getattr(getattr(subject, "user", None), "is_self", False):
        if getattr(update.chat, "type", None) in CHAT_TYPES:
            _remember(update.chat.id, update.new_chat_member)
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

FRESH = 300  # primera observación por evento: solo avisar de una restricción realmente reciente
GONE_WINDOW = 6
POLL_SECONDS = 45
POLL_LIMIT = 100
_members = {}  # id de chat -> último estado personal observado (no los permisos globales)
_changed_at = {}  # para que una respuesta de sondeo antigua no sobrescriba un evento más nuevo
_chats = {}
_poll_task = None

# ChatBannedRights usa flags inversos; los permisos agregados de Telegram también
# pueden aparecer en clientes antiguos (send_media, send_messages).
_RAW_PERMS = {
    "messages": ("send_plain", "send_messages"),
    "photos": ("send_photos", "send_media"), "videos": ("send_videos", "send_media"),
    "audios": ("send_audios", "send_media"), "documents": ("send_docs", "send_media"),
    "voice_notes": ("send_voices", "send_media"), "video_notes": ("send_roundvideos", "send_media"),
    "polls": ("send_polls",), "other": ("send_stickers", "send_gifs", "send_games", "send_inline"),
    "previews": ("embed_links",), "react": ("send_reactions",), "change_info": ("change_info",),
    "invite_users": ("invite_users",), "pin_messages": ("pin_messages",), "topics": ("manage_topics",),
}
_RAW_PRIVS = {
    "manage_chat": ("other",), "delete_messages": ("delete_messages",), "manage_video_chats": ("manage_call",),
    "restrict_members": ("ban_users",), "promote_members": ("add_admins",), "change_info": ("change_info",),
    "invite_users": ("invite_users",), "post_stories": ("post_stories",), "edit_stories": ("edit_stories",),
    "delete_stories": ("delete_stories",), "post_messages": ("post_messages",), "edit_messages": ("edit_messages",),
    "pin_messages": ("pin_messages",), "topics": ("manage_topics",), "anonymous": ("anonymous",),
}


def dbg(message, *args):
    if DEBUG:
        log.info("[sanciones] " + message, *args)


def _chat_of(channel):
    return Chat(
        id=utils.get_channel_id(channel.id),
        type=ChatType.SUPERGROUP if getattr(channel, "megagroup", False) else ChatType.CHANNEL,
        title=getattr(channel, "title", None),
        username=getattr(channel, "username", None),
    )


def _delta(dt):
    return dt - (datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now())


def _remember(chat_id, member):
    if member is None:
        _members.pop(chat_id, None)
    else:
        _members[chat_id] = member
    _changed_at[chat_id] = time.monotonic()


def _raw_flags(rights, table, mapping, inverted=False):
    return SimpleNamespace(**{
        attr: (not value if inverted else value)
        for attr, key in table
        for value in [any(bool(getattr(rights, flag, False)) for flag in mapping[key])]
    })


def _raw_member(user, banned=None, admin=None, *, owner=False, left=False, title=None):
    if banned is not None:
        perms = _raw_flags(banned, PERMS, _RAW_PERMS, inverted=True)
        if getattr(banned, "view_messages", False):
            status = S.BANNED
        elif any(not value for value in _flags(perms, PERMS).values()):
            status = S.RESTRICTED
        else:
            status = S.MEMBER
        stamp = getattr(banned, "until_date", 0)
        return SimpleNamespace(status=status, user=user, permissions=perms,
                               until_date=utils.timestamp_to_datetime(stamp) if stamp else None)
    if owner:
        return SimpleNamespace(status=S.OWNER, user=user)
    if admin is not None:
        privileges = _raw_flags(admin, PRIVS, _RAW_PRIVS)
        # Telegram implica gestionar el chat si se tiene cualquier derecho de administrador.
        privileges.can_manage_chat = True
        return SimpleNamespace(status=S.ADMINISTRATOR, user=user, privileges=privileges, custom_title=title)
    return SimpleNamespace(status=S.LEFT if left else S.MEMBER, user=user)


def _from_participant(user, participant):
    if participant is None:
        return None
    return _raw_member(
        user, getattr(participant, "banned_rights", None), getattr(participant, "admin_rights", None),
        owner=isinstance(participant, raw.types.ChannelParticipantCreator),
        left=isinstance(participant, raw.types.ChannelParticipantLeft),
        title=getattr(participant, "rank", None),
    )


def _state(member):
    if member is None:
        return None
    if member.status in (S.RESTRICTED, S.BANNED):
        until = _until(member)
        return (member.status, tuple(sorted(k for k, v in _flags(getattr(member, "permissions", None), PERMS).items() if not v)), int(until.timestamp()) if until else None)
    if member.status in ADMIN:
        return (member.status, tuple(sorted(k for k, v in _flags(getattr(member, "privileges", None), PRIVS).items() if v)))
    return (member.status,)


async def _self(client):
    return getattr(client, "me", None) or await client.get_me()


def _actor_of(users, actor_id, own_id):
    if not actor_id:
        return None
    user = users.get(actor_id)
    return SimpleNamespace(
        id=actor_id, first_name=getattr(user, "first_name", None),
        last_name=getattr(user, "last_name", None), username=getattr(user, "username", None),
        is_self=actor_id == own_id, is_bot=bool(getattr(user, "bot", False)),
    )


async def on_raw(client, update, users, chats):
    """El evento exacto tiene prioridad sobre la foto de derechos incluida en la misma actualización."""
    users, chats = users or {}, chats or {}
    skip = None
    if isinstance(update, raw.types.UpdateChannelParticipant):
        me = await _self(client)
        if update.user_id == me.id:
            chat_id = utils.get_channel_id(update.channel_id)
            channel = chats.get(update.channel_id)
            chat = _chat_of(channel) if channel is not None else _chats.get(chat_id)
            if chat is None:
                try:
                    chat = await client.get_chat(chat_id)
                except Exception:
                    chat = Chat(id=chat_id, type=ChatType.SUPERGROUP)
            _chats[chat_id] = chat
            actor = _actor_of(users, update.actor_id, me.id)
            old = _from_participant(me, getattr(update, "prev_participant", None)) or _members.get(chat_id)
            new = _from_participant(me, getattr(update, "new_participant", None))
            await notify(client, SimpleNamespace(
                chat=chat, from_user=actor, date=utils.timestamp_to_datetime(update.date),
                old_chat_member=old, new_chat_member=new,
            ))
            skip = update.channel_id
    if chats:
        await scan(client, chats, skip_channel=skip)


async def scan(client, chats, *, baseline=False, observed_before=None, skip_channel=None):
    """Solo objetos Channel completos: los min no traen los derechos personales fiables."""
    for channel in list(chats.values()):
        if channel.id == skip_channel:
            continue
        try:
            if isinstance(channel, raw.types.ChannelForbidden):
                if not baseline:
                    await _lost(client, channel)
            elif isinstance(channel, raw.types.Channel):
                chat_id = utils.get_channel_id(channel.id)
                if observed_before is not None and _changed_at.get(chat_id, 0) > observed_before:
                    continue
                await _watch(client, channel, baseline=baseline)
        except Exception as e:
            log.warning("No pude revisar tu estado en un grupo: %s", e)


async def _watch(client, channel, *, baseline=False):
    if getattr(channel, "min", False):
        return
    chat = _chat_of(channel)
    if getattr(channel, "left", False):
        _remember(chat.id, None)
        return
    _chats[chat.id] = chat
    me = await _self(client)
    old = _members.get(chat.id)
    member = _raw_member(me, getattr(channel, "banned_rights", None), getattr(channel, "admin_rights", None),
                         owner=bool(getattr(channel, "creator", False)))
    # El Channel no tiene el título personal: conservarlo si ya lo conocíamos.
    if old is not None and member.status in ADMIN and old.status in ADMIN:
        member.custom_title = getattr(old, "custom_title", None)
    if _state(old) == _state(member):
        return
    _remember(chat.id, member)  # antes de hacer peticiones: no perder cambios rápidos
    if baseline and old is None:
        return
    actor = None
    if old is None and member.status not in (S.RESTRICTED, S.BANNED):
        return  # primera observación sin una sanción conocida
    if member.status in (S.RESTRICTED, S.BANNED, S.ADMINISTRATOR):
        try:
            actual = await client.get_chat_member(chat.id, "me")
            if _state(actual) == _state(member):
                actor = getattr(actual, "restricted_by", None) or getattr(actual, "promoted_by", None)
                if old is None:
                    when = getattr(actual, "joined_date", None)
                    if not isinstance(when, datetime) or not (-timedelta(seconds=FRESH) < _delta(when) < timedelta(seconds=60)):
                        return  # una restricción previa al arranque no es una novedad
            elif old is None:
                return
        except Exception:
            if old is None:
                return
    if old is None:
        old = SimpleNamespace(status=S.MEMBER, user=me)
    # No ocultar una retirada de permisos por la fecha de la restricción anterior.
    # Solo ignorar la liberación automática de una restricción temporal que ya venció.
    deadline = _until(old)
    if old.status == S.RESTRICTED and member.status == S.MEMBER and deadline and _delta(deadline) <= timedelta(0):
        return
    info = classify(SimpleNamespace(
        chat=chat, from_user=actor, date=datetime.now().astimezone(), old_chat_member=old, new_chat_member=member,
    ))
    dbg("en %s: %s → %s (%s)", chat.id, old.status.name, member.status.name, info and info["kind"])
    if info is not None:
        await _send(client, info)


async def _poll(client):
    """Una consulta de diálogos por intervalo, alternando principal y archivo; sin consultar cada miembro."""
    seeded = set()
    folder = 0
    while True:
        if not settings.get("sanc_enabled"):
            seeded.clear()
            _members.clear()
            _changed_at.clear()
            _chats.clear()
            _last_permissions.clear()
        else:
            try:
                started = time.monotonic()
                result = await client.invoke(raw.functions.messages.GetDialogs(
                    offset_date=0, offset_id=0, offset_peer=raw.types.InputPeerEmpty(),
                    limit=POLL_LIMIT, hash=0, folder_id=folder,
                ))
                await scan(client, {c.id: c for c in getattr(result, "chats", [])},
                           baseline=folder not in seeded, observed_before=started)
                seeded.add(folder)
                folder = 1 - folder
            except asyncio.CancelledError:
                raise
            except Exception as e:
                dbg("sondeo de derechos: %s", e)
                # Respetar FloodWait y no encadenar peticiones rápidas.
                delay = getattr(e, "value", 0)
                await asyncio.sleep(max(POLL_SECONDS, delay if isinstance(delay, (int, float)) else 0))
                continue
        await asyncio.sleep(POLL_SECONDS if len(seeded) != 1 else 2)


def start_auto(client):
    global _poll_task
    if _poll_task is None or _poll_task.done():
        _poll_task = asyncio.create_task(_poll(client))


def stop_auto():
    global _poll_task
    if _poll_task is not None:
        _poll_task.cancel()
        _poll_task = None


async def _lost(client, forbidden):
    """Un grupo que antes veías ya no es accesible: te sacaron, te banearon o dejó de existir."""
    chat = _chat_of(forbidden)
    if chat.id not in _members:
        return  # solo los que vi en esta sesión: no avisar de grupos viejos
    _remember(chat.id, None)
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
