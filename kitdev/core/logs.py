# kitdev/core/logs.py

import logging
import re

from kitdev.config import LOG_CHAT_ID
from kitdev.core import state
from kitdev.core.assistant import add_bot_to_chat, bot_send, get_assistant

log = logging.getLogger("kitdev")

GROUP_TITLE = "KitDev Logs"


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("pyrogram").setLevel(logging.WARNING)


def _to_html(text):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)

async def _chat_exists(client, chat_id):
    try:
        await client.get_chat(chat_id)
        return True
    except Exception:
        pass
    try:
        # La sesión no guarda caché: se recargan los 100 chats más recientes
        async for _ in client.get_dialogs(limit=100):
            pass
        await client.get_chat(chat_id)
        return True
    except Exception:
        return False


async def get_log_chat(client):
    if LOG_CHAT_ID:
        return LOG_CHAT_ID
    data = state.load()
    chat_id = data.get("log_chat_id")
    if chat_id and await _chat_exists(client, chat_id):
        return chat_id
    if chat_id:
        log.warning("El grupo de logs guardado ya no existe, se crea uno nuevo")
    chat = await client.create_supergroup(GROUP_TITLE, "Logs automáticos de KitDev")
    data["log_chat_id"] = chat.id
    state.save(data)
    log.info("Supergrupo de logs creado: %s", chat.id)
    return chat.id


async def send_log(client, text):
    try:
        chat_id = await get_log_chat(client)
    except Exception as e:
        log.warning("No se pudo obtener el grupo de logs: %s", e)
        return

    token, username = await get_assistant(client)
    if token:
        for intento in range(2):
            try:
                await bot_send(token, chat_id, _to_html(text))
                return
            except Exception as e:
                if intento == 0:
                    await add_bot_to_chat(client, chat_id, username)
                else:
                    log.warning("El bot asistente no pudo enviar el log: %s", e)

    try:
        await client.send_message(chat_id, text)
    except Exception as e:
        log.warning("No se pudo enviar el log a Telegram: %s", e)