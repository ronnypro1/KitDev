# kitdev/plugins/snips.py

import logging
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

log = logging.getLogger("kitdev")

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


def _source(message, own):
    """De dónde sale un archivo, para poder pedirlo otra vez cuando caduque su referencia."""
    return {"chat": message.chat.id, "msg": message.id, **({"own": 1} if own else {})}


async def _keep(client, message):
    """Copia el mensaje a tus Mensajes guardados, donde el archivo seguirá existiendo, y devuelve (mensaje, es_copia).

    Si no se puede copiar (un chat con el reenvío restringido, por ejemplo), se usa el mensaje original.
    """
    try:
        copy = await client.copy_message("me", message.chat.id, message.id)
        if copy:
            return copy, True
    except Exception as e:
        log.debug("Snips: no pude copiar el mensaje a Mensajes guardados: %s", e)
    return message, False


async def _album(client, message):
    """Archivos de un álbum de Telegram como [{"kind", "file_id", "chat", "msg"}] y su pie de foto. None si no es un álbum."""
    if not message.media_group_id:
        return None
    own = True
    try:
        parts = await client.copy_media_group("me", message.chat.id, message.id)
    except Exception as e:
        log.debug("Snips: no pude copiar el álbum a Mensajes guardados: %s", e)
        parts, own = None, False
    if not parts:
        parts, own = await client.get_media_group(message.chat.id, message.id), False
    items, caption = [], ""
    for part in parts:
        for kind in ALBUM_MEDIA:
            media = getattr(part, kind, None)
            if media:
                items.append({"kind": kind, "file_id": media.file_id, **_source(part, own)})
                break
        if not caption and part.caption:
            caption = part.caption.html
    return (items, caption) if items else None


async def _single_item(client, message):
    """Un solo archivo apto para álbum: ([{"kind", "file_id", ...}], pie de foto). None si no sirve."""
    for kind in ALBUM_MEDIA:
        if getattr(message, kind, None):
            kept, own = await _keep(client, message)
            media = getattr(kept, kind)
            return [{"kind": kind, "file_id": media.file_id, **_source(kept, own)}], (message.caption.html if message.caption else "")
    return None


async def _extract(client, message):
    """Devuelve (tipo, texto, file_id, origen) de un mensaje, o None si no se puede guardar."""
    for kind in MEDIA:
        if getattr(message, kind, None):
            caption = message.caption.html if message.caption else ""
            kept, own = await _keep(client, message)
            return kind, caption, getattr(kept, kind).file_id, _source(kept, own)
    if message.text:
        return "text", message.text.html, None, None
    return None


def _stale(error):
    """¿Telegram dice que la referencia del archivo caducó (o no vale)? Es lo que se arregla pidiendo el mensaje otra vez."""
    return str(getattr(error, "ID", "") or "").startswith("FILE_REFERENCE")


async def _forget(client, items):
    """Borra de tus Mensajes guardados las copias que hizo KitDev para este snip (solo las suyas)."""
    ids = [item["msg"] for item in items or [] if item.get("own") and "msg" in item]
    if ids:
        try:
            await client.delete_messages("me", ids)
        except Exception as e:
            log.debug("Snips: no pude borrar las copias de Mensajes guardados: %s", e)


async def _refresh(client, name, snip):
    """Vuelve a pedir los mensajes de donde salieron los archivos y renueva sus referencias. None si no se puede."""
    entries = snip["items"]
    if not entries or not all("chat" in e and "msg" in e for e in entries):
        return None  # un snip guardado antes de esta versión: no sabemos de dónde salió
    wanted = {}
    for entry in entries:
        wanted.setdefault(entry["chat"], set()).add(entry["msg"])
    found = {}
    for chat, ids in wanted.items():
        try:
            messages = await client.get_messages(chat, sorted(ids))
        except Exception as e:
            log.debug("Snips: no pude volver a pedir los mensajes de %s: %s", name, e)
            return None
        for message in messages if isinstance(messages, list) else [messages]:
            if message and not getattr(message, "empty", False):
                found[(chat, message.id)] = message
    renewed = []
    for entry in entries:
        message = found.get((entry["chat"], entry["msg"]))
        media = getattr(message, entry["kind"], None) if message else None
        if not media:
            return None
        renewed.append({**entry, "file_id": media.file_id})
    await snips.set_files(name, snip["kind"], renewed)
    return {**snip, "items": renewed, "file_id": renewed[0]["file_id"] if snip["kind"] != "album" else None}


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
                await _forget(client, items)  # las copias que acabamos de hacer ya no hacen falta
                await message.edit_text(t("snips.add_incompatible"))
                return
            old = await snips.get(name)
            is_new = await snips.save(name, "album", caption, None, items)
            await _forget(client, old["items"] if old else None)  # y las del snip al que sustituye
            key = "snips.saved" if is_new else "snips.updated"
            await message.edit_text(t(key, name=name, kind=_label("album", len(items))))
            return
        data = await _extract(client, reply)
        if not data:
            await message.edit_text(t("snips.unsupported"))
            return
    else:
        parts = message.text.html.split(None, 2)  # comando, nombre, resto (con formato)
        if len(parts) < 3:
            await message.edit_text(t("snips.usage", prefix=cmdprefix.current()))
            return
        data = ("text", parts[2], None, None)
    old = await snips.get(name)
    is_new = await snips.save(name, data[0], data[1], data[2], source=data[3])
    await _forget(client, old["items"] if old else None)  # las copias del snip al que sustituye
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
    found = await _album(client, reply) or await _single_item(client, reply)
    if not found:
        await message.edit_text(t("snips.add_unsupported"))
        return
    items, caption = found
    status, total = await snips.add_items(name, items, caption)
    if status != "ok":
        await _forget(client, items)  # no se añadió: las copias que acabamos de hacer sobran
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
    old = await snips.get(name)
    if await snips.delete(name):
        await _forget(client, old["items"] if old else None)
        await message.edit_text(t("snips.deleted", name=name))
    else:
        await message.edit_text(t("snips.not_found", name=name))


async def _deliver(client, chat_id, snip, options):
    if snip["kind"] == "text":
        await client.send_message(chat_id, snip["text"], parse_mode=ParseMode.HTML, **options)
    elif snip["kind"] == "album":
        media = []
        for index, item in enumerate(snip["items"]):
            extra = {"caption": snip["text"], "parse_mode": ParseMode.HTML} if index == 0 and snip["text"] else {}
            media.append(ALBUM_MEDIA[item["kind"]](item["file_id"], **extra))
        await client.send_media_group(chat_id, media, **options)
    else:
        await client.send_cached_media(
            chat_id,
            snip["file_id"],
            caption=snip["text"],
            parse_mode=ParseMode.HTML,
            **options,
        )


async def send_snip(client, message):
    """Con $nombre envía el snip y borra tu mensaje. Si el snip no existe, no toca nada.

    Si Telegram dice que la referencia de un archivo caducó, se vuelve a pedir el mensaje de donde salió, se guardan las
    referencias nuevas y se reintenta una vez.
    """
    found = re.match(TRIGGER, (message.text or "").strip())
    name = snips.clean_name(found.group(1)) if found else None
    snip = await snips.get(name) if name else None
    if not snip:
        return
    options = {}
    if message.reply_to_message:
        options["reply_parameters"] = ReplyParameters(message_id=message.reply_to_message.id)
    if getattr(message, "message_thread_id", None):
        options["message_thread_id"] = message.message_thread_id
    try:
        await _deliver(client, message.chat.id, snip, options)
    except Exception as e:
        if not _stale(e):
            raise
        fresh = await _refresh(client, name, snip)
        if not fresh:
            has_origin = bool(snip["items"]) and all("msg" in item for item in snip["items"])
            await message.edit_text(t("snips.gone" if has_origin else "snips.old", name=name, prefix=cmdprefix.current()))
            return
        try:
            await _deliver(client, message.chat.id, fresh, options)
        except Exception as e2:
            if not _stale(e2):
                raise
            await message.edit_text(t("snips.gone", name=name, prefix=cmdprefix.current()))
            return
    try:
        await message.delete()
    except Exception:
        pass  # el snip ya se envió; que no se pueda borrar el $nombre no es grave


_send = safe("$snip", reply="edit")(send_snip)


async def send_for_sudo(client, message, sudo_message):
    """`$nombre` escrito por una persona con sudo y permiso (core/sudo.py): se envía con tu cuenta. Devuelve True si
    había un snip con ese nombre; si no, no toca nada. Los avisos se responden y su `$nombre` se borra si se puede."""
    found = re.match(TRIGGER, (message.text or "").strip())
    name = snips.clean_name(found.group(1)) if found else None
    if not name or not await snips.get(name):
        return False
    await _send(client, sudo_message)
    return True


# Manejador del $nombre: se registra aparte porque no es un comando con prefijo
_handler = MessageHandler(
    _send,
    filters.me & filters.text & filters.regex(TRIGGER),
)
app.add_handler(_handler)
HANDLERS.setdefault(__name__, []).append(_handler)
