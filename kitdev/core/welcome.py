# kitdev/core/welcome.py

import asyncio
import logging
import tempfile
import time
from pathlib import Path

from pyrogram import filters
from pyrogram.handlers import CallbackQueryHandler, MessageHandler
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from kitdev import __version__
from kitdev.core import broadcast, users
from kitdev.core.assistant import set_avatar
from kitdev.core.decorators import HELP
from kitdev.core.errors import safe

log = logging.getLogger("kitdev")

WAIT_SECONDS = 300
ALERT_LIMIT = 190  # Telegram corta los avisos a 200 caracteres

WELCOME = (
    "👋 <b>Hola, soy el asistente de KitDev</b>\n\n"
    "Publico los logs de tu userbot y muestro el menú de <code>.help</code>.\n\n"
    "Elige una opción:"
)

GUEST_WELCOME = (
    "👋 <b>Hola, soy el asistente de KitDev</b>\n\n"
    "Si el dueño envía un aviso, lo recibirás aquí."
)

_ctx = {
    "userbot": None,
    "owner_id": None,
    "username": None,
    "mode": None,  # None, "avatar" o "broadcast"
    "until": 0,
    "started": 0,
    "bc_msg": None,
    "running": False,
    "task": None,
}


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


def _cancel(data):
    return InlineKeyboardMarkup([[InlineKeyboardButton("✖ Cancelar", callback_data=data)]])


def _stop():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⛔ Detener", callback_data="bc:stop")]])


def _is_owner(user):
    return user is not None and user.id == _ctx["owner_id"]


def _mode():
    return _ctx["mode"] if time.time() < _ctx["until"] else None


def _reset_wait():
    _ctx.update(mode=None, until=0, bc_msg=None)


def _uptime():
    seconds = int(time.time() - _ctx["started"])
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days}d {hours}h {rest // 60}m"


async def _stats_text():
    me = await _ctx["userbot"].get_me()
    name = " ".join(filter(None, [me.first_name, me.last_name])).strip()[:20] or "sin nombre"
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
        f"👥 Usuarios: {users.count()}\n"
        f"🧩 {len(HELP)} comandos · v{__version__}"
    )
    return text[:ALERT_LIMIT]


# ---------- /start y menú ----------

@safe("asistente /start", reply=None)
async def _on_start(client, message):
    if not _is_owner(message.from_user):
        if message.from_user:
            users.add(message.from_user)
        await message.reply_text(GUEST_WELCOME)
        return
    _reset_wait()
    await message.reply_text(WELCOME, reply_markup=_menu())

@safe("menú del asistente", reply="alert")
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
    elif action == "broadcast":
        await _ask_broadcast(callback_query)
    else:
        await callback_query.answer("🚧 Próximamente")


# ---------- cambio de foto ----------

@safe("cambio de foto", reply="alert")
async def _on_avatar(client, callback_query):
    if not _is_owner(callback_query.from_user):
        await callback_query.answer("Este bot es de uso privado.", show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "change":
        _ctx.update(mode="avatar", until=time.time() + WAIT_SECONDS, bc_msg=None)
        await callback_query.edit_message_text(
            "📷 <b>Envíame la nueva foto</b>\n\n"
            "Mándala como <b>foto normal</b>, no como archivo. Tienes 5 minutos.",
            reply_markup=_cancel("avatar:cancel"),
        )
    else:
        _reset_wait()
        await callback_query.edit_message_text(WELCOME, reply_markup=_menu())
    await callback_query.answer()


async def _apply_photo(message):
    _reset_wait()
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


# ---------- broadcast ----------


async def _ask_broadcast(callback_query):
    if _ctx["running"]:
        await callback_query.answer("Ya hay un broadcast en curso.", show_alert=True)
        return
    total = users.count()
    if total == 0:
        await callback_query.answer(
            "Aún no hay usuarios que hayan iniciado el bot.", show_alert=True
        )
        return
    _ctx.update(mode="broadcast", until=time.time() + WAIT_SECONDS, bc_msg=None)
    await callback_query.edit_message_text(
        f"📻 <b>Broadcast a {total} usuarios</b>\n\n"
        "Envíame el mensaje que quieres difundir (texto, foto, etc.). "
        "Antes de enviarlo te pediré confirmación. Tienes 5 minutos.",
        reply_markup=_cancel("bc:cancel"),
    )
    await callback_query.answer()


async def _confirm_broadcast(message):
    _ctx.update(mode=None, until=0, bc_msg=message.id)
    await message.reply_text(
        f"¿Enviar este mensaje a <b>{users.count()}</b> usuarios?",
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("✅ Enviar", callback_data="bc:go"),
                    InlineKeyboardButton("✖ Cancelar", callback_data="bc:cancel"),
                ]
            ]
        ),
    )


async def _run_broadcast(bot, status, message_id):
    async def progress(done, total, sent, blocked, failed):
        try:
            await status.edit_text(
                f"📤 <b>Enviando...</b> {done}/{total}\n"
                f"✔ {sent} · 🚫 {blocked} · ⚠ {failed}",
                reply_markup=_stop(),
            )
        except Exception:
            pass

    try:
        sent, blocked, failed, stopped = await broadcast.run(
            bot, _ctx["owner_id"], message_id, progress
        )
        title = "⛔ <b>Broadcast detenido</b>" if stopped else "✅ <b>Broadcast terminado</b>"
        text = (
            f"{title}\n\n"
            f"✔ Enviados: {sent}\n"
            f"🚫 Bloqueados: {blocked}\n"
            f"⚠ Fallidos: {failed}"
        )
        log.info(
            "Broadcast: %d enviados, %d bloqueados, %d fallidos", sent, blocked, failed
        )
    except Exception as e:
        log.warning("El broadcast falló: %s", e)
        text = "❌ El broadcast falló. Revisa la consola."
    finally:
        _ctx["running"] = False
    try:
        await status.edit_text(text, reply_markup=_menu())
    except Exception as e:
        log.warning("No se pudo mostrar el resultado del broadcast: %s", e)

@safe("broadcast", reply="alert")
async def _on_broadcast(client, callback_query):
    if not _is_owner(callback_query.from_user):
        await callback_query.answer("Este bot es de uso privado.", show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "go":
        message_id = _ctx["bc_msg"]
        if _ctx["running"] or not message_id:
            await callback_query.answer("No hay un mensaje pendiente.", show_alert=True)
            return
        _ctx.update(bc_msg=None, running=True)
        await callback_query.edit_message_text(
            "📤 <b>Enviando...</b>", reply_markup=_stop()
        )
        _ctx["task"] = asyncio.create_task(
            _run_broadcast(client, callback_query.message, message_id)
        )
        await callback_query.answer()
    elif action == "stop":
        broadcast.request_stop()
        await callback_query.answer("Deteniendo...")
    else:
        _reset_wait()
        await callback_query.edit_message_text(WELCOME, reply_markup=_menu())
        await callback_query.answer()


# ---------- mensajes privados del dueño ----------

@safe("mensaje privado", reply="reply")
async def _on_private(client, message):
    if not _is_owner(message.from_user):
        return
    mode = _mode()
    if mode == "broadcast":
        await _confirm_broadcast(message)
    elif mode == "avatar":
        if message.photo:
            await _apply_photo(message)
        elif message.document:
            await message.reply_text("Envíala como <b>foto normal</b>, no como archivo.")
    elif message.photo:
        await message.reply_text("Pulsa /start y el botón para cambiar la foto.")


def register(bot, userbot, owner_id, username):
    _ctx.update(
        userbot=userbot,
        owner_id=owner_id,
        username=username,
        mode=None,
        until=0,
        started=time.time(),
        bc_msg=None,
        running=False,
    )
    bot.add_handler(MessageHandler(_on_start, filters.command("start") & filters.private))
    bot.add_handler(
        MessageHandler(_on_private, filters.private & ~filters.command("start"))
    )
    bot.add_handler(CallbackQueryHandler(_on_avatar, filters.regex(r"^avatar:")))
    bot.add_handler(CallbackQueryHandler(_on_menu, filters.regex(r"^menu:")))
    bot.add_handler(CallbackQueryHandler(_on_broadcast, filters.regex(r"^bc:")))