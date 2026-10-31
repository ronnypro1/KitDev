# kitdev/plugins/admin.py

import asyncio
import html
import re
from datetime import datetime, timedelta

from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.errors import (
    AdminsTooMuch,
    ChatAdminRequired,
    RightForbidden,
    RPCError,
    UserAdminInvalid,
    UserCreator,
    UserNotParticipant,
)
from pyrogram.types import ChatPermissions, ChatPrivileges

from kitdev.config import PREFIX
from kitdev.core import settings, warns
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t

GROUPS = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM)
SUPERGROUPS = (ChatType.SUPERGROUP, ChatType.FORUM)  # solo ahí se pueden ascender admins
GONE = (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED)
ADMINS = (ChatMemberStatus.OWNER, ChatMemberStatus.ADMINISTRATOR)
TIME = re.compile(r"^(\d+)([smhdw])$", re.I)
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
MODES = ("ban", "kick", "mute")
MAX_PURGE = 1000
MAX_REASON = 200
MAX_SHOWN = 10


# ---------- ayudas ----------


def _name(user):
    return " ".join(filter(None, [user.first_name, user.last_name])).strip() or str(user.id)


def _mention(user):
    return f'<a href="tg://user?id={user.id}">{html.escape(_name(user))}</a>'


def _reason(text):
    return "\n" + t("admin.reason", reason=html.escape(text[:MAX_REASON])) if text else ""


def _duration(token):
    return t("admin.for", time=token) if token else ""


def _split_time(args):
    """Si el primer argumento es un tiempo (30m, 2h, 1d...) devuelve (texto, fecha_fin, resto)."""
    if args and TIME.match(args[0]):
        token = args[0].lower()
        seconds = int(token[:-1]) * UNITS[token[-1]]
        return token, datetime.now() + timedelta(seconds=seconds), args[1:]
    return None, None, args


async def _in_group(message):
    if message.chat.type in GROUPS:
        return True
    await message.edit_text(t("admin.groups_only"))
    return False


async def _in_supergroup(message):
    if message.chat.type in SUPERGROUPS:
        return True
    await message.edit_text(t("admin.supergroup_only"))
    return False


async def _resolve(client, message):
    """Persona objetivo: la del mensaje al que respondes, o @usuario / ID. Devuelve (usuario, resto)."""
    args = message.command[1:]
    reply = message.reply_to_message
    if reply and reply.from_user:
        return reply.from_user, args
    if not args:
        await message.edit_text(t("admin.no_target", prefix=PREFIX, cmd=message.command[0]))
        return None, None
    raw = args[0]
    try:
        user = await client.get_users(int(raw) if raw.lstrip("-").isdigit() else raw)
    except (RPCError, KeyError, ValueError):
        user = None
    if not user or isinstance(user, list):
        await message.edit_text(t("admin.user_not_found"))
        return None, None
    return user, args[1:]


async def _check_target(client, message, user, must_be_member=True):
    """No se actúa sobre ti mismo ni sobre admins del grupo."""
    if user.is_self:
        await message.edit_text(t("admin.not_self"))
        return False
    try:
        member = await client.get_chat_member(message.chat.id, user.id)
    except UserNotParticipant:
        if must_be_member:
            await message.edit_text(t("admin.not_member"))
            return False
        return True
    if member.status in ADMINS:
        await message.edit_text(t("admin.target_admin"))
        return False
    return True


async def _call(message, func, *args, admin_error="admin.target_admin", **kwargs):
    """Ejecuta la acción. Si Telegram la rechaza por permisos, lo explica. Devuelve (ok, resultado)."""
    try:
        return True, await func(*args, **kwargs)
    except (ChatAdminRequired, RightForbidden):
        await message.edit_text(t("admin.need_admin"))
    except UserAdminInvalid:
        await message.edit_text(t(admin_error))
    except UserCreator:
        await message.edit_text(t("admin.target_owner"))
    except AdminsTooMuch:
        await message.edit_text(t("admin.too_many_admins"))
    except UserNotParticipant:
        await message.edit_text(t("admin.not_member"))
    return False, None


async def _punish(client, message, user, mode, until=None):
    """Aplica ban, kick o mute. Devuelve True si se aplicó."""
    chat_id = message.chat.id
    if mode == "mute":
        ok, _ = await _call(
            message, client.restrict_chat_member, chat_id, user.id, ChatPermissions(), until_date=until
        )
        return ok
    options = {"until_date": until} if until else {}
    ok, _ = await _call(message, client.ban_chat_member, chat_id, user.id, **options)
    if ok and mode == "kick":
        await client.unban_chat_member(chat_id, user.id)
    return ok


# ---------- ban / kick / mute ----------


@cmd("ban", f"Banea a un usuario: {PREFIX}ban [@usuario|ID] [tiempo] [motivo]")
async def ban(client, message):
    if not await _in_group(message):
        return
    user, rest = await _resolve(client, message)
    if user is None:
        return
    token, until, rest = _split_time(rest)
    if not await _check_target(client, message, user, must_be_member=False):
        return
    if await _punish(client, message, user, "ban", until):
        await message.edit_text(
            t("admin.banned", user=_mention(user), duration=_duration(token), reason=_reason(" ".join(rest)))
        )


@cmd("unban", f"Desbanea a un usuario: {PREFIX}unban @usuario|ID")
async def unban(client, message):
    if not await _in_group(message):
        return
    user, _ = await _resolve(client, message)
    if user is None:
        return
    ok, _ = await _call(message, client.unban_chat_member, message.chat.id, user.id)
    if ok:
        await message.edit_text(t("admin.unbanned", user=_mention(user)))


@cmd("kick", "Expulsa a un usuario (puede volver a entrar)")
async def kick(client, message):
    if not await _in_group(message):
        return
    user, rest = await _resolve(client, message)
    if user is None or not await _check_target(client, message, user):
        return
    if await _punish(client, message, user, "kick"):
        await message.edit_text(t("admin.kicked", user=_mention(user), reason=_reason(" ".join(rest))))


@cmd("mute", f"Silencia a un usuario: {PREFIX}mute [@usuario|ID] [tiempo] [motivo]")
async def mute(client, message):
    if not await _in_group(message):
        return
    user, rest = await _resolve(client, message)
    if user is None:
        return
    token, until, rest = _split_time(rest)
    if not await _check_target(client, message, user):
        return
    if await _punish(client, message, user, "mute", until):
        await message.edit_text(
            t("admin.muted", user=_mention(user), duration=_duration(token), reason=_reason(" ".join(rest)))
        )


@cmd("unmute", "Quita el silencio a un usuario")
async def unmute(client, message):
    if not await _in_group(message):
        return
    user, _ = await _resolve(client, message)
    if user is None or not await _check_target(client, message, user):
        return
    chat = await client.get_chat(message.chat.id)
    permissions = chat.permissions or ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
        can_react_to_messages=True,
    )
    ok, _ = await _call(message, client.restrict_chat_member, message.chat.id, user.id, permissions)
    if ok:
        await message.edit_text(t("admin.unmuted", user=_mention(user)))


# ---------- admins ----------


def _rights(forum, full):
    """Permisos que Telegram da por defecto al hacer admin a alguien (nunca anónimo).
    full agrega añadir admins. Los permisos de canales (publicar, historias) no aplican a grupos."""
    rights = {
        "can_manage_chat": True,
        "can_change_info": True,
        "can_delete_messages": True,
        "can_restrict_members": True,
        "can_invite_users": True,
        "can_pin_messages": True,
        "can_manage_video_chats": True,
    }
    if forum:
        rights["can_manage_topics"] = True
    if full:
        rights["can_promote_members"] = True
    return ChatPrivileges(**rights)


async def _member_status(client, message, user):
    """Estado de la persona en el grupo, o None (ya avisó) si no está o es uno mismo."""
    if user.is_self:
        await message.edit_text(t("admin.not_self"))
        return None
    try:
        member = await client.get_chat_member(message.chat.id, user.id)
    except UserNotParticipant:
        member = None
    if member is None or member.status in GONE:
        await message.edit_text(t("admin.not_member"))
        return None
    if member.status == ChatMemberStatus.OWNER:
        await message.edit_text(t("admin.target_owner"))
        return None
    return member.status


async def _promote(client, message, full):
    if not await _in_supergroup(message):
        return
    user, _ = await _resolve(client, message)
    if user is None:
        return
    status = await _member_status(client, message, user)
    if status is None:
        return
    if status == ChatMemberStatus.ADMINISTRATOR and not full:
        await message.edit_text(t("admin.already_admin", user=_mention(user), prefix=PREFIX))
        return
    privileges = _rights(message.chat.type == ChatType.FORUM, full)
    ok, _ = await _call(message, client.promote_chat_member, message.chat.id, user.id, privileges)
    if ok:
        await message.edit_text(t("admin.fullpromoted" if full else "admin.promoted", user=_mention(user)))


@cmd("promote", "Hace admin a un usuario con los permisos normales")
async def promote(client, message):
    await _promote(client, message, full=False)


@cmd("fullpromote", "Hace admin a un usuario con todos los permisos (menos anónimo)")
async def fullpromote(client, message):
    await _promote(client, message, full=True)


@cmd("demote", "Quita el admin a un usuario")
async def demote(client, message):
    if not await _in_supergroup(message):
        return
    user, _ = await _resolve(client, message)
    if user is None:
        return
    status = await _member_status(client, message, user)
    if status is None:
        return
    if status != ChatMemberStatus.ADMINISTRATOR:
        await message.edit_text(t("admin.not_admin", user=_mention(user)))
        return
    ok, _ = await _call(
        message,
        client.promote_chat_member,
        message.chat.id,
        user.id,
        ChatPrivileges(can_manage_chat=False),  # todo en False: vuelve a ser miembro normal
        admin_error="admin.demote_forbidden",
    )
    if ok:
        await message.edit_text(t("admin.demoted", user=_mention(user)))


# ---------- advertencias ----------


@cmd("warn", "Advierte a un usuario; al llegar al límite se aplica la sanción")
async def warn(client, message):
    if not await _in_group(message):
        return
    user, rest = await _resolve(client, message)
    if user is None or not await _check_target(client, message, user):
        return
    reason = " ".join(rest)[:MAX_REASON]
    chat_id = message.chat.id
    limit = settings.get("warn_limit")
    total = warns.count(chat_id, user.id) + 1
    if total >= limit:
        mode = settings.get("warn_mode")
        if await _punish(client, message, user, mode):
            warns.reset(chat_id, user.id)
            await message.edit_text(t(f"admin.limit_{mode}", user=_mention(user), limit=limit))
        return
    warns.add(chat_id, user.id, reason)
    await message.edit_text(
        t("admin.warned", user=_mention(user), count=total, limit=limit, reason=_reason(reason))
    )


@cmd("unwarn", "Quita la última advertencia de un usuario")
async def unwarn(client, message):
    if not await _in_group(message):
        return
    user, _ = await _resolve(client, message)
    if user is None:
        return
    left = warns.remove_last(message.chat.id, user.id)
    if left is None:
        await message.edit_text(t("admin.no_warns", user=_mention(user)))
        return
    await message.edit_text(
        t("admin.unwarned", user=_mention(user), count=left, limit=settings.get("warn_limit"))
    )


@cmd("warns", "Muestra las advertencias de un usuario")
async def warns_cmd(client, message):
    if not await _in_group(message):
        return
    user, _ = await _resolve(client, message)
    if user is None:
        return
    reasons = warns.reasons(message.chat.id, user.id)
    if not reasons:
        await message.edit_text(t("admin.no_warns", user=_mention(user)))
        return
    lines = [t("admin.warns_title", user=_mention(user), count=len(reasons), limit=settings.get("warn_limit"))]
    for number, reason in list(enumerate(reasons, 1))[-MAX_SHOWN:]:
        lines.append(f"{number}. {html.escape(reason) if reason else t('admin.no_reason')}")
    await message.edit_text("\n".join(lines))


@cmd("resetwarns", "Borra todas las advertencias de un usuario")
async def resetwarns(client, message):
    if not await _in_group(message):
        return
    user, _ = await _resolve(client, message)
    if user is None:
        return
    warns.reset(message.chat.id, user.id)
    await message.edit_text(t("admin.warns_reset", user=_mention(user)))


@cmd("warnlimit", f"Cambia el límite de advertencias: {PREFIX}warnlimit 3")
async def warnlimit(client, message):
    args = message.command[1:]
    if len(args) != 1 or not args[0].isdigit() or not 1 <= int(args[0]) <= 10:
        await message.edit_text(t("admin.limit_usage", prefix=PREFIX, current=settings.get("warn_limit")))
        return
    settings.put("warn_limit", int(args[0]))
    await message.edit_text(t("admin.limit_set", limit=int(args[0])))


@cmd("warnmode", f"Qué pasa al llegar al límite: {PREFIX}warnmode ban|kick|mute")
async def warnmode(client, message):
    args = [a.lower() for a in message.command[1:]]
    if len(args) != 1 or args[0] not in MODES:
        current = t(f"admin.mode.{settings.get('warn_mode')}")
        await message.edit_text(t("admin.mode_usage", prefix=PREFIX, current=current))
        return
    settings.put("warn_mode", args[0])
    await message.edit_text(t("admin.mode_set", mode=t(f"admin.mode.{args[0]}")))


# ---------- mensajes ----------


@cmd("pin", "Fija el mensaje al que respondes (con silent, sin avisar)")
async def pin(client, message):
    if not await _in_group(message):
        return
    reply = message.reply_to_message
    if not reply:
        await message.edit_text(t("admin.pin_usage"))
        return
    silent = "silent" in [a.lower() for a in message.command[1:]]
    ok, _ = await _call(
        message, client.pin_chat_message, message.chat.id, reply.id, disable_notification=silent
    )
    if ok:
        await message.edit_text(t("admin.pinned"))


@cmd("unpin", f"Desfija el mensaje al que respondes, o todos con {PREFIX}unpin all")
async def unpin(client, message):
    if not await _in_group(message):
        return
    reply = message.reply_to_message
    if "all" in [a.lower() for a in message.command[1:]]:
        ok, _ = await _call(message, client.unpin_all_chat_messages, message.chat.id)
        if ok:
            await message.edit_text(t("admin.unpinned_all"))
        return
    if not reply:
        await message.edit_text(t("admin.unpin_usage", prefix=PREFIX))
        return
    ok, _ = await _call(message, client.unpin_chat_message, message.chat.id, reply.id)
    if ok:
        await message.edit_text(t("admin.unpinned"))


@cmd("purge", "Borra los mensajes desde el que respondes hasta el tuyo")
async def purge(client, message):
    if not await _in_group(message):
        return
    reply = message.reply_to_message
    if not reply:
        await message.edit_text(t("admin.purge_usage"))
        return
    ids = list(range(reply.id, message.id))
    if len(ids) > MAX_PURGE:
        await message.edit_text(t("admin.purge_too_many", max=MAX_PURGE))
        return
    deleted = 0
    for start in range(0, len(ids), 100):
        ok, count = await _call(message, client.delete_messages, message.chat.id, ids[start : start + 100])
        if not ok:
            return
        deleted += count or 0
    await message.edit_text(t("admin.purged", count=deleted))
    await asyncio.sleep(3)
    await message.delete()
