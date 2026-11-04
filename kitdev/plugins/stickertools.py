# kitdev/plugins/stickertools.py

import asyncio
import html
import random
from pathlib import Path

from pyrogram import raw
from pyrogram.errors import (
    PackShortNameOccupied,
    ShortNameOccupied,
    StickerEmojiInvalid,
    StickerpackStickersTooMuch,
    StickersetInvalid,
    StickersTooMuch,
)
from pyrogram.types import LinkPreviewOptions, ReplyParameters

from kitdev.config import PREFIX
from kitdev.core import db, stickers
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t
from kitdev.core.stickers import StickerError

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
DEFAULT_EMOJI = "🤔"
MAX_PACKS = 5  # cuántos paquetes seguidos se prueban si el actual está lleno
USER_ERRORS = {"no_pillow", "no_ffmpeg", "bad_image", "bad_tgs", "too_big", "nothing_to_destroy"}


def _classify(reply):
    """Qué es el mensaje: ("animated" | "video" | "static", ¿ya es un sticker?) o None."""
    if reply is None:
        return None
    if reply.sticker:
        sticker = reply.sticker
        kind = "animated" if sticker.is_animated else "video" if sticker.is_video else "static"
        return kind, True
    if reply.photo:
        return "static", False
    if reply.animation or reply.video:
        return "video", False
    document = reply.document
    if document and (document.mime_type or "").startswith("image/"):
        return "static", False
    return None


def _error_text(error):
    name = str(error)
    if name in USER_ERRORS:
        return t(f"stickers.e_{name}")
    return t("stickers.failed", error=html.escape(name.replace("ffmpeg:", "")[:150]))


async def _prepare(reply, workdir, kind, is_sticker, tiny=False):
    """Descarga el medio y lo deja listo como sticker. Devuelve la ruta del archivo final."""
    source = Path(workdir) / ("in" + stickers.EXT[kind] if is_sticker else "in")
    downloaded = await reply.download(file_name=str(source))
    if not downloaded:
        raise StickerError("bad_image")
    source = Path(downloaded)
    out = Path(workdir) / ("out" + stickers.EXT[kind])
    if kind == "animated":
        if not tiny:
            return source  # un .tgs ya es un sticker válido
        data = stickers.lottie_tiny(stickers.read_tgs(source))
        stickers.write_tgs(data, out)
    elif kind == "video":
        if is_sticker and not tiny:
            return source
        await stickers.video_webm(source, out, tiny=tiny)
    else:
        if is_sticker and not tiny:
            return source
        await asyncio.to_thread(stickers.static_webp, source, out, tiny)
    return out


def _reply_to(message):
    reply = message.reply_to_message
    return ReplyParameters(message_id=reply.id) if reply else None


# ---------- .destroy ----------


async def _destroy(client, message):
    reply = message.reply_to_message
    info = _classify(reply)
    if info is None or info != ("animated", True):
        await message.edit_text(t("stickers.need_animated"))
        return
    await message.edit_text(t("stickers.working"))
    with stickers.new_workdir() as workdir:
        try:
            source = await _prepare(reply, workdir, "animated", True)
            data = stickers.lottie_destroy(stickers.read_tgs(source), random.Random())
            out = Path(workdir) / "destroyed.tgs"
            stickers.write_tgs(data, out)
        except StickerError as e:
            await message.edit_text(_error_text(e))
            return
        await client.send_sticker(message.chat.id, str(out), reply_parameters=_reply_to(message))
    await message.delete()


@cmd("destroy", "Destruye un sticker animado (lo desordena)")
async def destroy(client, message):
    await _destroy(client, message)


@cmd("destruir", "Destruye un sticker animado (lo desordena)")
async def destruir(client, message):
    await _destroy(client, message)


# ---------- .tiny ----------


@cmd("tiny", "Crea un sticker pequeño a partir de un sticker, foto, GIF o video")
async def tiny(client, message):
    reply = message.reply_to_message
    info = _classify(reply)
    if info is None:
        await message.edit_text(t("stickers.unsupported"))
        return
    kind, is_sticker = info
    await message.edit_text(t("stickers.working"))
    with stickers.new_workdir() as workdir:
        try:
            out = await _prepare(reply, workdir, kind, is_sticker, tiny=True)
        except StickerError as e:
            await message.edit_text(_error_text(e))
            return
        await client.send_sticker(message.chat.id, str(out), reply_parameters=_reply_to(message))
    await message.delete()


# ---------- .kang ----------


def _parse_args(message):
    """.kang [emoji] [número de paquete]"""
    emoji, number = None, None
    for token in message.command[1:]:
        if token.isdigit() and number is None:
            number = int(token)
        elif not token.isascii() and emoji is None:
            emoji = token[:8]
    return emoji, number


def _pack_names(user, kind, number):
    short = f"kd{user.id}_{kind}_{number}"
    name = " ".join(filter(None, [user.first_name, user.last_name])) or str(user.id)
    title = t("kang.title", name=name, kind=t(f"kang.kind_{kind}"), n=number)[:64]
    return short, title


async def _upload(client, path, kind):
    """Sube el archivo y devuelve el documento listo para el paquete."""
    file = await client.save_file(str(path))
    media = await client.invoke(
        raw.functions.messages.UploadMedia(
            peer=raw.types.InputPeerSelf(),
            media=raw.types.InputMediaUploadedDocument(
                file=file,
                mime_type=stickers.MIME[kind],
                attributes=[raw.types.DocumentAttributeFilename(file_name=Path(path).name)],
            ),
        )
    )
    document = media.document
    return raw.types.InputDocument(
        id=document.id, access_hash=document.access_hash, file_reference=document.file_reference
    )


async def add_to_pack(client, user, kind, path, emoji, number=None):
    """Agrega el sticker a tu paquete (lo crea si no existe). Devuelve (short, title, número, creado)."""
    explicit = number is not None
    number = number or int(db.get_key(f"kang_{kind}", 1) or 1)
    document = await _upload(client, path, kind)
    item = raw.types.InputStickerSetItem(document=document, emoji=emoji)
    for _ in range(1 if explicit else MAX_PACKS):
        short, title = _pack_names(user, kind, number)
        try:
            await client.invoke(
                raw.functions.stickers.AddStickerToSet(
                    stickerset=raw.types.InputStickerSetShortName(short_name=short), sticker=item
                )
            )
            created = False
        except StickersetInvalid:  # ese paquete no existe todavía
            await client.invoke(
                raw.functions.stickers.CreateStickerSet(
                    user_id=raw.types.InputUserSelf(), title=title, short_name=short, stickers=[item]
                )
            )
            created = True
        except (StickersTooMuch, StickerpackStickersTooMuch):
            if explicit:
                raise
            number += 1
            continue
        db.set_key(f"kang_{kind}", str(number))
        return short, title, number, created
    raise StickersTooMuch()


@cmd("kang", "Agrega un sticker, foto o video a tu paquete de stickers")
async def kang(client, message):
    reply = message.reply_to_message
    info = _classify(reply)
    if info is None:
        await message.edit_text(t("stickers.unsupported"))
        return
    kind, is_sticker = info
    emoji, number = _parse_args(message)
    emoji = emoji or (reply.sticker.emoji if reply.sticker and reply.sticker.emoji else DEFAULT_EMOJI)
    await message.edit_text(t("stickers.working"))
    with stickers.new_workdir() as workdir:
        try:
            path = await _prepare(reply, workdir, kind, is_sticker)
            user = await client.get_me()
            short, title, number, created = await add_to_pack(client, user, kind, path, emoji, number)
        except StickerError as e:
            await message.edit_text(_error_text(e))
            return
        except StickerEmojiInvalid:
            await message.edit_text(t("kang.bad_emoji"))
            return
        except (StickersTooMuch, StickerpackStickersTooMuch):
            await message.edit_text(t("kang.full", next=(number or 1) + 1, prefix=PREFIX))
            return
        except (ShortNameOccupied, PackShortNameOccupied):
            await message.edit_text(t("kang.occupied"))
            return
    link = f"https://t.me/addstickers/{short}"
    key = "kang.created" if created else "kang.done"
    await message.edit_text(
        t(key, emoji=html.escape(emoji), link=link, title=html.escape(title)),
        link_preview_options=NO_PREVIEW,
    )
