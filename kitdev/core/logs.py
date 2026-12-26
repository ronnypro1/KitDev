# kitdev/core/logs.py

import logging
import re
import io
import json
from dataclasses import dataclass
from urllib.error import HTTPError

from kitdev.config import LOG_CHAT_ID
from kitdev.core import state
from kitdev.core import deployment_media
from kitdev.core.errors import report
from pyrogram.enums import ParseMode
from pyrogram.errors import RPCError
from pyrogram.types import LinkPreviewOptions
from kitdev.core.assistant import (
    add_bot_to_chat,
    bot_api,
    bot_send,
    bot_send_animation,
    bot_send_document,
    bot_send_photo,
    bot_send_rich,
    get_assistant,
)

log = logging.getLogger("kitdev")

GROUP_TITLE = "KitDev Logs"


@dataclass(frozen=True)
class LogDelivery:
    chat_id: int | str
    bot_message_id: int | None = None


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    from kitdev.core.secrets import RedactingFormatter
    for handler in logging.getLogger().handlers:
        handler.setFormatter(RedactingFormatter("%(asctime)s | %(levelname)s | %(message)s", datefmt="%H:%M:%S"))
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


async def _bot_deliver(token, chat_id, kind, media, document, body, reply_markup,
                       disable_web_page_preview=False, reuse_media=False):
    if kind in ("animation", "photo"):
        send = bot_send_animation if kind == "animation" else bot_send_photo

        async def upload():
            return await send(token, chat_id, *media, body, reply_markup=reply_markup)

        if reuse_media:
            async def send_id(file_id):
                params = {"chat_id": chat_id, kind: file_id, "caption": body, "parse_mode": "HTML"}
                if reply_markup:
                    params["reply_markup"] = json.dumps(reply_markup)
                method = "sendAnimation" if kind == "animation" else "sendPhoto"
                return await bot_api(token, method, **params)

            return await deployment_media.send_cached(token, kind, media[1], send_id, upload)
        return await upload()
    if document:
        return await bot_send_document(token, chat_id, *document, body)
    return await bot_send(token, chat_id, body, reply_markup=reply_markup,
                          disable_web_page_preview=disable_web_page_preview)


async def _send_rich_notice(client, token, username, chat_id, body):
    """True si enviado, False si fue rechazado (texto clásico disponible).
    None si no sabemos si se entregó: no reenviar y arriesgar un aviso duplicado.
    """
    if token:
        for attempt in range(2):
            try:
                await bot_send_rich(token, chat_id, body)
                return True
            except HTTPError as error:
                if error.code == 403 and attempt == 0:
                    await add_bot_to_chat(client, chat_id, username)
                    continue
                log.info("Aviso rico rechazado por el asistente (HTTP %s)", error.code)
                if not 400 <= error.code < 500 or error.code == 429:
                    return None
                break
            except Exception as error:
                log.warning("No se pudo confirmar el envío rico: %s", type(error).__name__)
                return None
    try:
        from pyrogram.types import InputRichMessage

        await client.send_rich_message(chat_id, InputRichMessage(html=body, skip_entity_detection=True))
        return True
    except (RPCError, AttributeError, ImportError, TypeError, ValueError) as error:
        log.info("Aviso rico no disponible; se usará texto clásico (%s)", type(error).__name__)
        return False
    except Exception as error:
        log.warning("No se pudo confirmar el envío rico: %s", type(error).__name__)
        return None


async def send_log(client, text, document=None, html_text=False, reply_markup=None, photo=None, animation=None,
                   disable_web_page_preview=False, rich_html=None, reuse_media=False, chat_id=None):
    """Envía un aviso al grupo de logs, con un archivo opcional.

    rich_html permite una tabla nativa (sin preformateado); si Telegram la rechaza, usa text.
    disable_web_page_preview=True evita las vistas previas de enlaces en avisos de texto.
    html_text=True indica que `text` ya viene en HTML y no hay que convertirlo.
    reply_markup (dict de la Bot API) pone botones debajo: solo los puede enviar el bot asistente.
    animation=(nombre, bytes) envía un GIF o MP4 y photo=(nombre, bytes) una imagen, con `text` de pie
    (como mucho 1024 caracteres). `animation` puede ser una lista (de mejor a peor): si Telegram rechaza
    una se prueba la siguiente, después la foto y por último solo el texto.
    reuse_media permite reutilizar el file_id del despliegue; devuelve LogDelivery
    si se confirmó el envío, o None. chat_id reutiliza un destino ya resuelto.
    """
    animations = animation if isinstance(animation, list) else ([animation] if animation else [])
    try:
        if chat_id is None:
            chat_id = await get_log_chat(client)
    except Exception as e:
        report(e, "grupo de logs", notify=False)
        return

    body = text if html_text else _to_html(text)
    token, username = await get_assistant(client)
    if rich_html and not (animations or photo or document or reply_markup):
        result = await _send_rich_notice(client, token, username, chat_id, rich_html)
        if result is True:
            return LogDelivery(chat_id)
        if result is None:
            return None  # entrega incierta: no duplicar
    if token:
        chain = [("animation", media) for media in animations]
        chain += [("photo", photo)] if photo else []
        chain.append((None, None))  # último recurso: solo el texto (o el documento)
        added = False
        for n, (kind, media) in enumerate(chain):
            last = n == len(chain) - 1
            for intento in range(2):
                try:
                    result = await _bot_deliver(token, chat_id, kind, media, document, body, reply_markup,
                                                disable_web_page_preview=disable_web_page_preview,
                                                reuse_media=reuse_media)
                    message_id = result.get("result", {}).get("message_id") if isinstance(result, dict) else None
                    return LogDelivery(chat_id, message_id)
                except Exception as e:
                    if reuse_media:
                        # A timeout, rate limit or server error may already have delivered
                        # the animation. Do not blindly upload another copy.
                        if not isinstance(e, HTTPError) or not 400 <= e.code < 500 or e.code == 429:
                            log.warning("No se pudo confirmar el aviso de despliegue (%s)", type(e).__name__)
                            return None
                        if e.code != 403:
                            log.info("Telegram rechazó %s (HTTP %s); se prueba el formato siguiente", kind, e.code)
                            break
                    if intento == 0 and not added:
                        added = True
                        await add_bot_to_chat(client, chat_id, username)
                    elif last:
                        report(e, "envío de logs con el bot", notify=False)
                        break
                    else:
                        log.warning("El envío de %s falló, se prueba con algo más simple: %s", kind, e)
                        break

    options = {"parse_mode": ParseMode.HTML} if html_text else {}
    try:
        for media, method in ((animations[0] if animations else None, "send_animation"), (photo, "send_photo"), (document, "send_document")):
            if media:
                filename, data = media
                buffer = io.BytesIO(data)
                buffer.name = filename
                await getattr(client, method)(chat_id, buffer, caption=text, **options)
                return LogDelivery(chat_id)
        if disable_web_page_preview:
            options["link_preview_options"] = LinkPreviewOptions(is_disabled=True)
        await client.send_message(chat_id, text, **options)
        return LogDelivery(chat_id)
    except Exception as e:
        report(e, "envío de logs", notify=False)
