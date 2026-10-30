# kitdev/plugins/snips.py

import re

from pyrogram import filters
from pyrogram.enums import ParseMode
from pyrogram.handlers import MessageHandler

from kitdev.config import PREFIX
from kitdev.core import snips
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.errors import safe

# $nombre  o  $snip nombre
TRIGGER = r"^\$(?:snip\s+)?([\w-]{1,32})$"

# Orden importa: un GIF es "animation", no "document"
MEDIA = ("sticker", "animation", "photo", "video", "video_note", "voice", "audio", "document")
LABELS = {
    "text": "texto",
    "sticker": "sticker",
    "animation": "GIF",
    "photo": "foto",
    "video": "video",
    "video_note": "nota de video",
    "voice": "nota de voz",
    "audio": "audio",
    "document": "archivo",
}
LIST_LIMIT = 3800  # Telegram permite 4096 caracteres por mensaje

USAGE = (
    "**Uso:**\n"
    f"• Responde a un mensaje con `{PREFIX}snip nombre`\n"
    f"• O escribe `{PREFIX}snip nombre texto`\n\n"
    "Después envíalo con `$nombre`."
)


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


@cmd("snip", f"Guarda un snip ({PREFIX}snip nombre); se envía con $nombre")
async def snip_cmd(client, message):
    args = message.command[1:]
    if not args:
        await message.edit_text(USAGE)
        return
    name = snips.clean_name(args[0])
    if not name:
        await message.edit_text("Nombre no válido. Usa letras, números, `_` o `-` (máximo 32).")
        return
    reply = message.reply_to_message
    if reply:
        data = _extract(reply)
        if not data:
            await message.edit_text("Ese tipo de mensaje no se puede guardar.")
            return
    else:
        parts = message.text.html.split(None, 2)  # comando, nombre, resto (con formato)
        if len(parts) < 3:
            await message.edit_text(USAGE)
            return
        data = ("text", parts[2], None)
    is_new = snips.save(name, *data)
    action = "guardado" if is_new else "actualizado"
    await message.edit_text(
        f"✅ Snip `{name}` {action} ({LABELS[data[0]]}).\nEnvíalo con `${name}`."
    )


@cmd("snips", "Lista los snips guardados")
async def snips_cmd(client, message):
    items = snips.all_snips()
    if not items:
        await message.edit_text(
            f"No hay snips guardados.\nGuarda uno respondiendo a un mensaje con `{PREFIX}snip nombre`."
        )
        return
    lines = [f"**Snips guardados ({len(items)}):**"]
    size = len(lines[0])
    for shown, (name, kind) in enumerate(items):
        line = f"• `${name}` · {LABELS.get(kind, kind)}"
        if size + len(line) > LIST_LIMIT:
            lines.append(f"… y {len(items) - shown} más")
            break
        lines.append(line)
        size += len(line) + 1
    await message.edit_text("\n".join(lines))


@cmd("delsnip", f"Elimina un snip ({PREFIX}delsnip nombre)")
async def delsnip_cmd(client, message):
    name = snips.clean_name(message.command[1]) if len(message.command) > 1 else None
    if not name:
        await message.edit_text(f"Uso: `{PREFIX}delsnip nombre`")
        return
    if snips.delete(name):
        await message.edit_text(f"🗑 Snip `{name}` eliminado.")
    else:
        await message.edit_text(f"No existe el snip `{name}`.")


async def send_snip(client, message):
    """Con $nombre envía el snip y borra tu mensaje. Si el snip no existe, no toca nada."""
    found = re.match(TRIGGER, (message.text or "").strip())
    snip = snips.get(snips.clean_name(found.group(1))) if found else None
    if not snip:
        return
    options = {}
    if message.reply_to_message:
        options["reply_to_message_id"] = message.reply_to_message.id
    if getattr(message, "message_thread_id", None):
        options["message_thread_id"] = message.message_thread_id
    if snip["kind"] == "text":
        await client.send_message(
            message.chat.id, snip["text"], parse_mode=ParseMode.HTML, **options
        )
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
