# kitdev/plugins/afk.py

import html
import logging
import re
import time

from pyrogram import filters
from pyrogram.enums import ChatType, ParseMode
from pyrogram.errors import RPCError
from pyrogram.handlers import MessageHandler
from pyrogram.types import ReplyParameters

from kitdev.core import cmdprefix
from kitdev.core import afk, autosend
from kitdev.core.assistant import get_assistant
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.errors import safe
from kitdev.core.i18n import t

log = logging.getLogger("kitdev")

MAX_REASON = 300
AFK_IN_PRIVATE = True  # también responde a los mensajes privados (no solo menciones y respuestas)
AFK_MARK = "\u2063"  # marca invisible: evita que dos userbots AFK se respondan entre sí sin parar
MEDIA_KINDS = ("photo", "video", "animation", "sticker", "video_note")  # lo que se puede usar al responder
CHAT_TYPES = (ChatType.PRIVATE, ChatType.GROUP, ChatType.SUPERGROUP, ChatType.FORUM)
GROUP_NUM = 9  # grupos de manejadores propios: no estorban a los demás plugins

_TAG = re.compile(r"(?<!\w)#afk(?!\w)", re.I)  # "#afk" en un mensaje: no te saca del modo AFK

_last_reply = {}  # (chat, usuario) -> momento de la última respuesta
_own = set()  # (chat, id) de los mensajes que envía el propio AFK
_sending = 0  # >0 mientras se envía una respuesta (sus mensajes salientes no cuentan como "escribiste")
_me_user = None


# ---------- ayudas ----------


def _is_command(text):
    """«.ping», «.afk razón»... pero no «...» ni un «.» suelto (con el prefijo que esté en uso)."""
    return re.match(rf"{re.escape(cmdprefix.current())}\w", text) is not None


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


async def _me(client):
    global _me_user
    if _me_user is None:
        _me_user = getattr(client, "me", None) or await client.get_me()
    return _me_user


def _mention(user):
    name = " ".join(filter(None, [user.first_name, user.last_name])).strip() or str(user.id)
    return f'<a href="tg://user?id={user.id}">{html.escape(name)}</a>'


# ---------- comandos ----------


@cmd("afk", f"Modo AFK: {cmdprefix.current()}afk [razón]. Responde a una foto, video, GIF o sticker para usarlo al responder")
async def afk_cmd(client, message):
    parts = (message.text or "").split(maxsplit=1)
    reason = parts[1].strip()[:MAX_REASON] if len(parts) > 1 else ""
    kind = file_id = None
    if message.reply_to_message:
        found = _media(message.reply_to_message)
        if found:
            kind, file_id = found
    await afk.start(reason, kind, file_id)
    await message.edit_text(t("afk.on", user=_mention(await _me(client))))


@cmd("unafk", "Sale del modo AFK")
async def unafk_cmd(client, message):
    state = await afk.stop()
    if state is None:
        await message.edit_text(t("afk.off_not"))
        return
    await _announce(client, message.chat.id, await _me(client), state, thread=getattr(message, "message_thread_id", None))
    try:
        await message.delete()  # el aviso reemplaza al comando
    except RPCError:
        pass


# ---------- responder a quien te busca ----------


async def _deliver(client, chat_id, kind, file_id, text, options):
    """Envía `text` con la multimedia guardada (si hay). Los mensajes enviados se registran como propios."""
    global _sending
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
            log.warning("AFK: no pude enviar la multimedia (%s), envío solo el texto", e)
            sent.append(await client.send_message(chat_id, text, parse_mode=ParseMode.HTML, **options))
    finally:
        for item in sent:
            _own.add((chat_id, item.id))
            autosend.mark(chat_id, item.id)  # PM Permit tampoco debe contarlo como algo que escribiste tú
        _sending -= 1
    if len(_own) > 300:
        _own.clear()
    return sent


def _options(reply_to, thread):
    options = {}
    if reply_to:
        options["reply_parameters"] = ReplyParameters(message_id=reply_to)
    if thread:
        options["message_thread_id"] = thread
    return options


async def _answer(client, message, state):
    """Responde a quien te busca con la razón y la multimedia guardadas."""
    options = _options(message.id, getattr(message, "message_thread_id", None))
    await _deliver(client, message.chat.id, state["kind"], state["file_id"], _reply_text(state), options)
    await afk.bump()


async def _announce(client, chat_id, user, state, reply_to=None, thread=None):
    """Avisa en el chat que ya no estás AFK: cuánto tiempo fue y, si la tenías, tu razón y tu multimedia."""
    text = t("afk.back", user=_mention(user), ago=_ago(time.time() - state["since"]))
    if state["reason"]:
        text += "\n" + t("afk.back_reason", reason=html.escape(state["reason"]))
    await _deliver(client, chat_id, state["kind"], state["file_id"], text + AFK_MARK, _options(reply_to, thread))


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
    wait = afk.cooldown()
    if now - _last_reply.get(key, 0) < wait:
        return
    _last_reply[key] = now
    if len(_last_reply) > 500:
        for old in [k for k, ts in _last_reply.items() if now - ts > wait]:
            _last_reply.pop(old, None)
    try:
        await _answer(client, message, state)
    except RPCError as e:
        log.debug("AFK: no pude responder en %s: %s", message.chat.id, e)


@safe("AFK", reply=None)
async def _on_outgoing(client, message):
    """Si escribes algo en cualquier chat, sales del modo AFK y lo anuncia ahí (tiempo, razón y multimedia)."""
    if _sending or afk.state() is None or message.service:
        return
    if (message.chat.id, message.id) in _own or autosend.is_auto(message.chat.id, message.id):
        return  # respuesta del propio AFK o aviso de PM Permit
    text = message.text or message.caption or ""
    if AFK_MARK in text or _is_command(text) or _TAG.search(text):
        return  # un comando, o un mensaje con #afk, no cuenta como escribir
    token, _ = await get_assistant(client)
    if token and message.chat.id == int(token.split(":")[0]):
        return  # lo que le escribes al asistente (ajustes, textos, números) tampoco
    state = await afk.stop()
    if state is None:
        return
    await _announce(
        client, message.chat.id, await _me(client), state,
        reply_to=message.id, thread=getattr(message, "message_thread_id", None),
    )


_handlers = [
    MessageHandler(_on_incoming, filters.incoming & ~filters.me),
    MessageHandler(_on_outgoing, filters.outgoing),
]
for _handler in _handlers:
    app.add_handler(_handler, group=GROUP_NUM)
    HANDLERS.setdefault(__name__, []).append(_handler)
