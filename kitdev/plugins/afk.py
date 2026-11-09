# kitdev/plugins/afk.py

import html
import logging
import time

from pyrogram import filters
from pyrogram.enums import ChatType, ParseMode
from pyrogram.errors import RPCError
from pyrogram.handlers import MessageHandler
from pyrogram.types import ReplyParameters

from kitdev.config import PREFIX
from kitdev.core import afk
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.errors import safe
from kitdev.core.i18n import t

log = logging.getLogger("kitdev")

MAX_REASON = 300
COOLDOWN = 600  # segundos antes de volver a responderle a la misma persona en el mismo chat
AFK_IN_PRIVATE = True  # también responde a los mensajes privados (no solo menciones y respuestas)
AFK_MARK = "\u2063"  # marca invisible: evita que dos userbots AFK se respondan entre sí sin parar
MEDIA_KINDS = ("photo", "video", "animation", "sticker", "video_note")  # lo que se puede usar al responder
CHAT_TYPES = (ChatType.PRIVATE, ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM)
GROUP_NUM = 9  # grupos de manejadores propios: no estorban a los demás plugins

_last_reply = {}  # (chat, usuario) -> momento de la última respuesta
_own = set()  # (chat, id) de los mensajes que envía el propio AFK
_sending = 0  # >0 mientras se envía una respuesta (sus mensajes salientes no cuentan como "escribiste")
_me_id = None


# ---------- ayudas ----------


def _media(message):
    """(tipo, file_id) de la foto, video, GIF, sticker o nota de video del mensaje; None si no tiene."""
    for kind in MEDIA_KINDS:
        media = getattr(message, kind, None)
        if media:
            return kind, media.file_id
    return None


def _ago(seconds):
    minutes = int(seconds // 60)
    if minutes < 1:
        return t("afk.just_now")
    days, rest = divmod(minutes, 1440)
    hours, minutes = divmod(rest, 60)
    parts = []
    if days:
        parts.append(f"{days} d")
    if hours:
        parts.append(f"{hours} h")
    if minutes and not days:
        parts.append(f"{minutes} min")
    return " ".join(parts)


def _reply_text(state):
    ago = _ago(time.time() - state["since"])
    if state["reason"]:
        text = t("afk.reply_reason", ago=ago, reason=html.escape(state["reason"]))
    else:
        text = t("afk.reply_plain", ago=ago)
    return text + AFK_MARK


async def _my_id(client):
    global _me_id
    if _me_id is None:
        _me_id = (getattr(client, "me", None) or await client.get_me()).id
    return _me_id


# ---------- comandos ----------


@cmd("afk", f"Modo AFK: {PREFIX}afk [razón]. Responde a una foto, video, GIF o sticker para usarlo al responder")
async def afk_cmd(client, message):
    parts = (message.text or "").split(maxsplit=1)
    reason = parts[1].strip()[:MAX_REASON] if len(parts) > 1 else ""
    kind = file_id = None
    ignored = False
    if message.reply_to_message:
        found = _media(message.reply_to_message)
        if found:
            kind, file_id = found
        else:
            ignored = True
    afk.start(reason, kind, file_id)
    lines = [
        t("afk.on"),
        t("afk.on_reason", reason=html.escape(reason)) if reason else t("afk.on_no_reason"),
        t("afk.on_media", media=t(f"afk.media.{kind}")) if kind else t("afk.on_no_media"),
    ]
    if ignored:
        lines.append(t("afk.media_ignored"))
    lines += ["", t("afk.on_hint", prefix=PREFIX)]
    await message.edit_text("\n".join(lines))


@cmd("unafk", "Sale del modo AFK")
async def unafk_cmd(client, message):
    state = afk.stop()
    if state is None:
        await message.edit_text(t("afk.off_not"))
        return
    await message.edit_text(t("afk.off", ago=_ago(time.time() - state["since"]), count=state["replies"]))


# ---------- responder a quien te busca ----------


async def _answer(client, message, state):
    """Responde con la razón y la multimedia guardadas. Registra los mensajes enviados como propios."""
    global _sending
    text = _reply_text(state)
    options = {"reply_parameters": ReplyParameters(message_id=message.id)}
    if getattr(message, "message_thread_id", None):
        options["message_thread_id"] = message.message_thread_id
    chat_id = message.chat.id
    kind, file_id = state["kind"], state["file_id"]
    sent = []
    _sending += 1
    try:
        try:
            if kind in ("photo", "video", "animation"):
                send = {"photo": client.send_photo, "video": client.send_video, "animation": client.send_animation}[kind]
                sent.append(await send(chat_id, file_id, caption=text, parse_mode=ParseMode.HTML, **options))
            elif kind in ("sticker", "video_note"):
                send = client.send_sticker if kind == "sticker" else client.send_video_note
                sent.append(await send(chat_id, file_id, **options))  # no admiten pie: el texto va aparte
                sent.append(await client.send_message(chat_id, text, parse_mode=ParseMode.HTML, **options))
            else:
                sent.append(await client.send_message(chat_id, text, parse_mode=ParseMode.HTML, **options))
        except RPCError as e:
            if not kind or sent:
                raise
            log.warning("AFK: no pude enviar la multimedia (%s), respondo solo con texto", e)
            sent.append(await client.send_message(chat_id, text, parse_mode=ParseMode.HTML, **options))
    finally:
        for item in sent:
            _own.add((chat_id, item.id))
        _sending -= 1
    if len(_own) > 300:
        _own.clear()
    afk.bump()


@safe("AFK", reply=None)
async def _on_incoming(client, message):
    state = afk.state()
    user = message.from_user
    if state is None or user is None or user.is_bot or user.is_self or getattr(user, "is_support", False):
        return
    if message.chat.type not in CHAT_TYPES or message.service:
        return
    if AFK_MARK in (message.text or message.caption or ""):
        return  # lo escribió otro userbot AFK
    private = message.chat.type == ChatType.PRIVATE
    reply = message.reply_to_message
    to_me = message.mentioned or bool(reply and reply.from_user and reply.from_user.is_self)
    if not (to_me or (private and AFK_IN_PRIVATE)):
        return
    key = (message.chat.id, user.id)
    now = time.time()
    if now - _last_reply.get(key, 0) < COOLDOWN:
        return
    _last_reply[key] = now
    if len(_last_reply) > 500:
        for old in [k for k, ts in _last_reply.items() if now - ts > COOLDOWN]:
            _last_reply.pop(old, None)
    try:
        await _answer(client, message, state)
    except RPCError as e:
        log.debug("AFK: no pude responder en %s: %s", message.chat.id, e)


@safe("AFK", reply=None)
async def _on_outgoing(client, message):
    """Si escribes algo (que no sea un comando), sales del modo AFK y te avisa en Mensajes guardados."""
    if _sending or afk.state() is None or message.service:
        return
    if (message.chat.id, message.id) in _own:
        return
    text = message.text or message.caption or ""
    if text.startswith(PREFIX) or AFK_MARK in text:
        return
    me = await _my_id(client)
    if message.chat.id == me:
        return  # tus Mensajes guardados no cuentan
    state = afk.stop()
    if state is None:
        return
    await client.send_message(
        me, t("afk.auto_off", ago=_ago(time.time() - state["since"]), count=state["replies"])
    )


_handlers = [
    MessageHandler(_on_incoming, filters.incoming & ~filters.me),
    MessageHandler(_on_outgoing, filters.outgoing),
]
for _handler in _handlers:
    app.add_handler(_handler, group=GROUP_NUM)
    HANDLERS.setdefault(__name__, []).append(_handler)
