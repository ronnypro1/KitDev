# kitdev/core/pmforward.py

"""Reenvío de los mensajes privados que te escriben a un grupo (por defecto, el de logs).

El reenvío lo hace tu cuenta (así se conservan fotos, videos y el nombre de quien escribe). El bot
asistente se usa para comprobar el grupo al configurarlo y para avisarte si algo falla.
"""

import logging
import re
import time

from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.errors import RPCError

from kitdev.core import settings
from kitdev.core.assistant import bot_send, get_assistant
from kitdev.core.i18n import t
from kitdev.core.logs import get_log_chat

log = logging.getLogger("kitdev")

NOTIFY_EVERY = 3600  # segundos mínimos entre avisos de error al dueño
CHAT_TYPES = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM, ChatType.CHANNEL)
GROUP_TYPES = (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM)

_last_notice = 0.0


def parse_chat(text):
    """ID numérico, @usuario o enlace t.me/usuario -> valor para get_chat. None si no se entiende."""
    text = (text or "").strip()
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    match = re.fullmatch(r"(?:https?://)?t\.me/([A-Za-z][A-Za-z0-9_]{3,})/?", text)
    if match:
        return "@" + match.group(1)
    if re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{3,}", text):
        return text
    return None


async def destination(client):
    """Chat al que se reenvía: el elegido, o el grupo de logs."""
    return settings.get("pmf_chat") or await get_log_chat(client)


async def _userbot_chat(userbot, chat_id):
    try:
        return await userbot.get_chat(chat_id)
    except Exception:
        pass
    try:
        async for _ in userbot.get_dialogs(limit=100):  # la sesión no guarda caché de chats
            pass
        return await userbot.get_chat(chat_id)
    except Exception:
        return None


async def check_destination(userbot, bot, chat_id, username):
    """Comprueba que el reenvío funcionará. Devuelve (chat_id_real, None) o (None, código de error).

    Errores: userbot (tu cuenta no ve el chat), not_group, bot_missing (el bot no está),
    bot_not_admin (está pero no es admin) y bot_cant_write.
    """
    chat = await _userbot_chat(userbot, chat_id)
    if chat is None:
        return None, "userbot"
    if chat.type not in CHAT_TYPES:
        return None, "not_group"
    try:
        member = await bot.get_chat_member(chat.id, "me")
    except Exception:
        return None, "bot_missing"
    if member.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
        return None, "bot_not_admin"
    try:
        await bot.send_message(chat.id, t("pmf.test", bot=username))
    except Exception:
        return None, "bot_cant_write"
    return chat.id, None


async def _notify_owner(client, error, key="pmf.runtime_error"):
    """Avisa al dueño (en su chat con el asistente) de que el reenvío falló. Máximo uno por hora."""
    global _last_notice
    if time.time() - _last_notice < NOTIFY_EVERY:
        return
    _last_notice = time.time()
    token, username = await get_assistant(client)
    if not token:
        return
    try:
        me = await client.get_me()
        await bot_send(token, me.id, t(key, bot=username, error=str(error)[:150]))
    except Exception as e:
        log.warning("No pude avisar del fallo del reenvío de privados: %s", e)


async def forward(client, message):
    """Reenvía un privado al destino. Si no se puede reenviar tal cual, manda un resumen con el bot."""
    try:
        chat_id = await destination(client)
        await message.forward(chat_id)
        return
    except Exception as first:
        error = first
    log.warning("No pude reenviar un privado: %s", error)
    try:
        token, _ = await get_assistant(client)
        user = message.from_user
        name = (user.first_name or str(user.id)).replace("<", "").replace(">", "")
        body = (message.text or message.caption or t("pmf.media_only")).replace("<", "&lt;")
        await bot_send(token, chat_id, t("pmf.fallback", name=name, id=user.id, text=body[:3000]))
    except Exception as second:
        log.warning("Tampoco pude avisar en el destino: %s", second)
        await _notify_owner(client, second)

