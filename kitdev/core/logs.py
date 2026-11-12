# kitdev/core/logs.py

import logging
import re
import io

from kitdev.config import LOG_CHAT_ID
from kitdev.core import state
from kitdev.core.errors import report
from pyrogram.enums import ParseMode
from kitdev.core.assistant import add_bot_to_chat, bot_send, bot_send_document, bot_send_photo, get_assistant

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


async def send_log(client, text, document=None, html_text=False, reply_markup=None, photo=None):
    """Envía un aviso al grupo de logs, con un archivo opcional.

    html_text=True indica que `text` ya viene en HTML y no hay que convertirlo.
    reply_markup (dict de la Bot API) pone botones debajo: solo los puede enviar el bot asistente.
    photo=(nombre, bytes) envía una imagen con `text` de pie (como mucho 1024 caracteres).
    """
    try:
        chat_id = await get_log_chat(client)
    except Exception as e:
        report(e, "grupo de logs", notify=False)
        return

    body = text if html_text else _to_html(text)
    token, username = await get_assistant(client)
    if token:
        for intento in range(2):
            try:
                if photo:
                    filename, data = photo
                    await bot_send_photo(token, chat_id, filename, data, body, reply_markup=reply_markup)
                elif document:
                    filename, data = document
                    await bot_send_document(token, chat_id, filename, data, body)
                else:
                    await bot_send(token, chat_id, body, reply_markup=reply_markup)
                return
            except Exception as e:
                if intento == 0:
                    await add_bot_to_chat(client, chat_id, username)
                else:
                    report(e, "envío de logs con el bot", notify=False)

    options = {"parse_mode": ParseMode.HTML} if html_text else {}
    try:
        if photo:
            filename, data = photo
            buffer = io.BytesIO(data)
            buffer.name = filename
            await client.send_photo(chat_id, buffer, caption=text, **options)
        elif document:
            filename, data = document
            buffer = io.BytesIO(data)
            buffer.name = filename
            await client.send_document(chat_id, buffer, caption=text, **options)
        else:
            await client.send_message(chat_id, text, **options)
    except Exception as e:
        report(e, "envío de logs", notify=False)