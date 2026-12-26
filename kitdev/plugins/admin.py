# kitdev/plugins/admin.py

import asyncio
import html
import re
from datetime import datetime, timedelta

from pyrogram import raw
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.errors import (
    AdminRankEmojiNotAllowed,
    AdminRankInvalid,
    AdminsTooMuch,
    ChatAdminRequired,
    MessageDeleteForbidden,
    RightForbidden,
    RPCError,
    UserAdminInvalid,
    UserCreator,
    UserNotParticipant,
)
from pyrogram.types import ChatPermissions, ChatPrivileges

from kitdev.core import cmdprefix
from kitdev.core import inline, settings, sudo, warns
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t

GROUPS = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM)
SUPERGROUPS = (ChatType.SUPERGROUP, ChatType.FORUM)  # solo ahí se pueden ascender admins
GONE = (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED)
TIME = re.compile(r"^(\d+)([smhdw])$", re.I)
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
MODES = ("ban", "kick", "mute")
MAX_PURGE = 1000
MAX_ROUNDS = 100  # vueltas máximas al borrar todo lo de una persona (Telegram lo hace por tandas)
MAX_REASON = 200
MAX_TITLE = 16  # límite de Telegram para el título de un admin
MAX_SHOWN = 10


# ---------- ayudas ----------

# Permisos que se pueden dar al ascender (los que aplican a un grupo)
RIGHT_FIELDS = (
    "can_change_info",
    "can_delete_messages",
    "can_restrict_members",
    "can_invite_users",
    "can_pin_messages",
    "can_manage_video_chats",
    "can_manage_topics",
    "can_promote_members",
)


def _prefix(message):
    """Prefijo para los ejemplos: el del userbot, o "/" si responde el bot asistente."""
    return getattr(message, "prefix", cmdprefix.current())


def _limit_rights(privileges, message):
    """Nadie puede dar permisos que no tiene: se quitan los que el bot (o quien usa el bot) no tiene.
    Devuelve cuáles se quitaron."""
    limits = [
        r for r in (getattr(message, "bot_rights", None), getattr(message, "grantor_rights", None)) if r
    ]
    omitted = []
    for field in RIGHT_FIELDS:
        if getattr(privileges, field, False) and any(not getattr(limit, field, False) for limit in limits):
            setattr(privileges, field, False)
            omitted.append(field)
    return omitted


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


async def _resolve(client, message, args=None):
    """Persona objetivo: la del mensaje al que respondes, o @usuario / ID. Devuelve (usuario, resto)."""
    args = message.command[1:] if args is None else args
    reply = message.reply_to_message
    if reply and reply.from_user:
        return reply.from_user, args
    if not args:
        await message.edit_text(t("admin.no_target", prefix=_prefix(message), cmd=message.command[0]))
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
    """No se actúa sobre ti mismo, sobre el propietario del grupo ni (con sudo normal) sobre otros sudos.

    Sobre los admins manda la jerarquía de Telegram: el propietario del grupo puede con cualquier admin y un admin
    solo con los que ascendió él (directa o indirectamente: `can_be_edited`). Con sudo normal no se toca a los admins.
    Si Telegram no dice nada claro (`can_be_edited` vacío), se intenta y que decida Telegram: `_call` explica el rechazo."""
    if user.is_self:
        await message.edit_text(t("admin.not_self"))
        return False
    user_level = getattr(message, "sudo_level", None)
    if user_level and user_level != sudo.FULL and sudo.level(user.id):
        await message.edit_text(t("sudo.target_sudo"))  # un sudo normal no toca a otros sudos
        return False
    try:
        member = await client.get_chat_member(message.chat.id, user.id)
    except UserNotParticipant:
        if must_be_member:
            await message.edit_text(t("admin.not_member"))
            return False
        return True
    if member.status == ChatMemberStatus.OWNER:
        await message.edit_text(t("admin.owner_untouchable"))
        return False
    if member.status == ChatMemberStatus.ADMINISTRATOR:
        if user_level and user_level != sudo.FULL:
            await message.edit_text(t("admin.target_admin_sudo"))  # un sudo normal no toca a los admins
            return False
        try:
            mine = await client.get_chat_member(message.chat.id, "me")
        except Exception:
            mine = None
        i_am_owner = mine is not None and mine.status == ChatMemberStatus.OWNER
        if not i_am_owner and getattr(member, "can_be_edited", None) is False:
            await message.edit_text(t("admin.target_admin"))
            return False
    return True


async def _call(message, func, *args, admin_error="admin.target_admin", **kwargs):
    """Ejecuta la acción. Si Telegram la rechaza por permisos, lo explica. Devuelve (ok, resultado)."""
    try:
        return True, await func(*args, **kwargs)
    except (ChatAdminRequired, RightForbidden, MessageDeleteForbidden):
        await message.edit_text(t("admin.need_admin"))
    except UserAdminInvalid:
        await message.edit_text(t(admin_error))
    except (AdminRankInvalid, AdminRankEmojiNotAllowed):
        await message.edit_text(t("admin.title_invalid"))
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


@cmd("ban", f"Banea a un usuario: {cmdprefix.current()}ban [@usuario|ID] [tiempo] [motivo]")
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


@cmd("unban", f"Desbanea a un usuario: {cmdprefix.current()}unban @usuario|ID")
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


@cmd("mute", f"Silencia a un usuario: {cmdprefix.current()}mute [@usuario|ID] [tiempo] [motivo]")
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


async def _set_title(client, chat_id, user_id, title):
    """Pone el título de admin. Devuelve None si salió bien, o el texto del problema."""
    try:
        await client.set_administrator_title(chat_id, user_id, title)
    except (AdminRankInvalid, AdminRankEmojiNotAllowed):
        return t("admin.title_invalid")
    except (RPCError, ValueError):
        return t("admin.title_failed")
    return None


async def _promote(client, message, full):
    if not await _in_supergroup(message):
        return
    user, rest = await _resolve(client, message)
    if user is None:
        return
    title = " ".join(rest).strip()
    if len(title) > MAX_TITLE:
        await message.edit_text(t("admin.title_too_long", max=MAX_TITLE))
        return
    status = await _member_status(client, message, user)
    if status is None:
        return
    if status == ChatMemberStatus.ADMINISTRATOR and not full:
        await message.edit_text(t("admin.already_admin", user=_mention(user), prefix=_prefix(message)))
        return
    privileges = _rights(message.chat.type == ChatType.FORUM, full)
    omitted = _limit_rights(privileges, message)
    ok, _ = await _call(message, client.promote_chat_member, message.chat.id, user.id, privileges)
    if not ok:
        return
    text = t("admin.fullpromoted" if full else "admin.promoted", user=_mention(user))
    if omitted:
        text += "\n" + t("admin.rights_omitted", rights=", ".join(t(f"right.{r}") for r in omitted))
    if title:
        problem = await _set_title(client, message.chat.id, user.id, title)
        text += "\n" + (problem or t("admin.title_set", title=html.escape(title)))
    await message.edit_text(text)


@cmd("promote", f"Hace admin (permisos normales): {cmdprefix.current()}promote [@usuario] [título]")
async def promote(client, message):
    await _promote(client, message, full=False)


@cmd("fullpromote", f"Hace admin con todos los permisos: {cmdprefix.current()}fullpromote [@usuario] [título]")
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


@cmd("title", f"Cambia el título de un admin: {cmdprefix.current()}title [@usuario] título")
async def title_cmd(client, message):
    if not await _in_supergroup(message):
        return
    user, rest = await _resolve(client, message)
    if user is None:
        return
    title = " ".join(rest).strip()
    if not title:
        await message.edit_text(t("admin.title_usage", prefix=_prefix(message)))
        return
    if len(title) > MAX_TITLE:
        await message.edit_text(t("admin.title_too_long", max=MAX_TITLE))
        return
    status = await _member_status(client, message, user)
    if status is None:
        return
    if status != ChatMemberStatus.ADMINISTRATOR:
        await message.edit_text(t("admin.not_admin", user=_mention(user)))
        return
    ok, _ = await _call(
        message,
        client.set_administrator_title,
        message.chat.id,
        user.id,
        title,
        admin_error="admin.title_forbidden",
    )
    if ok:
        await message.edit_text(t("admin.title_changed", user=_mention(user), title=html.escape(title)))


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
    total = await warns.count(chat_id, user.id) + 1
    if total >= limit:
        mode = settings.get("warn_mode")
        if await _punish(client, message, user, mode):
            await warns.reset(chat_id, user.id)
            await message.edit_text(t(f"admin.limit_{mode}", user=_mention(user), limit=limit))
        return
    await warns.add(chat_id, user.id, reason)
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
    left = await warns.remove_last(message.chat.id, user.id)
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
    reasons = await warns.reasons(message.chat.id, user.id)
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
    await warns.reset(message.chat.id, user.id)
    await message.edit_text(t("admin.warns_reset", user=_mention(user)))


@cmd("warnlimit", f"Cambia el límite de advertencias: {cmdprefix.current()}warnlimit 3")
async def warnlimit(client, message):
    args = message.command[1:]
    if len(args) != 1 or not args[0].isdigit() or not 1 <= int(args[0]) <= 10:
        await message.edit_text(t("admin.limit_usage", prefix=_prefix(message), current=settings.get("warn_limit")))
        return
    settings.put("warn_limit", int(args[0]))
    await message.edit_text(t("admin.limit_set", limit=int(args[0])))


@cmd("warnmode", f"Qué pasa al llegar al límite: {cmdprefix.current()}warnmode ban|kick|mute")
async def warnmode(client, message):
    args = [a.lower() for a in message.command[1:]]
    if len(args) != 1 or args[0] not in MODES:
        current = t(f"admin.mode.{settings.get('warn_mode')}")
        await message.edit_text(t("admin.mode_usage", prefix=_prefix(message), current=current))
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


@cmd("unpin", f"Desfija el mensaje al que respondes, o todos con {cmdprefix.current()}unpin all")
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
        await message.edit_text(t("admin.unpin_usage", prefix=_prefix(message)))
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


async def _delete_all_from(client, chat_id, user_id):
    """«Eliminar todo de este usuario» de Telegram. Devuelve cuántos mensajes se borraron.

    Telegram lo hace por tandas: mientras responda con un offset positivo hay que repetir la llamada.
    """
    peer = await client.resolve_peer(chat_id)
    participant = await client.resolve_peer(user_id)
    total = 0
    for _ in range(MAX_ROUNDS):
        r = await client.invoke(
            raw.functions.channels.DeleteParticipantHistory(channel=peer, participant=participant)
        )
        total += r.pts_count or 0
        if not r.offset:
            break
        await asyncio.sleep(1)
    return total


async def _purge_all(client, chat_id, user):
    """Borra todo lo de la persona en el grupo. Devuelve el texto final."""
    mention = _mention(user)
    try:
        count = await _delete_all_from(client, chat_id, user.id)
    except (ChatAdminRequired, RightForbidden, MessageDeleteForbidden):
        return t("admin.need_admin")
    key = "admin.purgeuser_done" if count else "admin.purgeuser_none"
    return t(key, count=count, user=mention)


async def _can_delete(client, chat_id):
    """False solo si se sabe que tu cuenta no puede borrar mensajes ahí; ante la duda, True."""
    try:
        me = await client.get_chat_member(chat_id, "me")
    except RPCError:
        return True
    if me.status == ChatMemberStatus.OWNER:
        return True
    return me.status == ChatMemberStatus.ADMINISTRATOR and bool(
        me.privileges and me.privileges.can_delete_messages
    )


@cmd("purgeuser", f"Borra todos los mensajes de una persona en el grupo (pide confirmación): {cmdprefix.current()}purgeuser [@usuario|ID]")
async def purgeuser(client, message):
    if not await _in_supergroup(message):
        return
    args = [a for a in message.command[1:] if a.lower() != "all"]  # "all" es opcional
    skip_confirm = "-y" in args and not getattr(message, "sudo_level", None)  # con -y se borra sin preguntar
    if "-y" in args:
        args.remove("-y")
    user, _ = await _resolve(client, message, args)
    if user is None:
        return
    if user.is_self:
        await message.edit_text(t("admin.not_self"))
        return
    chat_id = message.chat.id
    if not await _can_delete(client, chat_id):
        await message.edit_text(t("admin.purgeuser_no_right", right=t("right.can_delete_messages")))
        return
    mention = _mention(user)

    async def run(update):
        return await _purge_all(client, chat_id, user)

    if not skip_confirm:
        asked = await inline.ask_confirm(
            client,
            message,
            t("admin.purgeuser_confirm", user=mention, id=user.id, chat=html.escape(message.chat.title or "")),
            run,
            yes_label=t("admin.purgeuser_yes_btn"),
            no_label=t("admin.purgeuser_no_btn"),
            cancelled_text=t("admin.purgeuser_cancelled", user=mention),
            working_text=t("admin.purgeuser_working", user=mention),
        )
        if not asked:
            await message.edit_text(t("admin.purgeuser_need_yes", prefix=_prefix(message), cmd=message.command[0]))
        return
    await message.edit_text(t("admin.purgeuser_working", user=mention))
    await message.edit_text(await run(None))


@cmd("del", "Borra el mensaje al que respondes")
async def del_cmd(client, message):
    reply = message.reply_to_message
    if not reply:
        await message.edit_text(t("admin.del_usage"))
        return
    ok, _ = await _call(message, client.delete_messages, message.chat.id, reply.id)
    if ok:
        try:
            await message.delete()  # también tu comando
        except Exception:
            pass
