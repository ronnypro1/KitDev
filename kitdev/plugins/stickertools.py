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
    StickerInvalid,
    StickerpackStickersTooMuch,
    StickersetInvalid,
    StickersTooMuch,
)
from pyrogram.file_id import FileId
from pyrogram.types import LinkPreviewOptions, ReplyParameters

from kitdev.config import PREFIX
from kitdev.core import db, stickerpacks, stickers
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t
from kitdev.core.stickers import StickerError

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
DEFAULT_EMOJI = "🤔"
MAX_PACKS = 5  # cuántos paquetes seguidos se prueban si el actual está lleno
MAX_EMOJIS = 50  # emojis premium que se roban de un mismo mensaje
USER_ERRORS = {
    "no_pillow", "no_ffmpeg", "no_lottie", "bad_image", "bad_tgs", "too_big", "timeout",
    "nothing_to_destroy", "emoji_static_only",
}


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
    return t("stickers.failed", error=html.escape(name.split(":", 1)[-1][:150]))


async def _prepare(reply, workdir, kind, is_sticker, tiny=False, emoji=False):
    """Descarga el medio y lo deja listo como sticker. Devuelve la ruta del archivo final."""
    source = Path(workdir) / ("in" + stickers.EXT[kind] if is_sticker else "in")
    downloaded = await reply.download(file_name=str(source))
    if not downloaded:
        raise StickerError("bad_image")
    source = Path(downloaded)
    out = Path(workdir) / ("out" + stickers.EXT[kind])
    if emoji:  # emoji personalizado: solo se convierten imágenes (100x100)
        if kind != "static":
            raise StickerError("emoji_static_only")
        await asyncio.to_thread(
            stickers.static_webp, source, out, False, stickers.EMOJI_SIZE, stickers.MAX_EMOJI, True
        )
        return out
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


def _kind_of(sticker):
    return "animated" if sticker.is_animated else "video" if sticker.is_video else "static"


def _input_document(file_id):
    decoded = FileId.decode(file_id)
    return raw.types.InputDocument(
        id=decoded.media_id, access_hash=decoded.access_hash, file_reference=decoded.file_reference
    )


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


# ---------- .tiny y .tosticker ----------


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


@cmd("tosticker", "Convierte una foto o video en sticker y lo envía (sin agregarlo a tu paquete)")
async def tosticker(client, message):
    reply = message.reply_to_message
    info = _classify(reply)
    if info is None:
        await message.edit_text(t("stickers.unsupported"))
        return
    kind, is_sticker = info
    if is_sticker:
        await message.edit_text(t("stickers.already"))
        return
    await message.edit_text(t("stickers.working"))
    with stickers.new_workdir() as workdir:
        try:
            out = await _prepare(reply, workdir, kind, False)
        except StickerError as e:
            await message.edit_text(_error_text(e))
            return
        await client.send_sticker(message.chat.id, str(out), reply_parameters=_reply_to(message))
    await message.delete()


# ---------- .toimg / .getsticker ----------


async def _toimg(client, message):
    reply = message.reply_to_message
    if reply is None or not reply.sticker:
        await message.edit_text(t("stickers.need_sticker"))
        return
    kind = _kind_of(reply.sticker)
    await message.edit_text(t("stickers.working"))
    with stickers.new_workdir() as workdir:
        source = Path(workdir) / ("in" + stickers.EXT[kind])
        try:
            downloaded = await reply.download(file_name=str(source))
            if not downloaded:
                raise StickerError("bad_image")
            if kind == "static":
                out = Path(workdir) / "sticker.png"
                await asyncio.to_thread(stickers.webp_to_png, downloaded, out)
                await client.send_document(message.chat.id, str(out), reply_parameters=_reply_to(message))
            else:
                out = Path(workdir) / "sticker.gif"
                convert = stickers.tgs_to_gif if kind == "animated" else stickers.video_to_gif
                await convert(downloaded, out)
                await client.send_animation(message.chat.id, str(out), reply_parameters=_reply_to(message))
        except StickerError as e:
            await message.edit_text(_error_text(e))
            return
    await message.delete()


@cmd("toimg", "Convierte un sticker a imagen PNG o a GIF")
async def toimg(client, message):
    await _toimg(client, message)


@cmd("getsticker", "Convierte un sticker a imagen PNG o a GIF")
async def getsticker(client, message):
    await _toimg(client, message)


# ---------- .kang ----------


def _parse_args(message):
    """.kang [emoji] [número] [emoji]  (la palabra "emoji" manda el sticker a un paquete de emojis)"""
    emoji, number, as_emoji = None, None, False
    for token in message.command[1:]:
        if token.lower() in ("emoji", "emojis"):
            as_emoji = True
        elif token.isdigit() and number is None:
            number = int(token)
        elif not token.isascii() and emoji is None:
            emoji = token[:8]
    return emoji, number, as_emoji


def _pack_names(user, group, number):
    short = f"kd{user.id}_{group}_{number}"
    name = " ".join(filter(None, [user.first_name, user.last_name])) or str(user.id)
    title = t("kang.title", name=name, kind=t(f"kang.kind_{group}"), n=number)[:64]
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


async def add_to_pack(client, user, kind, path, emoji, number=None, emoji_pack=False):
    """Agrega el sticker a tu paquete (lo crea si no existe). Devuelve (short, title, número, creado)."""
    group = f"emoji_{kind}" if emoji_pack else kind
    explicit = number is not None
    number = number or int(db.get_key(f"kang_{group}", 1) or 1)
    document = await _upload(client, path, kind)
    item = raw.types.InputStickerSetItem(document=document, emoji=emoji)
    for _ in range(1 if explicit else MAX_PACKS):
        short, title = _pack_names(user, group, number)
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
                    user_id=raw.types.InputUserSelf(),
                    title=title,
                    short_name=short,
                    stickers=[item],
                    emojis=True if emoji_pack else None,
                )
            )
            created = True
        except (StickersTooMuch, StickerpackStickersTooMuch):
            if explicit:
                raise
            number += 1
            continue
        db.set_key(f"kang_{group}", str(number))
        return short, title, number, created
    raise StickersTooMuch()


async def _custom_emojis(client, reply):
    """Emojis premium del mensaje (el sticker de emoji al que respondes o los que lleva el texto)."""
    if reply is None:
        return []
    if reply.sticker and getattr(reply.sticker, "custom_emoji_id", None):
        return [reply.sticker]
    ids = []
    for entity in list(reply.entities or []) + list(reply.caption_entities or []):
        custom_id = getattr(entity, "custom_emoji_id", None)
        if custom_id and str(custom_id) not in ids:
            ids.append(str(custom_id))
    if not ids:
        return []
    return list(await client.get_custom_emoji_stickers(ids[:MAX_EMOJIS]))


async def _kang_emojis(client, message, found):
    """Roba emojis premium: los agrega a tus paquetes de emojis (uno por tipo)."""
    await message.edit_text(t("stickers.working"))
    user = await client.get_me()
    packs, failed, first_error = {}, 0, None
    with stickers.new_workdir() as workdir:
        for i, sticker in enumerate(found):
            kind = _kind_of(sticker)
            path = Path(workdir) / f"e{i}{stickers.EXT[kind]}"
            try:
                await client.download_media(sticker.file_id, file_name=str(path))
                short, title, _, _ = await add_to_pack(
                    client, user, kind, path, sticker.emoji or "🙂", emoji_pack=True
                )
            except Exception as e:  # un emoji que falla no frena a los demás
                failed += 1
                first_error = first_error or e
                continue
            pack = packs.setdefault(short, {"title": title, "count": 0})
            pack["count"] += 1
    if not packs:
        raise first_error
    lines = "\n".join(
        t("kang.emoji_line", link=stickerpacks.LINK.format(short), title=html.escape(p["title"]), n=p["count"])
        for short, p in packs.items()
    )
    text = t("kang.emoji_done", count=sum(p["count"] for p in packs.values()), lines=lines)
    if failed:
        text += "\n" + t("kang.emoji_failed", n=failed)
    await message.edit_text(text, link_preview_options=NO_PREVIEW)


@cmd("kang", "Agrega un sticker, foto, video o emojis premium a tu paquete de stickers")
async def kang(client, message):
    reply = message.reply_to_message
    emoji, number, as_emoji = _parse_args(message)
    found = await _custom_emojis(client, reply)
    if found:
        await _kang_emojis(client, message, found)
        return
    info = _classify(reply)
    if info is None:
        await message.edit_text(t("stickers.unsupported"))
        return
    kind, is_sticker = info
    emoji = emoji or (reply.sticker.emoji if reply.sticker and reply.sticker.emoji else DEFAULT_EMOJI)
    await message.edit_text(t("stickers.working"))
    with stickers.new_workdir() as workdir:
        try:
            path = await _prepare(reply, workdir, kind, is_sticker, emoji=as_emoji)
            user = await client.get_me()
            short, title, number, created = await add_to_pack(
                client, user, kind, path, emoji, number, emoji_pack=as_emoji
            )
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
    link = stickerpacks.LINK.format(short)
    key = "kang.created" if created else "kang.done"
    await message.edit_text(
        t(key, emoji=html.escape(emoji), link=link, title=html.escape(title)),
        link_preview_options=NO_PREVIEW,
    )


# ---------- .stickerinfo ----------


def _type_name(sticker):
    if getattr(sticker, "custom_emoji_id", None):
        return t("stk.t_emoji")
    return t(f"stk.t_{_kind_of(sticker)}")


@cmd("stickerinfo", "Muestra los datos de un sticker")
async def stickerinfo(client, message):
    reply = message.reply_to_message
    if reply is None or not reply.sticker:
        await message.edit_text(t("stickers.need_sticker"))
        return
    sticker = reply.sticker
    pack = t("stk.no_set")
    if sticker.set_name:
        link = stickerpacks.LINK.format(sticker.set_name)
        try:
            title = (await stickerpacks.get_set(client, sticker.set_name))["title"]
        except Exception:
            title = sticker.set_name
        pack = f'<a href="{link}">{html.escape(title)}</a> (<code>{html.escape(sticker.set_name)}</code>)'
    try:
        document_id = FileId.decode(sticker.file_id).media_id
    except Exception:
        document_id = "-"
    extra = ""
    if getattr(sticker, "custom_emoji_id", None):
        extra = "\n" + t("stk.info_custom", cid=sticker.custom_emoji_id)
    size = round((sticker.file_size or 0) / 1024, 1)
    await message.edit_text(
        t(
            "stk.sticker_info",
            type=_type_name(sticker),
            emoji=html.escape(sticker.emoji or "-"),
            pack=pack,
            id=document_id,
            uid=sticker.file_unique_id,
            width=sticker.width,
            height=sticker.height,
            size=size,
            mime=html.escape(sticker.mime_type or "-"),
            extra=extra,
        ),
        link_preview_options=NO_PREVIEW,
    )


# ---------- .packinfo y .mypacks ----------


@cmd("packinfo", "Muestra la información de un paquete de stickers")
async def packinfo(client, message):
    reply = message.reply_to_message
    if len(message.command) > 1:
        short = stickerpacks.short_name_from(message.command[1])
    elif reply and reply.sticker:
        short = reply.sticker.set_name
        if not short:
            await message.edit_text(t("stk.sticker_no_pack"))
            return
    else:
        await message.edit_text(t("stk.pack_usage", prefix=PREFIX))
        return
    try:
        info = await stickerpacks.get_set(client, short)
    except StickersetInvalid:
        await message.edit_text(t("stk.pack_not_found"))
        return
    text, rows = stickerpacks.pack_card(info)
    if await stickerpacks.send_card(client, message.chat.id, text, rows):
        await message.delete()
        return
    link = stickerpacks.LINK.format(info["short"])  # sin bot asistente: texto con el enlace
    await message.edit_text(f"{text}\n{link}", link_preview_options=NO_PREVIEW)


@cmd("mypacks", "Muestra tus paquetes de stickers con botones por tipo")
async def mypacks(client, message):
    sets = await stickerpacks.my_sets(client)
    text, rows = stickerpacks.menu_card(sets)
    if rows and await stickerpacks.send_card(client, message.chat.id, text, rows):
        await message.delete()
        return
    if not sets:
        await message.edit_text(text)
        return
    lines = [text, ""]  # sin bot asistente: lista en texto, por sección
    for group in stickerpacks.GROUPS:
        found = [s for s in sets if s["group"] == group]
        if found:
            lines.append(f"<b>{t('stk.g_' + group)}</b>")
            lines += [
                t("stk.list_line", link=stickerpacks.LINK.format(s["short"]), title=html.escape(s["title"]), n=s["count"])
                for s in found
            ]
    await message.edit_text("\n".join(lines), link_preview_options=NO_PREVIEW)


# ---------- .delsticker y .stickername ----------


async def _own_pack(client, message):
    """Paquete del sticker al que respondes, si es tuyo. Si no, responde con el motivo y devuelve None."""
    reply = message.reply_to_message
    if reply is None or not reply.sticker:
        return None, None
    sticker = reply.sticker
    if not sticker.set_name:
        await message.edit_text(t("stk.sticker_no_pack"))
        return None, None
    try:
        info = await stickerpacks.get_set(client, sticker.set_name)
    except StickersetInvalid:
        await message.edit_text(t("stk.pack_not_found"))
        return None, None
    if not info["creator"]:
        await message.edit_text(t("stk.not_yours"))
        return None, None
    return sticker, info


@cmd("delsticker", "Quita de tu paquete el sticker al que respondes")
async def delsticker(client, message):
    if message.reply_to_message is None or not message.reply_to_message.sticker:
        await message.edit_text(t("stickers.need_sticker"))
        return
    sticker, info = await _own_pack(client, message)
    if sticker is None:
        return
    try:
        await client.invoke(raw.functions.stickers.RemoveStickerFromSet(sticker=_input_document(sticker.file_id)))
    except StickerInvalid:
        await message.edit_text(t("stk.not_yours"))
        return
    await message.edit_text(t("stk.removed", title=html.escape(info["title"])))


@cmd("stickername", "Renombra tu paquete (responde a un sticker del paquete)")
async def stickername(client, message):
    title = " ".join(message.command[1:]).strip()
    if message.reply_to_message is None or not message.reply_to_message.sticker or not title:
        await message.edit_text(t("stk.rename_usage", prefix=PREFIX))
        return
    if len(title) > 64:
        await message.edit_text(t("stk.title_long"))
        return
    sticker, info = await _own_pack(client, message)
    if sticker is None:
        return
    await client.invoke(
        raw.functions.stickers.RenameStickerSet(
            stickerset=raw.types.InputStickerSetShortName(short_name=info["short"]), title=title
        )
    )
    await message.edit_text(t("stk.renamed", title=html.escape(title)))
