# kitdev/core/mentions.py

"""Menciones y respuestas en grupos, avisadas en el destino (por defecto, el grupo de logs).

Tu cuenta detecta que te mencionan o te responden en CUALQUIER grupo (el asistente no tiene que estar ahí).
El asistente manda al destino un solo mensaje con el contenido, botones (grupo, persona, «Respondió a» y
«Responder») y apunta de dónde vino. Cuando respondes a ese aviso desde el destino, tu cuenta envía la
respuesta al grupo de origen, como respuesta al mensaje original, sin que tengas que abrir el grupo.
"""

import asyncio
import html
import json
import logging
import mimetypes
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

from pyrogram import enums, filters
from pyrogram.handlers import CallbackQueryHandler, MessageHandler
from pyrogram.types import ForceReply, ReplyParameters

from kitdev.core import store
from kitdev.core.assistant import get_assistant
from kitdev.core.errors import explain_user, retry_flood, safe
from kitdev.core.i18n import t
from kitdev.core.pmforward import GROUP_TYPES, _notify_owner, destination

log = logging.getLogger("kitdev")

KEEP_DAYS = 30
MAX_MEDIA = 20 * 1024 * 1024  # más pesado que esto no se copia: el aviso lo dice y los botones abren el original
BODY_TEXT = 3000  # caracteres del mensaje que se copian en un aviso de solo texto
BODY_CAPTION = 600  # y cuando el aviso es el pie de un archivo (Telegram admite 1024)
CAPTION_LIMIT = 1000
LINKABLE = (enums.ChatType.SUPERGROUP, enums.ChatType.FORUM)  # solo estos tienen enlace t.me/c/... a un mensaje

# (atributo del mensaje, método de la API de bots, campo, admite pie de foto)
MEDIA = (
    ("animation", "sendAnimation", "animation", True),
    ("photo", "sendPhoto", "photo", True),
    ("video", "sendVideo", "video", True),
    ("audio", "sendAudio", "audio", True),
    ("voice", "sendVoice", "voice", True),
    ("document", "sendDocument", "document", True),
    ("sticker", "sendSticker", "sticker", False),
    ("video_note", "sendVideoNote", "video_note", False),
)

_ctx = {"userbot": None, "owner_id": None}


# ---------- datos ----------


async def load():
    """Borra los avisos viejos (al arrancar): ya no se pueden responder."""
    await store.delete("mention_map", {"created_at": ("<", int(time.time()) - KEEP_DAYS * 86400)})


async def link(chat_id, message_id, target_chat, target_msg, thread_id=0):
    """Guarda de qué mensaje de qué grupo viene un aviso, para poder responderle."""
    await store.put(
        "mention_map",
        {
            "chat_id": chat_id,
            "message_id": message_id,
            "target_chat": target_chat,
            "target_msg": target_msg,
            "thread_id": thread_id or 0,
            "created_at": int(time.time()),
        },
    )


async def find(chat_id, message_id):
    return await store.first(
        "mention_map",
        {"chat_id": chat_id, "message_id": message_id},
        fields=["target_chat", "target_msg", "thread_id"],
    )


# ---------- API de bots (con el motivo de los errores) ----------


def _sync_call(token, method, params, upload=None):
    """Llama a la API de bots. Si Telegram la rechaza, el error lleva `description` con el motivo."""
    url = f"https://api.telegram.org/bot{token}/{method}"
    if upload:
        field, filename, data = upload
        boundary = secrets.token_hex(16)
        body = b"".join(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
            for k, v in params.items()
        )
        mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        body += (
            f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        ).encode()
        body += data + f"\r\n--{boundary}--\r\n".encode()
        request = urllib.request.Request(
            url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
        )
    else:
        request = urllib.request.Request(url, data=urllib.parse.urlencode(params).encode())
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        try:
            e.description = json.loads(e.read()).get("description", "")
        except Exception:
            e.description = ""
        raise


async def _bot_call(token, method, params, upload=None):
    return await retry_flood(asyncio.to_thread, _sync_call, token, method, params, upload)


def _why(error):
    description = getattr(error, "description", "")
    return f"{error} ({description})" if description else str(error)


# ---------- contenido del aviso ----------


def _media_of(message):
    for attr, method, field, caption_ok in MEDIA:
        if getattr(message, attr, None):
            return attr, method, field, caption_ok
    return None


def _visible_len(text):
    return len(html.unescape(re.sub(r"<[^>]+>", "", text)))


def _person(user):
    name = html.escape(user.first_name or user.username or str(user.id))[:60]
    return f'<a href="tg://user?id={user.id}">{name}</a>'


def _body(message, limit):
    raw = (message.text or message.caption or "").strip()
    if not raw:
        return ""
    cut = raw[:limit] + ("…" if len(raw) > limit else "")
    return f"<blockquote>{html.escape(cut)}</blockquote>"


def notice_text(message, kind, limit, note=""):
    """Texto del aviso: quién y dónde, el mensaje citado y cómo responder."""
    user, chat = message.from_user, message.chat
    head = t(f"gmf.head_{kind}", name=_person(user), chat=html.escape(chat.title or str(chat.id))[:60])
    parts = [head]
    body = _body(message, limit)
    if body:
        parts.append(body)
    if note:
        parts.append(note)
    parts.append(t("gmr.hint"))
    return "\n".join(parts)


def _link_of(message):
    """Enlace al mensaje, o None si el chat no lo permite (grupo básico sin @usuario)."""
    if message is None or getattr(message, "chat", None) is None:
        return None
    chat = message.chat
    if chat.type in LINKABLE or getattr(chat, "username", None):
        return message.link or None
    return None


def markups(message, kind):
    """(completo, mínimo): el completo lleva grupo, persona, «Respondió a» y «Responder»; el mínimo, solo «Responder».

    Si Telegram rechaza el completo (un enlace que no acepta), se reintenta con el mínimo y el aviso sigue
    siendo respondible.
    """
    reply_row = [{"text": t("gmr.btn"), "callback_data": "gm:r"}]
    rows = []
    chat, user = message.chat, message.from_user
    link = _link_of(message)
    if link:
        rows.append([{"text": (chat.title or str(chat.id))[:60], "url": link}])
    if getattr(user, "username", None):  # sin @usuario no hay enlace válido para un bot: va como mención en el texto
        rows.append([{"text": (user.first_name or user.username)[:60], "url": f"https://t.me/{user.username}"}])
    if kind == "reply":
        target = _link_of(message.reply_to_message)
        if target:
            rows.append([{"text": t("gmf.replied_btn"), "url": target}])
    return {"inline_keyboard": [*rows, reply_row]}, {"inline_keyboard": [reply_row]}


async def _send(token, method, params, upload, options):
    """Envía probando cada teclado de `options` (el último puede ser None) mientras Telegram responda 400."""
    last = None
    for markup in options:
        sent = dict(params)
        if markup:
            sent["reply_markup"] = json.dumps(markup)
        try:
            return (await _bot_call(token, method, sent, upload))["result"]["message_id"]
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            log.warning("Telegram rechazó el aviso con ese teclado: %s", _why(e))
            last = e
    raise last


async def send_notice(client, message, kind):
    """Manda al destino el aviso de una mención o respuesta. `kind` es «reply» o «mention»."""
    token, _ = await get_assistant(client)
    if not token:
        raise RuntimeError("no hay bot asistente")
    dest = await destination(client)
    if dest == message.chat.id:
        return  # ya estás en ese grupo: no se repite en él
    media = _media_of(message)
    data = filename = None
    note = ""
    if media:
        size = getattr(getattr(message, media[0]), "file_size", 0) or 0
        if size > MAX_MEDIA:
            note = t("gmf.too_big", size=round(size / 1048576))
        else:
            try:
                got = await client.download_media(message, in_memory=True)
                data, filename = got.getvalue(), getattr(got, "name", None) or media[0]
            except Exception as e:
                log.warning("No pude copiar el archivo de una mención: %s", e)
                note = t("gmf.no_media")
    full, minimal = markups(message, kind)
    options = (full, minimal, None)
    ids = []
    params = {"chat_id": dest, "parse_mode": "HTML"}
    if data is not None:
        attr, method, field, caption_ok = media
        caption = notice_text(message, kind, BODY_CAPTION)
        long_text = len((message.text or message.caption or "").strip()) > BODY_CAPTION
        if caption_ok and not long_text and _visible_len(caption) <= CAPTION_LIMIT:
            notice_id = await _send(token, method, {**params, "caption": caption}, (field, filename, data), options)
            ids.append(notice_id)
        else:
            plain = {"chat_id": dest}
            first = await _send(token, method, plain, (field, filename, data), (None,))
            ids.append(first)
            reply = json.dumps({"message_id": first, "allow_sending_without_reply": True})
            text = notice_text(message, kind, BODY_TEXT)
            notice_id = await _send(
                token, "sendMessage", {**params, "text": text, "reply_parameters": reply}, None, options
            )
            ids.append(notice_id)
    else:
        if not note and media is None and not (message.text or message.caption) and getattr(message, "media", None):
            note = t("gmf.kind_only", kind=str(getattr(message.media, "name", message.media)).lower())
        text = notice_text(message, kind, BODY_TEXT, note)
        notice_id = await _send(
            token,
            "sendMessage",
            {**params, "text": text, "link_preview_options": json.dumps({"is_disabled": True})},
            None,
            options,
        )
        ids.append(notice_id)
    thread = message.message_thread_id if message.chat.type == enums.ChatType.FORUM else 0
    for message_id in ids:
        await link(dest, message_id, message.chat.id, message.id, thread)


async def notify(client, message, kind):
    """send_notice sin que un fallo llegue al manejador: se registra y se avisa al dueño (máx. una vez por hora)."""
    try:
        await send_notice(client, message, kind)
    except Exception as e:
        log.warning("No pude avisar de una mención o respuesta en un grupo: %s", _why(e))
        await _notify_owner(client, html.escape(_why(e)), "gmf.runtime_error")


# ---------- responder desde el destino ----------


async def _is_mention_reply(_, __, message):
    try:
        reply = message.reply_to_message
        return (
            reply is not None
            and message.from_user is not None
            and message.from_user.id == _ctx["owner_id"]
            and await find(message.chat.id, reply.id) is not None
        )
    except Exception as e:
        log.warning("filtro de respuestas a menciones: %s", e)
        return False


async def _deliver(client, message, row):
    """Envía con tu cuenta el contenido de `message` (del asistente) al grupo de origen, como respuesta."""
    userbot = _ctx["userbot"]
    options = {"reply_parameters": ReplyParameters(message_id=row["target_msg"])}
    if row["thread_id"]:
        options["message_thread_id"] = row["thread_id"]
    target = row["target_chat"]
    media = _media_of(message)
    if media is None:
        if not message.text:
            return False
        await userbot.send_message(target, message.text.html, parse_mode=enums.ParseMode.HTML, **options)
        return True
    attr, _, _, caption_ok = media
    got = await client.download_media(message, in_memory=True)
    if caption_ok and message.caption:
        options.update(caption=message.caption.html, parse_mode=enums.ParseMode.HTML)
    send = getattr(userbot, f"send_{attr}")
    await send(target, got, **options)
    return True


@safe("respuesta a una mención", reply="reply")
async def _on_reply(client, message):
    """Respondes a un aviso: tu cuenta lo manda al grupo de origen, como respuesta al mensaje original."""
    row = await find(message.chat.id, message.reply_to_message.id)
    try:
        sent = await _deliver(client, message, row)
    except Exception as e:
        log.warning("No pude entregar tu respuesta al grupo: %s", e)
        await message.reply_text(t("gmr.failed", error=html.escape(explain_user(e))))
        return
    await message.reply_text(t("gmr.sent") if sent else t("gmr.unsupported"))


@safe("botón responder", reply=None)
async def _on_button(client, callback_query):
    """«Responder»: pide la respuesta con el campo de texto ya en modo respuesta."""
    if callback_query.from_user.id != _ctx["owner_id"]:
        await callback_query.answer(t("gmr.only_owner"), show_alert=True)
        return
    notice = callback_query.message
    row = await find(notice.chat.id, notice.id)
    if row is None:
        await callback_query.answer(t("gmr.expired"), show_alert=True)
        return
    prompt = await notice.reply_text(t("gmr.prompt"), reply_markup=ForceReply(placeholder=t("gmr.placeholder")))
    await link(notice.chat.id, prompt.id, row["target_chat"], row["target_msg"], row["thread_id"])
    await callback_query.answer()


def register(bot, userbot, owner_id):
    _ctx.update(userbot=userbot, owner_id=owner_id)
    bot.add_handler(MessageHandler(_on_reply, filters.create(_is_mention_reply)))
    bot.add_handler(CallbackQueryHandler(_on_button, filters.regex(r"^gm:")))
