# kitdev/core/adminbot.py

"""Modo administrador del bot asistente.

Los mismos comandos del plugin admin, pero con "/" en los grupos donde el bot es admin.
Se activa en Ajustes > Admin. Si al bot le falta un permiso para un comando, lo dice.
"""

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.errors import RPCError
from pyrogram.handlers import MessageHandler
from pyrogram.types import ChatPrivileges

from kitdev.config import LOG_CHAT_ID
from kitdev.core import settings, state, sudo
from kitdev.core.errors import safe
from kitdev.core.i18n import t

GROUPS = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM)
RESTRICT = "can_restrict_members"
PIN = "can_pin_messages"
DELETE = "can_delete_messages"
PROMOTE = "can_promote_members"

# comando: (función en plugins/admin.py, permiso que necesita el bot, permiso que necesita quien lo usa, solo el dueño)
COMMANDS = {
    "ban": ("ban", RESTRICT, RESTRICT, False),
    "unban": ("unban", RESTRICT, RESTRICT, False),
    "kick": ("kick", RESTRICT, RESTRICT, False),
    "mute": ("mute", RESTRICT, RESTRICT, False),
    "unmute": ("unmute", RESTRICT, RESTRICT, False),
    "warn": ("warn", RESTRICT, RESTRICT, False),
    "unwarn": ("unwarn", None, RESTRICT, False),
    "warns": ("warns_cmd", None, RESTRICT, False),
    "resetwarns": ("resetwarns", None, RESTRICT, False),
    # ajustes globales: solo el dueño
    "warnlimit": ("warnlimit", None, None, True),
    "warnmode": ("warnmode", None, None, True),
    "pin": ("pin", PIN, PIN, False),
    "unpin": ("unpin", PIN, PIN, False),
    "purge": ("purge", DELETE, DELETE, False),
    "del": ("del_cmd", DELETE, DELETE, False),
    "promote": ("promote", PROMOTE, PROMOTE, False),
    "fullpromote": ("fullpromote", PROMOTE, PROMOTE, False),
    "demote": ("demote", PROMOTE, PROMOTE, False),
    "title": ("title_cmd", PROMOTE, PROMOTE, False),
}

# Permisos de un propietario del grupo: todos
ALL_RIGHTS = ChatPrivileges(**{k: True for k in vars(ChatPrivileges()) if k.startswith("can_")})

_ctx = {"owner_id": None}


class BotMessage:
    """Envuelve el mensaje del grupo para reutilizar los comandos del plugin admin.

    El plugin edita tu propio mensaje; el bot no puede, así que responde. Además lleva los
    permisos del bot (y de quien usa el comando) para no dar permisos que no se tienen.
    """

    prefix = "/"

    def __init__(self, message, bot_rights, grantor_rights, sudo_level=None):
        self.__dict__["_message"] = message
        self.__dict__["_reply"] = None
        self.sudo_level = sudo_level
        self.bot_rights = bot_rights
        self.grantor_rights = grantor_rights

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
        """Borra la respuesta del bot y, si puede, el comando."""
        for target in (self.__dict__["_reply"], self.__dict__["_message"]):
            if target is None:
                continue
            try:
                await target.delete()
            except Exception:
                pass


def _is_log_chat(chat_id):
    """El grupo de logs tiene sus propios comandos (/ban y /unban de los mensajes privados)."""
    return chat_id in (LOG_CHAT_ID, state.load().get("log_chat_id"))


async def _in_group(_, __, message):
    return bool(message.chat and message.chat.type in GROUPS and message.from_user)


async def _active(_, __, message):
    return bool(settings.get("admin_bot")) and not _is_log_chat(message.chat.id)


def _has(privileges, right):
    return privileges is not None and bool(getattr(privileges, right, False))


async def _member_rights(client, chat_id, user_id):
    """Permisos de admin de alguien en el grupo; None si no es admin."""
    try:
        member = await client.get_chat_member(chat_id, user_id)
    except RPCError:
        return None
    if member.status == ChatMemberStatus.OWNER:
        return ALL_RIGHTS
    if member.status == ChatMemberStatus.ADMINISTRATOR:
        return member.privileges or ChatPrivileges(can_manage_chat=False)
    return None


def _make_handler(name):
    func_name, bot_right, user_right, owner_only = COMMANDS[name]

    @safe(f"/{name}", reply="reply")
    async def handler(client, message):
        from kitdev.plugins import admin  # al usarlo ya está cargado

        user = message.from_user
        chat_id = message.chat.id
        grantor = None
        sudo_level = None
        if user.id != _ctx["owner_id"]:
            user_level = sudo.level(user.id)
            if sudo.allowed(user_level, name, user.id):
                sudo_level = user_level  # sudo: usa el comando con los permisos del bot, como tú
            elif owner_only or not settings.get("admin_members"):
                return  # sin respuesta: así el bot no se da a conocer a cualquiera
            else:
                grantor = await _member_rights(client, chat_id, user.id)
                if not _has(grantor, user_right):
                    await message.reply_text(
                        t("adminbot.you_lack", command=name, right=t(f"right.{user_right}"))
                    )
                    return
        own = await _member_rights(client, chat_id, "me")
        if bot_right and not _has(own, bot_right):
            key = "adminbot.not_admin" if own is None else "adminbot.missing"
            await message.reply_text(t(key, command=name, right=t(f"right.{bot_right}")))
            return
        await getattr(admin, func_name)(client, BotMessage(message, own, grantor, sudo_level))

    return handler


def register(bot, owner_id):
    _ctx["owner_id"] = owner_id
    in_groups = filters.create(_in_group) & filters.create(_active)
    for name in COMMANDS:
        bot.add_handler(
            MessageHandler(_make_handler(name), filters.command(name, prefixes="/") & in_groups)
        )
