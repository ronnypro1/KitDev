# kitdev/core/welcome.py

import asyncio
import html
import logging
import re
import tempfile
import time
import urllib.error
from pathlib import Path

from pyrogram import filters
from pyrogram.handlers import CallbackQueryHandler, MessageHandler
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from kitdev import __version__
from kitdev.core import antispam, broadcast, i18n, settings, users
from kitdev.core.assistant import bot_api, bot_send, get_assistant, set_avatar
from kitdev.core.decorators import HELP
from kitdev.core.errors import explain, report, retry_flood, safe
from kitdev.core.i18n import t
from kitdev.core.logs import get_log_chat, send_log
from collections import deque

log = logging.getLogger("kitdev")

WAIT_SECONDS = 300
ALERT_LIMIT = 190  # Telegram corta los avisos a 200 caracteres
ACK_EVERY = 60  # segundos mínimos entre confirmaciones al mismo usuario
RATE_LIMIT = 5  # mensajes que un usuario puede enviar...
RATE_WINDOW = 60  # ...cada tantos segundos
MAX_MEDIA = 20 * 1024 * 1024
MEDIA_DIR = Path("data/media")
MEDIA_TYPES = ("photo", "animation", "video")
MEDIA_EXT = {"photo": ".jpg", "animation": ".mp4", "video": ".mp4"}
MEDIA_NAME = {"photo": "foto", "animation": "GIF", "video": "video"}
CUSTOM_EMOJI = re.compile(r'<emoji id="\d+">(.*?)</emoji>', re.S)

SETTINGS_TEXT = "⚙️ <b>Ajustes</b>\n\nElige una opción:"

DEFAULT_SPAM_TEXT = (
    "🚫 <b>Has sido bloqueado automáticamente.</b>\n\n"
    "Motivo: tu mensaje contiene texto en {motivo}, un alfabeto que este bot "
    "no acepta (protección antispam).\n\n"
    "Ya no podrás enviar más mensajes a este bot."
)

TEXT_BACK = {
    "welcome_text": "set:pm",
    "alive_text": "set:alive",
    "spam_text": "set:spam",
}

_ctx = {
    "userbot": None,
    "owner_id": None,
    "username": None,
    "owner_name": None,
    "mode": None,  # avatar, broadcast, welcome_text, welcome_media, alive_text, alive_media
    "until": 0,
    "started": 0,
    "bc_msg": None,
    "running": False,
    "task": None,
    "acks": {},
    "hits": {},
    "flood": {},
}


# ---------- teclados ----------


def _btn(text, data):
    return InlineKeyboardButton(text, callback_data=data)


def _menu():
    return InlineKeyboardMarkup(
        [
            [_btn(t("menu.language"), "menu:language"), _btn(t("menu.settings"), "menu:settings")],
            [_btn(t("menu.stats"), "menu:stats"), _btn(t("menu.broadcast"), "menu:broadcast")],
            [_btn(t("menu.timezone"), "menu:timezone")],
            [_btn(t("menu.avatar"), "avatar:change")],
        ]
    )


def _lang_menu():
    current = i18n.current()
    rows = [
        [_btn(("✅ " if code == current else "") + name, f"lang:{code}")]
        for code, name in i18n.LANGS.items()
    ]
    rows.append([_btn(t("back"), "menu:home")])
    return InlineKeyboardMarkup(rows)


def _cancel(data):
    return InlineKeyboardMarkup([[_btn("✖ Cancelar", data)]])


def _stop():
    return InlineKeyboardMarkup([[_btn("⛔ Detener", "bc:stop")]])


def _settings_menu():
    return InlineKeyboardMarkup(
        [
            [_btn("💬 PM Bot", "set:pm"), _btn("🟢 Alive", "set:alive")],
            [_btn("« Atrás", "menu:home")],
        ]
    )


def _pm_menu():
    where = "chat del bot" if settings.get("pm_mode") == "bot" else "grupo de logs"
    return InlineKeyboardMarkup(
        [
            [_btn("🟢 Activar", "set:pm:on"), _btn("🔴 Desactivar", "set:pm:off")],
            [_btn(f"📍 Recibir en: {where}", "set:pm:mode")],
            [
                _btn("👋 Mensaje de bienvenida", "set:pm:welcome"),
                _btn("🖼 Media de bienvenida", "set:pm:media"),
            ],
            [_btn("🛡 Antispam", "set:spam"), _btn("👁 Vista previa", "set:pm:preview")],
            [_btn("« Atrás", "set:home")],
        ]
    )


def _alive_menu():
    return InlineKeyboardMarkup(
        [
            [_btn("📝 Texto", "set:alive:text"), _btn("🎞 Media", "set:alive:media")],
            [_btn("🗑 Borrar media", "set:alive:delmedia")],
            [_btn("« Atrás", "set:home")],
        ]
    )


def _prompt_keyboard(back, reset=None, reset_label="↩ Restablecer"):
    row = []
    if reset:
        row.append(_btn(reset_label, reset))
    row.append(_btn("✖ Cancelar", back))
    return InlineKeyboardMarkup([row])


# ---------- textos ----------


def _pm_text():
    on = settings.get("pm_enabled")
    where = "el chat de este bot" if settings.get("pm_mode") == "bot" else "el grupo de logs"
    return (
        "💬 <b>PM Bot</b>\n\n"
        "Quien escriba a este bot podrá hablar contigo. Sus mensajes te llegan y tú le "
        "respondes <b>respondiendo al mensaje</b> (opción «Responder»).\n\n"
        f"Estado: {'✅ activado' if on else '❌ desactivado'}\n"
        f"Recibes los mensajes en: {where}"
    )


def _media_label(key):
    media = settings.get(key)
    return MEDIA_NAME[media["type"]] if media else "ninguna"


def _alive_status():
    text = "personalizado" if settings.get("alive_text") else "por defecto"
    return (
        "🟢 <b>Alive</b>\n\n"
        "Personaliza lo que muestra <code>.alive</code>.\n\n"
        f"Texto: {text}\n"
        f"Media: {_media_label('alive_media')}"
    )


def _welcome_prompt():
    return (
        "👋 <b>Mensaje de bienvenida</b>\n\n"
        "Envíame el mensaje que verá quien inicie el bot. Admite el formato de Telegram.\n\n"
        "Puedes usar <code>{me}</code> (tu nombre) y <code>{mention}</code> "
        "(mención de quien inicia el bot).\n\n"
        "Tienes 5 minutos."
    )


def _alive_prompt():
    example = re.sub(r"</?(b|code)>", "", settings.DEFAULT_ALIVE)
    return (
        "📝 <b>Texto de .alive</b>\n\n"
        "Envíame el nuevo texto. Admite el formato de Telegram.\n\n"
        "<b>Variables:</b> <code>{uptime}</code> <code>{python}</code> <code>{kurigram}</code> "
        "<code>{version}</code> <code>{name}</code> <code>{username}</code>\n\n"
        "<b>Emojis</b> (premium si tu cuenta tiene Telegram Premium, normales si no): "
        "<code>{e:alive}</code> <code>{e:uptime}</code> <code>{e:python}</code> "
        "<code>{e:kurigram}</code>\n\n"
        f"Texto por defecto:\n<pre>{html.escape(example)}</pre>\n\n"
        "Tienes 5 minutos."
    )


def _media_prompt(title):
    return (
        f"🖼 <b>{title}</b>\n\n"
        "Envíame una <b>foto, video o GIF</b> (normal, no como archivo). "
        "Máximo 20 MB. Tienes 5 minutos."
    )


def _default_welcome():
    if settings.get("pm_enabled"):
        extra = "Escríbeme aquí y le haré llegar tu mensaje."
    else:
        extra = "Si el dueño envía un aviso, lo recibirás aquí."
    return f"👋 <b>Hola {{mention}}, soy el asistente de {{me}}</b>\n\n{extra}"


# ---------- utilidades ----------


def _is_owner(user):
    return user is not None and user.id == _ctx["owner_id"]


def _mode():
    return _ctx["mode"] if time.time() < _ctx["until"] else None


def _wait_for(mode):
    _ctx.update(mode=mode, until=time.time() + WAIT_SECONDS, bc_msg=None)


def _reset_wait():
    _ctx.update(mode=None, until=0, bc_msg=None)


def _uptime():
    seconds = int(time.time() - _ctx["started"])
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days}d {hours}h {rest // 60}m"


async def _edit(callback_query, text, markup):
    try:
        await callback_query.edit_message_text(text, reply_markup=markup)
    except Exception as e:
        if getattr(e, "ID", "") != "MESSAGE_NOT_MODIFIED":
            raise


def _should_ack(user_id):
    now = time.time()
    if now - _ctx["acks"].get(user_id, 0) < ACK_EVERY:
        return False
    _ctx["acks"][user_id] = now
    return True

def _rate_state(user_id):
    """Devuelve 'ok', 'limit' (primer exceso: hay que avisar) o 'ignore' (exceso ya avisado)."""
    now = time.time()
    hits = _ctx["hits"].setdefault(user_id, deque())
    while hits and now - hits[0] > RATE_WINDOW:
        hits.popleft()
    if len(hits) < RATE_LIMIT:
        hits.append(now)
        return "ok"
    if now - _ctx["flood"].get(user_id, 0) > RATE_WINDOW:
        _ctx["flood"][user_id] = now
        return "limit"
    return "ignore"

async def _owner_name():
    if _ctx["owner_name"] is None:
        me = await _ctx["userbot"].get_me()
        name = " ".join(filter(None, [me.first_name, me.last_name])).strip()
        _ctx["owner_name"] = name[:40] or "el dueño"
    return _ctx["owner_name"]


def _drop_media(key):
    media = settings.get(key)
    if media:
        try:
            Path(media["path"]).unlink(missing_ok=True)
        except OSError:
            pass
    settings.reset(key)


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


# ---------- bienvenida ----------


async def _render_welcome(user):
    template = settings.get("welcome_text") or _default_welcome()
    guest = html.escape(user.first_name or "amigo")
    mention = f'<a href="tg://user?id={user.id}">{guest}</a>'
    text = template.replace("{me}", html.escape(await _owner_name()))
    text = text.replace("{mention}", mention)
    # El bot no puede enviar emojis premium: se deja el emoji normal
    return CUSTOM_EMOJI.sub(r"\1", text)


async def _send_welcome(message, user):
    text = await _render_welcome(user)
    media = settings.get("welcome_media")
    if media and Path(media["path"]).exists():
        senders = {
            "photo": message.reply_photo,
            "video": message.reply_video,
            "animation": message.reply_animation,
        }
        sender = senders[media["type"]]
        if len(text) <= 1000:
            await sender(media["path"], caption=text)
            return
        await sender(media["path"])
    await message.reply_text(text)


# ---------- /start y menú principal ----------


@safe("asistente /start", reply=None)
async def _on_start(client, message):
    if not _is_owner(message.from_user):
        user = message.from_user
        if user and not users.is_banned(user.id):
            users.add(user)
            await _send_welcome(message, user)
        return
    _reset_wait()
    await message.reply_text(t("welcome"), reply_markup=_menu())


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
            report(e, "estadísticas")
            text = "No se pudieron cargar las estadísticas."
        await callback_query.answer(text, show_alert=True)
    elif action == "broadcast":
        await _ask_broadcast(callback_query)
    elif action == "settings":
        _reset_wait()
        await _edit(callback_query, SETTINGS_TEXT, _settings_menu())
        await callback_query.answer()
    elif action == "home":
        _reset_wait()
        await _edit(callback_query, t("welcome"), _menu())
        await callback_query.answer()
    elif action == "language":
        _reset_wait()
        await _edit(callback_query, t("lang.title"), _lang_menu())
        await callback_query.answer()
    else:
        await callback_query.answer("🚧 Próximamente")

@safe("idioma del asistente", reply="alert")
async def _on_lang(client, callback_query):
    if not _is_owner(callback_query.from_user):
        await callback_query.answer(t("private"), show_alert=True)
        return
    code = callback_query.data.split(":", 1)[1]
    _reset_wait()
    if code not in i18n.LANGS:
        await callback_query.answer()
        return
    settings.put("lang", code)
    await _edit(callback_query, t("lang.title"), _lang_menu())
    await callback_query.answer(t("lang.saved", name=i18n.LANGS[code]))


# ---------- ajustes: PM Bot y Alive ----------


async def _pm(callback_query, action):
    toast = None
    if action == "on":
        settings.put("pm_enabled", True)
        toast = "PM Bot activado"
    elif action == "off":
        settings.put("pm_enabled", False)
        toast = "PM Bot desactivado"
    elif action == "mode":
        new = "log" if settings.get("pm_mode") == "bot" else "bot"
        settings.put("pm_mode", new)
        toast = "Recibirás los mensajes en el grupo de logs" if new == "log" else (
            "Recibirás los mensajes en el chat del bot"
        )
    elif action == "welcome":
        _wait_for("welcome_text")
        await _edit(
            callback_query,
            _welcome_prompt(),
            _prompt_keyboard("set:pm", "set:pm:welcome_reset"),
        )
        return None
    elif action == "welcome_reset":
        settings.reset("welcome_text")
        toast = "Bienvenida restablecida"
    elif action == "media":
        _wait_for("welcome_media")
        await _edit(
            callback_query,
            _media_prompt("Media de bienvenida"),
            _prompt_keyboard("set:pm", "set:pm:media_delete", "🗑 Eliminar media"),
        )
        return None
    elif action == "media_delete":
        _drop_media("welcome_media")
        toast = "Media eliminada"
    elif action == "preview":
        await _send_welcome(callback_query.message, callback_query.from_user)
        return "Vista previa enviada"
    await _edit(callback_query, _pm_text(), _pm_menu())
    return toast


async def _alive(callback_query, action):
    toast = None
    if action == "text":
        _wait_for("alive_text")
        await _edit(
            callback_query,
            _alive_prompt(),
            _prompt_keyboard("set:alive", "set:alive:text_reset"),
        )
        return None
    if action == "text_reset":
        settings.reset("alive_text")
        toast = "Texto restablecido"
    elif action == "media":
        _wait_for("alive_media")
        await _edit(
            callback_query,
            _media_prompt("Media de .alive"),
            _prompt_keyboard("set:alive", "set:alive:delmedia", "🗑 Eliminar media"),
        )
        return None
    elif action == "delmedia":
        _drop_media("alive_media")
        toast = "Media eliminada"
    await _edit(callback_query, _alive_status(), _alive_menu())
    return toast

def _spam_text():
    on = settings.get("spam_enabled")
    active = settings.get("spam_scripts")
    names = ", ".join(antispam.label(c) for c in antispam.CODES if c in active) or "ninguno"
    custom = "personalizado" if settings.get("spam_text") else "por defecto"
    warning = "\n\n⚠️ No hay ningún alfabeto elegido: no se bloquea nada." if on and not active else ""
    return (
        "🛡 <b>Antispam de alfabetos</b>\n\n"
        "Si alguien escribe al bot con texto en un alfabeto bloqueado, se le bloquea al instante, "
        "recibe un mensaje con el motivo y se te avisa en el grupo de logs.\n\n"
        f"Estado: {'✅ activado' if on else '❌ desactivado'}\n"
        f"Bloqueando: {names}\n"
        f"Mensaje de bloqueo: {custom}{warning}"
    )


def _spam_menu():
    active = settings.get("spam_scripts")

    def mark(code):
        return f"{'✅' if code in active else '⬜'} {antispam.label(code)}"

    return InlineKeyboardMarkup(
        [
            [_btn("🟢 Activar", "set:spam:on"), _btn("🔴 Desactivar", "set:spam:off")],
            [_btn(mark(code), f"set:spam:{code}") for code in antispam.CODES],
            [
                _btn("✏️ Mensaje de bloqueo", "set:spam:text"),
                _btn("👁 Vista previa", "set:spam:preview"),
            ],
            [_btn("« Atrás", "set:pm")],
        ]
    )

def _spam_prompt():
    example = re.sub(r"</?(b|code)>", "", DEFAULT_SPAM_TEXT)
    return (
        "✏️ <b>Mensaje de bloqueo</b>\n\n"
        "Envíame el texto que recibirá quien sea bloqueado por el antispam. "
        "Admite el formato de Telegram.\n\n"
        "<b>Variables:</b> <code>{motivo}</code> (el alfabeto detectado, por ejemplo Ruso), "
        "<code>{mention}</code> (mención de la persona) y <code>{me}</code> (tu nombre).\n\n"
        f"Texto por defecto:\n<pre>{html.escape(example)}</pre>\n\n"
        "Tienes 5 minutos."
    )


async def _render_spam(user, label):
    template = settings.get("spam_text") or DEFAULT_SPAM_TEXT
    guest = html.escape(user.first_name or "amigo")
    mention = f'<a href="tg://user?id={user.id}">{guest}</a>'
    text = template.replace("{motivo}", html.escape(label))
    text = text.replace("{me}", html.escape(await _owner_name()))
    text = text.replace("{mention}", mention)
    # El bot no puede enviar emojis premium: se deja el emoji normal
    return CUSTOM_EMOJI.sub(r"\1", text)

async def _spam(callback_query, action):
    toast = None
    if action == "on":
        settings.put("spam_enabled", True)
        toast = "Antispam activado"
    elif action == "off":
        settings.put("spam_enabled", False)
        toast = "Antispam desactivado"
    elif action in antispam.CODES:
        active = set(settings.get("spam_scripts"))
        active.symmetric_difference_update({action})
        settings.put("spam_scripts", sorted(active))
        state_text = "bloqueado" if action in active else "permitido"
        toast = f"{antispam.label(action)}: {state_text}"
    elif action == "text":
        _wait_for("spam_text")
        await _edit(
            callback_query,
            _spam_prompt(),
            _prompt_keyboard("set:spam", "set:spam:text_reset"),
        )
        return None
    elif action == "text_reset":
        settings.reset("spam_text")
        toast = "Mensaje de bloqueo restablecido"
    elif action == "preview":
        text = await _render_spam(callback_query.from_user, antispam.label("ru"))
        await callback_query.message.reply_text(text)
        return "Vista previa enviada"
    await _edit(callback_query, _spam_text(), _spam_menu())
    return toast

@safe("ajustes del asistente", reply="alert")
async def _on_settings(client, callback_query):
    if not _is_owner(callback_query.from_user):
        await callback_query.answer("Este bot es de uso privado.", show_alert=True)
        return
    parts = callback_query.data.split(":")[1:]
    section = parts[0]
    action = parts[1] if len(parts) > 1 else None
    _reset_wait()  # moverse por los menús cancela cualquier espera pendiente
    toast = None
    if section == "home":
        await _edit(callback_query, SETTINGS_TEXT, _settings_menu())
    elif section == "pm":
        toast = await _pm(callback_query, action)
    elif section == "alive":
        toast = await _alive(callback_query, action)
    elif section == "spam":
        toast = await _spam(callback_query, action)
    await callback_query.answer(toast)


async def _save_text(message, mode):
    if not message.text:
        await message.reply_text("Envíame un mensaje de texto.")
        return
    settings.put(mode, message.text.html)
    _reset_wait()
    await message.reply_text(
        "✅ Guardado.",
        reply_markup=InlineKeyboardMarkup([[_btn("« Volver", TEXT_BACK[mode])]]),
    )


async def _save_media(message, mode):
    media_type = next((t for t in MEDIA_TYPES if getattr(message, t, None)), None)
    if media_type is None:
        await message.reply_text(
            "Envíame una foto, un video o un GIF (normal, no como archivo)."
        )
        return
    media = getattr(message, media_type)
    if (getattr(media, "file_size", 0) or 0) > MAX_MEDIA:
        await message.reply_text("Ese archivo pesa más de 20 MB. Envía uno más ligero.")
        return
    key = "welcome_media" if mode == "welcome_media" else "alive_media"
    status = await message.reply_text("⏳ Guardando...")
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    _drop_media(key)
    target = (MEDIA_DIR / f"{key}{MEDIA_EXT[media_type]}").resolve()
    path = await message.download(file_name=str(target))
    settings.put(key, {"type": media_type, "path": str(path or target)})
    _reset_wait()
    back = "set:pm" if mode == "welcome_media" else "set:alive"
    await status.edit_text(
        f"✅ Media guardada ({MEDIA_NAME[media_type]}).",
        reply_markup=InlineKeyboardMarkup([[_btn("« Volver", back)]]),
    )


# ---------- cambio de foto del bot ----------


@safe("cambio de foto", reply="alert")
async def _on_avatar(client, callback_query):
    if not _is_owner(callback_query.from_user):
        await callback_query.answer("Este bot es de uso privado.", show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "change":
        _wait_for("avatar")
        await callback_query.edit_message_text(
            "📷 <b>Envíame la nueva foto</b>\n\n"
            "Mándala como <b>foto normal</b>, no como archivo. Tienes 5 minutos.",
            reply_markup=_cancel("avatar:cancel"),
        )
    else:
        _reset_wait()
        await callback_query.edit_message_text(t("welcome"), reply_markup=_menu())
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
        report(e, "foto enviada al bot")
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
    _wait_for("broadcast")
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
            [[_btn("✅ Enviar", "bc:go"), _btn("✖ Cancelar", "bc:cancel")]]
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
        report(e, "broadcast")
        text = "❌ El broadcast falló. Revisa la consola."
    finally:
        _ctx["running"] = False
    try:
        await status.edit_text(text, reply_markup=_menu())
    except Exception as e:
        report(e, "resultado del broadcast", notify=False)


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
        await callback_query.edit_message_text(t("welcome"), reply_markup=_menu())
        await callback_query.answer()


# ---------- mensajes privados ----------


@safe("mensaje privado", reply="reply")
async def _on_private(client, message):
    """Mensajes del dueño en el chat del bot, según lo que esté esperando."""
    mode = _mode()
    if mode == "broadcast":
        await _confirm_broadcast(message)
    elif mode == "avatar":
        if message.photo:
            await _apply_photo(message)
        elif message.document:
            await message.reply_text("Envíala como <b>foto normal</b>, no como archivo.")
    elif mode in TEXT_BACK:
        await _save_text(message, mode)
    elif mode in ("welcome_media", "alive_media"):
        await _save_media(message, mode)
    elif message.photo:
        await message.reply_text("Pulsa /start y el botón para cambiar la foto.")


# ---------- PM Bot ----------


async def _pm_destination():
    if settings.get("pm_mode") == "log":
        return await get_log_chat(_ctx["userbot"])
    return _ctx["owner_id"]

async def _ban_spam(message, user, code, text):
    """Bloquea a quien escribe en un alfabeto prohibido, le explica el motivo y avisa en el log."""
    users.add(user)
    users.set_banned(user.id, True)
    label = antispam.label(code)
    try:
        await message.reply_text(await _render_spam(user, label))
    except Exception as e:
        report(e, "aviso de bloqueo antispam", notify=False)
    name = html.escape(user.first_name or "Sin nombre")
    username = f" @{html.escape(user.username)}" if user.username else ""
    await send_log(
        _ctx["userbot"],
        "🛡 <b>Antispam: usuario bloqueado</b>\n\n"
        f"<b>Usuario:</b> {name} (<code>{user.id}</code>){username}\n"
        f"<b>Motivo:</b> texto en {label}\n"
        f"<b>Mensaje:</b>\n<pre>{html.escape(text[:150])}</pre>\n\n"
        f"Para desbloquearlo, envía <code>/unban {user.id}</code> al bot.",
        html_text=True,
    )

@safe("mensaje de un usuario", reply=None)
async def _on_guest(client, message):
    """Mensaje de alguien que no es el dueño: antispam y, si pasa, se reenvía al dueño."""
    user = message.from_user
    if user.is_bot or message.outgoing or users.is_banned(user.id):
        return
    if settings.get("spam_enabled"):
        text = message.text or message.caption or ""
        code = antispam.detect(text, settings.get("spam_scripts"))
        if code:
            await _ban_spam(message, user, code, text)
            return
    if not settings.get("pm_enabled"):
        if _should_ack(user.id):
            await message.reply_text("ℹ️ Este bot no recibe mensajes por ahora.")
        return
    rate = _rate_state(user.id)
    if rate == "ignore":
        return
    token, _ = await get_assistant(_ctx["userbot"])
    destination = await _pm_destination()
    if rate == "limit":
        await message.reply_text("⏳ Vas muy rápido. Espera un momento antes de escribir otra vez.")
        name = html.escape(user.first_name or "Alguien")
        await bot_send(
            token,
            destination,
            f"⚠️ <b>{name}</b> (<code>{user.id}</code>) está enviando muchos mensajes. "
            "Responde <code>/ban</code> a uno de sus mensajes para bloquearlo.",
        )
        return
    users.add(user)
    try:
        result = await retry_flood(
            bot_api,
            token,
            "forwardMessage",
            chat_id=destination,
            from_chat_id=message.chat.id,
            message_id=message.id,
        )
    except Exception as e:
        report(e, "reenvío al dueño", notify=True)
        await message.reply_text("❌ No se pudo enviar tu mensaje. Inténtalo más tarde.")
        return
    users.link_pm(destination, result["result"]["message_id"], user.id)
    await message.reply_text("✅ Enviado")


async def _is_pm_reply(_, __, message):
    try:
        reply = message.reply_to_message
        return (
            reply is not None
            and _is_owner(message.from_user)
            and users.find_pm(message.chat.id, reply.id) is not None
        )
    except Exception as e:
        report(e, "filtro de respuestas", notify=False)
        return False


@safe("respuesta al usuario", reply="reply")
async def _on_pm_reply(client, message):
    """El dueño responde a un mensaje reenviado: se entrega a quien lo escribió."""
    user_id = users.find_pm(message.chat.id, message.reply_to_message.id)
    command = (message.text or "").strip().lower()
    if command in ("/ban", "/unban"):
        banned = command == "/ban"
        users.set_banned(user_id, banned)
        await message.reply_text(
            "🚫 Usuario bloqueado: ya no recibirás sus mensajes."
            if banned
            else "✅ Usuario desbloqueado."
        )
        return
    token, _ = await get_assistant(_ctx["userbot"])
    try:
        await retry_flood(
            bot_api,
            token,
            "copyMessage",
            chat_id=user_id,
            from_chat_id=message.chat.id,
            message_id=message.id,
        )
    except urllib.error.HTTPError as e:
        if e.code == 403:
            users.mark_blocked(user_id)
        report(e, "entrega de tu respuesta", notify=False)
        await message.reply_text(f"❌ No se pudo entregar: {html.escape(explain(e))}")
        return
    await message.reply_text("✅ Entregado")

@safe("desbloquear usuario", reply="reply")
async def _on_unban(client, message):
    """/unban ID: el dueño desbloquea a un usuario, en el chat del bot o en el grupo de logs."""
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.reply_text("Uso: <code>/unban ID</code>")
        return
    user_id = int(parts[1])
    if not users.is_banned(user_id):
        await message.reply_text(f"El usuario <code>{user_id}</code> no estaba bloqueado.")
        return
    users.set_banned(user_id, False)
    await message.reply_text(f"✅ Usuario <code>{user_id}</code> desbloqueado.")

def register(bot, userbot, owner_id, username):
    _ctx.update(
        userbot=userbot,
        owner_id=owner_id,
        username=username,
        owner_name=None,
        mode=None,
        until=0,
        started=time.time(),
        bc_msg=None,
        running=False,
    )
    owner = filters.create(lambda _, __, m: _is_owner(m.from_user))
    guest = filters.create(
        lambda _, __, m: (
            m.from_user is not None
            and not m.from_user.is_bot
            and not m.outgoing
            and not _is_owner(m.from_user)
        )
    )
    pm_reply = filters.create(_is_pm_reply)

    bot.add_handler(MessageHandler(_on_start, filters.command("start") & filters.private))
    bot.add_handler(MessageHandler(_on_pm_reply, pm_reply))
    bot.add_handler(
        MessageHandler(_on_private, filters.private & owner & ~filters.command("start"))
    )
    bot.add_handler(
        MessageHandler(
            _on_guest,
            filters.private & filters.incoming & guest & ~filters.command("start"),
        )
    )
    bot.add_handler(MessageHandler(_on_unban, filters.command("unban") & owner))
    bot.add_handler(CallbackQueryHandler(_on_avatar, filters.regex(r"^avatar:")))
    bot.add_handler(CallbackQueryHandler(_on_menu, filters.regex(r"^menu:")))
    bot.add_handler(CallbackQueryHandler(_on_lang, filters.regex(r"^lang:")))
    bot.add_handler(CallbackQueryHandler(_on_settings, filters.regex(r"^set:")))
    bot.add_handler(CallbackQueryHandler(_on_broadcast, filters.regex(r"^bc:")))