# kitdev/core/welcome.py

import logging
import tempfile
import time
from pathlib import Path

from pyrogram import filters
from pyrogram.handlers import CallbackQueryHandler, MessageHandler
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from kitdev import __version__
from kitdev.core.assistant import set_avatar
from kitdev.core.decorators import HELP

log = logging.getLogger("kitdev")

WAIT_SECONDS = 300
ALERT_LIMIT = 190  # Telegram corta los avisos a 200 caracteres

WELCOME = (
    "👋 <b>Hola, soy el asistente de KitDev</b>\n\n"
    "Publico los logs de tu userbot y muestro el menú de <code>.help</code>.\n\n"
    "Elige una opción:"
)

_ctx = {"userbot": None, "owner_id": None, "username": None, "until": 0, "started": 0}


def _menu():
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🌐 Idioma", callback_data="menu:language"),
                InlineKeyboardButton("⚙️ Ajustes", callback_data="menu:settings"),
            ],
            [
                InlineKeyboardButton("✨ Stats", callback_data="menu:stats"),
                InlineKeyboardButton("📻 Broadcast", callback_data="menu:broadcast"),
            ],
            [InlineKeyboardButton("🌎 Zona horaria", callback_data="menu:timezone")],
            [InlineKeyboardButton("🖼 Cambiar foto del bot", callback_data="avatar:change")],
        ]
    )


def _cancel():
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("✖ Cancelar", callback_data="avatar:cancel")]]
    )


def _is_owner(user):
    return user is not None and user.id == _ctx["owner_id"]


def _waiting():
    return time.time() < _ctx["until"]


def _uptime():
    seconds = int(time.time() - _ctx["started"])
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days}d {hours}h {rest // 60}m"


async def _stats_text():
    me = await _ctx["userbot"].get_me()
    name = " ".join(filter(None, [me.first_name, me.last_name])).strip()[:25] or "sin nombre"
    username = f"@{me.username}" if me.username else "sin username"
    phone = f"+{me.phone_number.lstrip('+')}" if me.phone_number else "oculto"
    premium = "sí" if me.is_premium else "no"
    text = (
        f"👤 {name}\n"
        f"🔗 {username}\n"
        f"🆔 {me.id}\n"
        f"📱 {phone}\n"
        f"⭐ Premium: {premium}\n"
        f"⏱ Activo: {_uptime()}\n"
        f"🧩 {len(HELP)} comandos · KitDev v{__version__}"
    )
    return text[:ALERT_LIMIT]


async def _on_start(client, message):
    if not _is_owner(message.from_user):
        await message.reply_text("Este bot es de uso privado.")
        return
    await message.reply_text(WELCOME, reply_markup=_menu())


async def _on_menu(client, callback_query):
    if not _is_owner(callback_query.from_user):
        await callback_query.answer("Este bot es de uso privado.", show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "stats":
        try:
            text = await _stats_text()
        except Exception as e:
            log.warning("No se pudieron cargar las estadísticas: %s", e)
            text = "No se pudieron cargar las estadísticas."
        await callback_query.answer(text, show_alert=True)
        return
    await callback_query.answer("🚧 Próximamente")


async def _on_callback(client, callback_query):
    if not _is_owner(callback_query.from_user):
        await callback_query.answer("Este bot es de uso privado.", show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "change":
        _ctx["until"] = time.time() + WAIT_SECONDS
        await callback_query.edit_message_text(
            "📷 <b>Envíame la nueva foto</b>\n\n"
            "Mándala como <b>foto normal</b>, no como archivo. Tienes 5 minutos.",
            reply_markup=_cancel(),
        )
    else:
        _ctx["until"] = 0
        await callback_query.edit_message_text(WELCOME, reply_markup=_menu())
    await callback_query.answer()


async def _on_photo(client, message):
    if not _is_owner(message.from_user):
        return
    if not _waiting():
        await message.reply_text("Pulsa /start y el botón para cambiar la foto.")
        return
    _ctx["until"] = 0
    status = await message.reply_text("⏳ Procesando la foto...")
    path = None
    ok = False
    try:
        buffer = await message.download(in_memory=True)
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp.write(buffer.getvalue())
            path = Path(tmp.name)
        ok = await set_avatar(_ctx["userbot"], _ctx["username"], path)
    except Exception as e:
        log.warning("No se pudo procesar la foto enviada: %s", e)
    finally:
        if path:
            path.unlink(missing_ok=True)
    await status.edit_text(
        "✅ Foto actualizada." if ok else "❌ No se pudo cambiar la foto. Revisa la consola."
    )


async def _on_document(client, message):
    if _is_owner(message.from_user) and _waiting():
        await message.reply_text("Envíala como <b>foto normal</b>, no como archivo.")


def register(bot, userbot, owner_id, username):
    _ctx.update(
        userbot=userbot,
        owner_id=owner_id,
        username=username,
        until=0,
        started=time.time(),
    )
    bot.add_handler(MessageHandler(_on_start, filters.command("start") & filters.private))
    bot.add_handler(MessageHandler(_on_photo, filters.photo & filters.private))
    bot.add_handler(MessageHandler(_on_document, filters.document & filters.private))
    bot.add_handler(CallbackQueryHandler(_on_callback, filters.regex(r"^avatar:")))
    bot.add_handler(CallbackQueryHandler(_on_menu, filters.regex(r"^menu:")))