# kitdev/plugins/snips.py

import re

from pyrogram import filters
from pyrogram.enums import ParseMode
from pyrogram.handlers import MessageHandler
from pyrogram.types import (
    InputMediaAudio,
    InputMediaDocument,
    InputMediaPhoto,
    InputMediaVideo,
    ReplyParameters,
)

from kitdev.core import cmdprefix
from kitdev.core import snips
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.errors import safe
from kitdev.core.i18n import t

# $nombre  o  $snip nombre
TRIGGER = r"^\$(?:snip\s+)?([\w-]{1,32})$"

# Orden importa: un GIF es "animation", no "document"
MEDIA = ("sticker", "animation", "photo", "video", "video_note", "voice", "audio", "document")
LIST_LIMIT = 3800  # Telegram permite 4096 caracteres por mensaje

ALBUM_MEDIA = {
    "photo": InputMediaPhoto,
    "video": InputMediaVideo,
    "document": InputMediaDocument,
    "audio": InputMediaAudio,
}


def _label(kind, count=1):
    return t(f"snips.kind.{kind}", count=count)


async def _album(client, message):
    """Archivos de un álbum de Telegram como [{"kind", "file_id"}] y su pie de foto. None si no es un álbum."""
    if not message.media_group_id:
        return None
    items, caption = [], ""
    for part in await client.get_media_group(message.chat.id, message.id):
        for kind in ALBUM_MEDIA:
            media = getattr(part, kind, None)
            if media:
                items.append({"kind": kind, "file_id": media.file_id})
                break
        if not caption and part.caption:
            caption = part.caption.html
    return (items, caption) if items else None


def _single_item(message):
    """Un solo archivo apto para álbum: ([{"kind", "file_id"}], pie de foto). None si no sirve."""
    for kind in ALBUM_MEDIA:
        media = getattr(message, kind, None)
        if media:
            return [{"kind": kind, "file_id": media.file_id}], (message.caption.html if message.caption else "")
    return None


def _extract(message):
    """Devuelve (tipo, texto, file_id) de un mensaje, o None si no se puede guardar."""
    for kind in MEDIA:
        media = getattr(message, kind, None)
        if media:
            caption = message.caption.html if message.caption else ""
            return kind, caption, media.file_id
    if message.text:
        return "text", message.text.html, None
    return None


@cmd("snip", f"Guarda un snip ({cmdprefix.current()}snip nombre); se envía con $nombre")
async def snip_cmd(client, message):
    args = message.command[1:]
    if not args:
        await message.edit_text(t("snips.usage", prefix=cmdprefix.current()))
        return
    name = snips.clean_name(args[0])
    if not name:
        await message.edit_text(t("snips.bad_name"))
        return
    reply = message.reply_to_message
    if reply:
        album = await _album(client, reply)
        if album and len(album[0]) > 1:  # respondiste a un álbum: se guardan todos sus archivos
            items, caption = album
            if not snips.compatible(items):
                await message.edit_text(t("snips.add_incompatible"))
                return
            is_new = await snips.save(name, "album", caption, None, items)
            key = "snips.saved" if is_new else "snips.updated"
            await message.edit_text(t(key, name=name, kind=_label("album", len(items))))
            return
        data = _extract(reply)
        if not data:
            await message.edit_text(t("snips.unsupported"))
            return
    else:
        parts = message.text.html.split(None, 2)  # comando, nombre, resto (con formato)
        if len(parts) < 3:
            await message.edit_text(t("snips.usage", prefix=cmdprefix.current()))
            return
        data = ("text", parts[2], None)
    is_new = await snips.save(name, *data)
    key = "snips.saved" if is_new else "snips.updated"
    await message.edit_text(t(key, name=name, kind=_label(data[0])))


@cmd("snipadd", f"Agrega archivos a un snip: responde a un archivo con {cmdprefix.current()}snipadd nombre")
async def snipadd_cmd(client, message):
    args = message.command[1:]
    name = snips.clean_name(args[0]) if args else None
    reply = message.reply_to_message
    if not name or not reply:
        await message.edit_text(t("snips.add_usage", prefix=cmdprefix.current()))
        return
    found = await _album(client, reply) or _single_item(reply)
    if not found:
        await message.edit_text(t("snips.add_unsupported"))
        return
    items, caption = found
    status, total = await snips.add_items(name, items, caption)
    if status == "ok":
        await message.edit_text(t("snips.added", name=name, count=total))
    elif status == "missing":
        await message.edit_text(t("snips.not_found", name=name))
    elif status == "too_many":
        await message.edit_text(t("snips.add_too_many", max=snips.MAX_ALBUM))
    else:
        await message.edit_text(t("snips.add_incompatible"))


@cmd("snips", "Lista los snips guardados")
async def snips_cmd(client, message):
    items = await snips.all_snips()
    if not items:
        await message.edit_text(t("snips.empty", prefix=cmdprefix.current()))
        return
    lines = [t("snips.list_title", count=len(items))]
    size = len(lines[0])
    for shown, (name, kind, count) in enumerate(items):
        line = f"• `${name}` · {_label(kind, count)}"
        if size + len(line) > LIST_LIMIT:
            lines.append(t("snips.more", count=len(items) - shown))
            break
        lines.append(line)
        size += len(line) + 1
    await message.edit_text("\n".join(lines))


@cmd("delsnip", f"Elimina un snip ({cmdprefix.current()}delsnip nombre)")
async def delsnip_cmd(client, message):
    name = snips.clean_name(message.command[1]) if len(message.command) > 1 else None
    if not name:
        await message.edit_text(t("snips.del_usage", prefix=cmdprefix.current()))
        return
    if await snips.delete(name):
        await message.edit_text(t("snips.deleted", name=name))
    else:
        await message.edit_text(t("snips.not_found", name=name))


async def send_snip(client, message):
    """Con $nombre envía el snip y borra tu mensaje. Si el snip no existe, no toca nada."""
    found = re.match(TRIGGER, (message.text or "").strip())
    snip = await snips.get(snips.clean_name(found.group(1))) if found else None
    if not snip:
        return
    options = {}
    if message.reply_to_message:
        options["reply_parameters"] = ReplyParameters(message_id=message.reply_to_message.id)
    if getattr(message, "message_thread_id", None):
        options["message_thread_id"] = message.message_thread_id
    if snip["kind"] == "text":
        await client.send_message(
            message.chat.id, snip["text"], parse_mode=ParseMode.HTML, **options
        )
    elif snip["kind"] == "album":
        media = []
        for index, item in enumerate(snip["items"]):
            extra = {"caption": snip["text"], "parse_mode": ParseMode.HTML} if index == 0 and snip["text"] else {}
            media.append(ALBUM_MEDIA[item["kind"]](item["file_id"], **extra))
        await client.send_media_group(message.chat.id, media, **options)
    else:
        await client.send_cached_media(
            message.chat.id,
            snip["file_id"],
            caption=snip["text"],
            parse_mode=ParseMode.HTML,
            **options,
        )
    try:
        await message.delete()
    except Exception:
        pass  # el snip ya se envió; que no se pueda borrar el $nombre no es grave


# Manejador del $nombre: se registra aparte porque no es un comando con prefijo
_handler = MessageHandler(
    safe("$snip", reply="edit")(send_snip),
    filters.me & filters.text & filters.regex(TRIGGER),
)
app.add_handler(_handler)
HANDLERS.setdefault(__name__, []).append(_handler)
