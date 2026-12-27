# kitdev/core/welcome.py

import asyncio
import html
import logging
import re
import secrets
import tempfile
import time
import urllib.error
from pathlib import Path

from pyrogram import enums, filters
from pyrogram.errors import RPCError
from pyrogram.handlers import CallbackQueryHandler, MessageHandler
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from kitdev import __version__
from kitdev.core import cmdprefix
from kitdev.core.access import ActorFlows, own_private
from kitdev.core import (
    adminbot,
    afk,
    antispam,
    autobackup,
    autodelete,
    broadcast,
    contacts,
    dbpanel,
    emoji,
    i18n,
    mentions,
    pmforward,
    pmpermit,
    settings,
    sudo,
    sudopanel,
    tz,
    users,
)
from kitdev.core.assistant import bot_api, bot_send, get_assistant, set_avatar
from kitdev.core.decorators import HELP
from kitdev.core.duration import format_duration
from kitdev.core.errors import explain_user, report, retry_flood, safe
from kitdev.core.i18n import t
from kitdev.core.logs import get_log_chat, send_log
from collections import deque

log = logging.getLogger("kitdev")

_flows = ActorFlows()
_OWNER_SECTIONS = frozenset({"sudo", "db", "autodel", "prefix", "bk", "pm", "pmp", "btns", "fmt", "spam", "texts", "admin"})

WAIT_SECONDS = 300
ALERT_LIMIT = 190  # Telegram corta los avisos a 200 caracteres
ACK_EVERY = 60  # segundos mínimos entre confirmaciones al mismo usuario
RATE_LIMIT = 5  # mensajes que un usuario puede enviar...
RATE_WINDOW = 60  # ...cada tantos segundos
MAX_MEDIA = 20 * 1024 * 1024
MEDIA_DIR = Path("data/media")
MEDIA_TYPES = ("photo", "animation", "video")
MEDIA_EXT = {"photo": ".jpg", "animation": ".mp4", "video": ".mp4"}
CUSTOM_EMOJI = re.compile(r'<emoji id="\d+">(.*?)</emoji>', re.S)
# Emoji premium en el HTML guardado: <emoji id="1">😀</emoji> o <tg-emoji emoji-id="1">😀</tg-emoji> (es el que genera Kurigram)
PREMIUM_TAG = re.compile(r'<(tg-emoji|emoji)\s+(?:emoji-)?id="(\d+)">(.*?)</\1>', re.S)

# máximo de zonas que se ofrecen como botones al buscar por ciudad
MAX_ZONE_BUTTONS = 10

# máximo de botones con enlace bajo la bienvenida (uno por fila)
MAX_START_BUTTONS = 10

# /start con este texto (enlace t.me/bot?start=settings) abre directamente los ajustes del dueño
SETTINGS_PAYLOAD = "settings"
MAX_BUTTON_TEXT = 40

# colores de los botones de inicio: palabra escrita -> nombre guardado -> estilo de Telegram
BUTTON_COLORS = {"verde": "green", "green": "green", "rojo": "red", "red": "red", "azul": "blue", "blue": "blue"}
BUTTON_STYLES = {"green": enums.ButtonStyle.SUCCESS, "red": enums.ButtonStyle.DANGER, "blue": enums.ButtonStyle.PRIMARY}
BUTTON_DOTS = {"green": "🟢", "red": "🔴", "blue": "🔵"}
EMOJI_ID = re.compile(r"\d{10,}")  # los ID de emoji personalizado son números largos, p. ej. 5368324170671202286
DEFAULT_EMOJI_ALT = "⭐"  # emoji normal que se ve donde no se puede mostrar el premium

# zonas rápidas del menú Zona horaria (se puede escribir cualquier otra)
TIMEZONES = (
    "America/Guayaquil",
    "America/Bogota",
    "America/Lima",
    "America/Mexico_City",
    "America/Argentina/Buenos_Aires",
    "Europe/Madrid",
    "America/New_York",
    "UTC",
)

# avisos que recibe quien escribe al bot (editables en Ajustes > PM Bot > Textos)
NOTICES = {"pm_off_text": "🔕", "pm_limit_text": "⏳", "pm_sent_text": "✅"}

TEXT_BACK = {
    "welcome_text": "set:pm",
    "alive_text": "set:alive",
    "spam_text": "set:spam",
    "pmp_text": "set:pmp",
    **{key: "set:texts" for key in NOTICES},
}

_ctx = {
    "userbot": None,
    "owner_id": None,
    "username": None,
    "owner_name": None,
    "started": 0,
    "running": False,
    "task": None,
    "acks": {},
    "hits": {},
    "flood": {},
}


# ---------- teclados ----------


RED, GREEN, BLUE, PLAIN = (
    enums.ButtonStyle.DANGER,
    enums.ButtonStyle.SUCCESS,
    enums.ButtonStyle.PRIMARY,
    enums.ButtonStyle.DEFAULT,
)
_RE_BACK = re.compile(r"^(menu:home|set:home|tz:home)$")
_RE_RED = re.compile(r":(off|clear|reset|reset_all|delmedia|del|stop|cancel|no)(:|$)")
_SENSITIVE_BUTTONS = {"menu:broadcast", "set:sudo", "set:db", "set:bk"}


def _style(text, data):
    """Verde para las secciones y acciones normales; azul para navegación/vistas;
    rojo para la selección actual, controles sensibles y acciones destructivas."""
    if _RE_RED.search(data) or text == t("cancel") or data in _SENSITIVE_BUTTONS:
        return RED
    if _RE_BACK.match(data) or text in (t("back"), t("return"), t("preview")) or data == "menu:stats":
        return BLUE
    if (data.startswith("lang:") or data.startswith("tz:set:")) and text.startswith("✅"):
        return RED
    return GREEN


def _btn(text, data, style=None):
    return InlineKeyboardButton(text, callback_data=data, style=_style(text, data) if style is None else style)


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
    return InlineKeyboardMarkup([[_btn(t("cancel"), data)]])


def _stop():
    return InlineKeyboardMarkup([[_btn(t("bc.stop_btn"), "bc:stop")]])


def _settings_menu(user=None):
    rows = [
        [_btn(t("settings.pm"), "set:pm"), _btn(t("settings.pmpermit"), "set:pmp")],
        [_btn(t("settings.alive"), "set:alive"), _btn(t("settings.admin"), "set:admin")],
        [_btn(t("settings.help"), "set:help"), _btn(t("settings.emojis"), "set:emoji")],
        [_btn(t("settings.afk"), "set:afk"), _btn(t("settings.backup"), "set:bk")],
        [_btn(t("settings.sanc"), "set:sanc")],
    ]
    if user is None or _is_owner(user):  # prefijo, sudo y base de datos son solo del dueño: un fullsudo no los ve
        rows.append(
            [_btn(t("settings.prefix"), "set:prefix"), _btn(t("settings.autodel"), "set:autodel"), _btn(t("settings.sudo"), "set:sudo")]
        )
        rows.append([_btn(t("settings.db"), "set:db")])
    if user is not None and not _is_owner(user):
        rows = [[button for button in row if button.callback_data.split(":")[1] not in _OWNER_SECTIONS] for row in rows]
        rows = [row for row in rows if row]
    rows.append([_btn(t("back"), "menu:home")])
    return InlineKeyboardMarkup(rows)


def _pm_menu():
    where = t("pm.where_bot") if settings.get("pm_mode") == "bot" else t("pm.where_log")
    return InlineKeyboardMarkup(
        [
            [_btn(t("activate"), "set:pm:on"), _btn(t("deactivate"), "set:pm:off")],
            [_btn(t("pm.receive_btn", where=where), "set:pm:mode")],
            [
                _btn(t("pm.welcome_btn"), "set:pm:welcome"),
                _btn(t("pm.media_btn"), "set:pm:media"),
            ],
            [_btn(t("btns.menu_btn"), "set:btns"), _btn(t("fmt.menu_btn"), "set:fmt")],
            [_btn(t("pm.texts_btn"), "set:texts")],
            [_btn(t("pm.antispam_btn"), "set:spam"), _btn(t("preview"), "set:pm:preview")],
            [_btn(t("back"), "set:home")],
        ]
    )


PMP_LIMIT_RANGE = (1, 10)


def _pmp_menu():
    limit = settings.get("pmp_limit")
    return InlineKeyboardMarkup(
        [
            [_btn(t("activate"), "set:pmp:on"), _btn(t("deactivate"), "set:pmp:off")],
            [_btn(t("pmp.text_btn"), "set:pmp:text"), _btn(t("pmp.media_btn"), "set:pmp:media")],
            [
                _btn("➖", "set:pmp:dec"),
                _btn(t("pmp.limit_btn", limit=limit), "set:pmp:limit"),
                _btn("➕", "set:pmp:inc"),
            ],
            [_btn(t("pmp.mode_btn", mode=_mode_label()), "set:pmp:mode")],
            [_btn(t("pmp.expire_btn", value=_expire_label()), "set:pmp:expire")],
            [_btn(t("pmf.toggle_btn", state=t("state.on") if settings.get("pmf_enabled") else t("state.off")), "set:pmp:fwd")],
            [_btn(t("gmf.toggle_btn", state=t("state.on") if settings.get("gmf_enabled") else t("state.off")), "set:pmp:gfwd")],
            [_btn(t("pmf.dest_btn", where=_pmf_where(short=True)), "set:pmp:dest")],
            [_btn(t("preview"), "set:pmp:preview")],
            [_btn(t("back"), "set:home")],
        ]
    )


def _mode_label():
    return t(f"pmp.mode_short_{pmpermit.mode()}")


def _mode_text():
    text = t("pmp.mode_status", mode=_mode_label(), detail=t(f"pmp.mode_detail_{pmpermit.mode()}"))
    if pmpermit.mode() == "userbot" and not emoji.is_premium():
        text += "\n" + t("pmp.mode_no_premium")
    return text


def _expire_label():
    days = pmpermit.expire_days()
    return t("pmp.expire_days", days=days) if days else t("pmp.expire_off")


def _pmf_where(short=False):
    chat = settings.get("pmf_chat")
    if not chat:
        return t("pmf.where_log")
    return str(chat) if short else f"<code>{chat}</code>"


def _help_menu():
    return InlineKeyboardMarkup(
        [
            [_btn(t("help.media_btn"), "set:help:media"), _btn(t("help.delmedia_btn"), "set:help:delmedia")],
            [_btn(t("eph.toggle_btn", state=t("state.on") if settings.get("ephemeral_enabled") else t("state.off")), "set:help:eph")],
            [_btn(t("back"), "set:home")],
        ]
    )


def _help_status():
    status = t("help.settings_status", prefix=cmdprefix.current(), media=_media_label("help_media"))
    ephemeral = t("eph.status", state=t("state.on") if settings.get("ephemeral_enabled") else t("state.off"))
    return f"{status}\n\n{ephemeral}"


def _alive_menu():
    return InlineKeyboardMarkup(
        [
            [
                _btn(t("alive.text_btn"), "set:alive:text"),
                _btn(t("alive.media_btn"), "set:alive:media"),
            ],
            [_btn(t("alive.delmedia_btn"), "set:alive:delmedia")],
            [_btn(t("back"), "set:home")],
        ]
    )


def _prompt_keyboard(back, reset=None, reset_label=None):
    row = []
    if reset:
        row.append(_btn(reset_label or t("reset"), reset))
    row.append(_btn(t("cancel"), back))
    return InlineKeyboardMarkup([row])


# ---------- textos ----------


def _pm_text():
    on = settings.get("pm_enabled")
    where = t("pm.in_bot") if settings.get("pm_mode") == "bot" else t("pm.in_log")
    return t("pm.status", state=t("state.on") if on else t("state.off"), where=where)


def _pmp_text():
    on = settings.get("pmp_enabled")
    status = t(
        "pmp.status",
        state=t("state.on") if on else t("state.off"),
        text=t("custom") if settings.get("pmp_text") else t("default"),
        media=_media_label("pmp_media"),
        limit=settings.get("pmp_limit"),
    )
    forward = t(
        "pmf.status",
        state=t("state.on") if settings.get("pmf_enabled") else t("state.off"),
        where=_pmf_where(),
    )
    groups = t("gmf.status", state=t("state.on") if settings.get("gmf_enabled") else t("state.off"))
    expire = t("pmp.expire_status", value=_expire_label())
    return f"{status}\n\n{_mode_text()}\n\n{expire}\n\n{forward}\n\n{groups}"


def _pmp_prompt():
    example = re.sub(r"</?(b|code)>", "", t("pmp.default_text"))
    return t("pmp.text_prompt", example=html.escape(example))


def _media_label(key):
    media = settings.get(key)
    return t(f"media.{media['type']}") if media else t("media.none")


def _alive_status():
    text = t("custom") if settings.get("alive_text") else t("default")
    return t("alive.status", text=text, media=_media_label("alive_media"))


def _welcome_prompt():
    return t("pm.welcome_prompt")


def _alive_prompt():
    example = re.sub(r"</?(b|code)>", "", t("alive.default_text"))
    return t("alive.prompt", example=html.escape(example))


def _media_prompt(title):
    return t("media.prompt", title=title)


def _default_welcome():
    return t("guest.welcome_on" if settings.get("pm_enabled") else "guest.welcome_off")


# ---------- utilidades ----------


def _is_owner(user):
    return user is not None and user.id == _ctx["owner_id"]


def _is_admin(user):
    """Tú o un fullsudo: pueden usar los menús y ajustes del asistente."""
    return _is_owner(user) or (user is not None and sudo.is_full(user.id))


def _mode():
    return _flows.current().get("mode")


def _wait_for(mode):
    _flows.reset()
    _flows.current().update(mode=mode, until=time.time() + WAIT_SECONDS)


def _reset_wait():
    _flows.reset()


def _uptime():
    return format_duration(time.time() - _ctx["started"])


def _rich(text, markup):
    """(mensaje rico, teclado que va debajo) con los botones dentro y con color, o None si no se puede."""
    from kitdev.core import inline  # import tardío: inline importa este módulo

    if not inline.rich_available():
        return None
    try:
        return inline.rich_message(text, markup, inside=True)
    except Exception as e:
        log.debug("No pude armar el menú como mensaje rico, se usa texto normal: %s", e)
        return None


async def _edit(callback_query, text, markup):
    """Edita el menú: como mensaje rico (botones dentro, con color) y, si no se puede, como texto normal."""
    pair = _rich(text, markup)
    if pair:
        try:
            await callback_query.edit_message_text(rich_message=pair[0], reply_markup=pair[1])
            return
        except Exception as e:
            if getattr(e, "ID", "") == "MESSAGE_NOT_MODIFIED":
                return
            log.debug("El menú no se pudo editar como mensaje rico, se usa texto normal: %s", e)
    try:
        await callback_query.edit_message_text(text, reply_markup=markup)
    except Exception as e:
        if getattr(e, "ID", "") == "MESSAGE_NOT_MODIFIED":
            return
        message = callback_query.message
        if not (message and getattr(message, "rich_message", None)):
            raise
        # El mensaje es rico y no se editó a texto normal: se reemplaza por uno nuevo
        log.debug("No se pudo editar un mensaje rico a texto normal (%s); se envía uno nuevo", e)
        await message.reply_text(text, reply_markup=markup)
        try:
            await message.delete()
        except Exception:
            pass


async def _edit_message(message, text, markup):
    """Igual que _edit, para un mensaje que ya tenemos (p. ej. el de «enviando…» de la difusión)."""
    pair = _rich(text, markup)
    if pair:
        try:
            await message.edit_text(rich_message=pair[0], reply_markup=pair[1])
            return
        except Exception as e:
            if getattr(e, "ID", "") == "MESSAGE_NOT_MODIFIED":
                return
            log.debug("El mensaje no se pudo editar como rico, se usa texto normal: %s", e)
    await message.edit_text(text, reply_markup=markup)


async def _reply(message, text, markup=None):
    """Responde con un menú nuevo: mensaje rico con los botones dentro y, si no se puede, texto normal."""
    pair = _rich(text, markup) if markup is not None else None
    if pair:
        try:
            return await message.reply_rich(pair[0], reply_markup=pair[1])
        except Exception as e:
            log.debug("El menú no se pudo enviar como mensaje rico, se usa texto normal: %s", e)
    return await message.reply_text(text, reply_markup=markup)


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
        _ctx["owner_name"] = name[:40]
    return _ctx["owner_name"] or t("owner_fallback")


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
    name = " ".join(filter(None, [me.first_name, me.last_name])).strip()[:20] or t("stats.no_name")
    username = f"@{me.username}" if me.username else t("stats.no_username")
    phone = f"+{me.phone_number.lstrip('+')}" if me.phone_number else t("stats.hidden")
    text = t(
        "stats.text",
        name=name,
        username=username,
        id=me.id,
        phone=phone,
        premium=t("yes") if me.is_premium else t("no"),
        uptime=_uptime(),
        users=await users.count(),
        commands=len(HELP),
        version=__version__,
    )
    return text[:ALERT_LIMIT]


# ---------- bienvenida ----------


async def _fill(template, user, custom=False, **extra):
    """Rellena {me}, {mention} y las variables extra de un texto para quien escribe al bot."""
    guest = html.escape(user.first_name or t("friend"))
    mention = f'<a href="tg://user?id={user.id}">{guest}</a>'
    text = template
    for key, value in extra.items():
        text = text.replace("{" + key + "}", html.escape(value))
    text = text.replace("{me}", html.escape(await _owner_name()))
    text = text.replace("{mention}", mention)
    # Por defecto se deja el emoji normal; con custom=True el texto conserva sus emojis premium
    return text if custom else CUSTOM_EMOJI.sub(r"\1", text)


async def _notice(user, key):
    """Aviso configurable (o el de por defecto) para quien escribe al bot."""
    return await _fill(settings.get(key) or t(f"notice.{key}"), user)


async def _render_welcome(user, premium=False):
    """Bienvenida lista para enviar: con emojis premium (`premium`) o con los emojis normales."""
    text = await _fill(settings.get("welcome_text") or _default_welcome(), user, custom=True)
    if premium:
        return PREMIUM_TAG.sub(r'<tg-emoji emoji-id="\2">\3</tg-emoji>', text)
    return PREMIUM_TAG.sub(r"\3", text)


def _start_markup(icons=None):
    """Botones con enlace de la bienvenida; None si no hay ninguno configurado.

    `icons` decide si llevan su emoji premium delante (por defecto, lo que diga el ajuste).
    """
    if icons is None:
        icons = bool(settings.get("start_btn_premium"))
    rows = []
    for b in settings.get("start_buttons"):
        if not (b.get("text") and b.get("url")):
            continue
        emoji_id = b.get("emoji") if icons else None
        button = InlineKeyboardButton(
            b["text"],
            url=b["url"],
            style=BUTTON_STYLES.get(b.get("color"), enums.ButtonStyle.DEFAULT),
            icon_custom_emoji_id=str(emoji_id) if emoji_id else None,
        )
        if emoji_id:
            button.emoji_alt = b.get("emoji_alt") or DEFAULT_EMOJI_ALT  # lo usa el botón dentro del mensaje rico
        rows.append([button])
    return InlineKeyboardMarkup(rows) if rows else None


async def _deliver_classic(message, text, markup, keep_buttons=False):
    """Bienvenida de siempre: texto, o media con el texto de pie, y el teclado inline debajo.

    Si Telegram rechaza los botones se envía sin ellos, salvo con `keep_buttons` (entonces el error sube
    para que quien llama pruebe los botones sin emoji premium en vez de perderlos).
    """
    media = settings.get("welcome_media")

    async def send(method, *args, **kwargs):
        try:
            return await method(*args, reply_markup=markup, **kwargs)
        except RPCError as e:
            if markup is None or keep_buttons:
                raise
            # Un botón que Telegram rechaza no debe dejar sin bienvenida a nadie
            log.warning("Botones de inicio rechazados, se envía sin ellos: %s", e)
            return await method(*args, **kwargs)

    if media and Path(media["path"]).exists():
        senders = {
            "photo": message.reply_photo,
            "video": message.reply_video,
            "animation": message.reply_animation,
        }
        sender = senders[media["type"]]
        if len(text) <= 1000:
            await send(sender, media["path"], caption=text)
            return
        await sender(media["path"])
    await send(message.reply_text, text)


async def _deliver_rich(message, text, markup):
    """Bienvenida como mensaje rico: media arriba, tablas y, si se eligió, los botones dentro del mensaje."""
    from kitdev.core import inline  # import tardío: inline importa este módulo

    media = settings.get("welcome_media")
    pair = (media["type"], media["path"]) if media and Path(media["path"]).exists() else None
    rich, below = inline.rich_message(
        text,
        markup,
        pair,
        inside=bool(settings.get("start_btn_rich")),
        compact=bool(settings.get("welcome_compact")),
    )
    await message.reply_rich(rich, reply_markup=below)


async def _send_welcome(message, user):
    """Envía la bienvenida con el formato elegido; si Telegram lo rechaza, prueba uno más simple."""
    markup = _start_markup(icons=False)
    rich = bool(settings.get("welcome_rich") or (markup and settings.get("start_btn_rich")))
    premium = bool(settings.get("welcome_premium"))
    icons = bool(settings.get("start_btn_premium")) and any(b.get("emoji") for b in settings.get("start_buttons"))
    attempts = [(rich, premium, icons)]
    if icons:
        attempts.append((rich, premium, False))  # botones sin su emoji premium
    if premium:
        attempts.append((rich, False, False))  # texto sin emojis premium
    if rich:
        attempts.append((False, False, False))  # mensaje de siempre
    error = None
    for use_rich, use_premium, use_icons in dict.fromkeys(attempts):
        text = await _render_welcome(user, use_premium)
        buttons = _start_markup(icons=use_icons)
        try:
            if use_rich:
                await _deliver_rich(message, text, buttons)
            else:
                await _deliver_classic(message, text, buttons, keep_buttons=use_icons)
            return
        except RPCError as e:
            error = e
            log.warning(
                "Bienvenida rechazada (rica=%s, premium=%s, iconos=%s), se prueba algo más simple: %s",
                use_rich,
                use_premium,
                use_icons,
                e,
            )
    raise error


# ---------- /start y menú principal ----------


@safe("asistente /start", reply=None)
@_flows.bound
async def _on_start(client, message):
    if not _is_admin(message.from_user):
        user = message.from_user
        if user and not await users.is_banned(user.id):
            await users.add(user)
            await contacts.capture(client, user, "bot")
            await _send_welcome(message, user)
        return
    _reset_wait()
    if message.command[1:2] == [SETTINGS_PAYLOAD]:
        await _reply(message, t("settings.title"), _settings_menu(message.from_user))
        return
    await _reply(message, t("welcome"), _menu())


@safe("menú del asistente", reply="alert")
@_flows.bound
async def _on_menu(client, callback_query):
    if not own_private(callback_query) or not _is_admin(callback_query.from_user):
        await callback_query.answer(t("private"), show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "stats":
        try:
            text = await _stats_text()
        except Exception as e:
            report(e, "estadísticas")
            text = t("stats.error")
        await callback_query.answer(text, show_alert=True)
    elif action == "broadcast":
        await _ask_broadcast(callback_query)
    elif action == "settings":
        _reset_wait()
        await _edit(callback_query, t("settings.title"), _settings_menu(callback_query.from_user))
        await callback_query.answer()
    elif action == "home":
        _reset_wait()
        await _edit(callback_query, t("welcome"), _menu())
        await callback_query.answer()
    elif action == "language":
        _reset_wait()
        await _edit(callback_query, t("lang.title"), _lang_menu())
        await callback_query.answer()
    elif action == "timezone":
        _reset_wait()
        await _edit(callback_query, _tz_text(), _tz_menu())
        await callback_query.answer()
    else:
        await callback_query.answer(t("coming_soon"))

@safe("idioma del asistente", reply="alert")
@_flows.bound
async def _on_lang(client, callback_query):
    if not own_private(callback_query) or not _is_admin(callback_query.from_user):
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


# ---------- zona horaria ----------


def _tz_text():
    return t("tz.status", zone=tz.current(), now=tz.local_time())


def _tz_menu():
    current = tz.current()
    buttons = [
        _btn(
            ("✅ " if zone == current else "") + zone.split("/")[-1].replace("_", " "),
            f"tz:set:{zone}",
        )
        for zone in TIMEZONES
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([_btn(t("tz.custom_btn"), "tz:custom")])
    rows.append([_btn(t("back"), "menu:home")])
    return InlineKeyboardMarkup(rows)


@safe("zona horaria del asistente", reply="alert")
@_flows.bound
async def _on_tz(client, callback_query):
    if not own_private(callback_query) or not _is_admin(callback_query.from_user):
        await callback_query.answer(t("private"), show_alert=True)
        return
    parts = callback_query.data.split(":", 2)[1:]
    action = parts[0]
    value = parts[1] if len(parts) > 1 else None
    _reset_wait()
    toast = None
    if action == "set" and tz.valid(value):
        settings.put("timezone", tz.valid(value))
        toast = t("tz.toast", zone=tz.current())
    elif action == "reset":
        settings.reset("timezone")
        toast = t("tz.toast", zone=tz.current())
    elif action == "custom":
        _wait_for("timezone")
        await _edit(
            callback_query,
            t("tz.prompt", zone=tz.current()),
            _prompt_keyboard("tz:home", "tz:reset", "↩ UTC"),
        )
        await callback_query.answer()
        return
    await _edit(callback_query, _tz_text(), _tz_menu())
    await callback_query.answer(toast)


async def _save_timezone(message):
    if not message.text:
        await message.reply_text(t("send_text"))
        return
    query = message.text.strip()
    matches = tz.search(query)
    shown = html.escape(query[:40])
    if not matches:
        await message.reply_text(t("tz.invalid"))  # sigue esperando otra zona
        return
    if len(matches) > MAX_ZONE_BUTTONS:
        await message.reply_text(t("tz.too_many", count=len(matches), query=shown))
        return
    if len(matches) > 1:
        rows = [[_btn(zone, f"tz:set:{zone}")] for zone in matches]
        await _reply(message, t("tz.choose", query=shown), InlineKeyboardMarkup(rows))
        return
    zone = matches[0]
    settings.put("timezone", zone)
    _reset_wait()
    await _reply(message, t("tz.saved", zone=zone, now=tz.local_time()), InlineKeyboardMarkup([[_btn(t("return"), "tz:home")]]))


# ---------- autoborrado de las respuestas de tus comandos ----------


def _autodel_text():
    current = autodelete.seconds()
    prefix = html.escape(cmdprefix.current())
    kept = ", ".join(f"<code>{prefix}{name}</code>" for name in ("alive", "help", "info", "id", "snip"))
    return t(
        "autodel.settings",
        state=t("autodel.state_on", seconds=current) if current else t("autodel.state_off"),
        prefix=prefix,
        kept=kept,
    )


def _autodel_menu():
    current = autodelete.seconds()

    def option(label, data, selected, color):
        return _btn(("✅ " if selected else "") + label, data, style=RED if selected else color)

    return InlineKeyboardMarkup(
        [
            [
                option(t("autodel.off_btn"), "set:autodel:off", current == 0, RED),
                *[option(t("autodel.sec_btn", seconds=n), f"set:autodel:{n}", current == n, GREEN) for n in autodelete.OPTIONS],
            ],
            [_btn(t("back"), "set:home")],
        ]
    )


async def _autodel(callback_query, action):
    toast = None
    if action == "off":
        autodelete.set_seconds(0)
        toast = t("autodel.set_off")
    elif action and action.isdigit() and int(action) in autodelete.OPTIONS:
        autodelete.set_seconds(int(action))
        toast = t("autodel.set_on", seconds=int(action))
    await _edit(callback_query, _autodel_text(), _autodel_menu())
    return toast


# ---------- prefijo de los comandos ----------


def _prefix_text():
    custom = cmdprefix.custom()
    return t(
        "prefix.settings",
        prefix=html.escape(cmdprefix.current()),
        source=t("prefix.src_set") if custom else t("prefix.src_env"),
        env=html.escape(cmdprefix.default()),
    )


def _prefix_menu():
    first = [_btn(t("prefix.change_btn"), "set:prefix:change")]
    if cmdprefix.custom():
        first.append(_btn(t("prefix.reset_btn", env=cmdprefix.default()), "set:prefix:reset"))
    return InlineKeyboardMarkup([first, [_btn(t("back"), "set:home")]])


async def _prefix(callback_query, action):
    toast = None
    if action == "change":
        _wait_for("prefix")
        await _edit(
            callback_query,
            t("prefix.prompt", prefix=html.escape(cmdprefix.current())),
            _prompt_keyboard("set:prefix"),
        )
        return None
    if action == "reset":
        cmdprefix.reset()
        toast = t("prefix.reset_done", prefix=cmdprefix.current())
    await _edit(callback_query, _prefix_text(), _prefix_menu())
    return toast


async def _save_prefix(message):
    if not _is_owner(message.from_user):  # solo el dueño cambia cómo se escriben sus comandos
        return
    text = str(message.text or "").strip()
    if not cmdprefix.valid(text):
        await message.reply_text(t("prefix.err"))  # sigue esperando otro prefijo
        return
    if text == cmdprefix.default():
        cmdprefix.reset()  # es el del .env: no hace falta guardar nada aparte
    else:
        cmdprefix.set_custom(text)
    _reset_wait()
    await _reply(
        message,
        t("prefix.saved", prefix=html.escape(text)),
        InlineKeyboardMarkup([[_btn(t("return"), "set:prefix")]]),
    )


def _afk_text():
    return t("afk.settings", seconds=afk.cooldown(), min=afk.MIN_COOLDOWN)


def _afk_menu():
    return InlineKeyboardMarkup(
        [
            [_btn(t("afk.time_btn", seconds=afk.cooldown()), "set:afk:time")],
            [_btn(t("afk.reset_btn", seconds=afk.MIN_COOLDOWN), "set:afk:reset")],
            [_btn(t("back"), "set:home")],
        ]
    )


async def _afk(callback_query, action):
    toast = None
    if action == "time":
        _wait_for("afk_cooldown")
        await _edit(
            callback_query,
            t("afk.time_prompt", seconds=afk.cooldown(), min=afk.MIN_COOLDOWN),
            _prompt_keyboard("set:afk", "set:afk:reset", t("afk.reset_btn", seconds=afk.MIN_COOLDOWN)),
        )
        return None
    if action == "reset":
        settings.reset("afk_cooldown")
        toast = t("afk.reset_done", seconds=afk.MIN_COOLDOWN)
    await _edit(callback_query, _afk_text(), _afk_menu())
    return toast


async def _save_afk_cooldown(message):
    text = (message.text or "").strip()
    if not re.fullmatch(r"\d{1,12}", text):
        await message.reply_text(t("afk.err_number"))  # sigue esperando otro valor
        return
    seconds = int(text)
    if seconds < afk.MIN_COOLDOWN:
        await message.reply_text(t("afk.err_min", min=afk.MIN_COOLDOWN))
        return
    settings.put("afk_cooldown", seconds)
    _reset_wait()
    await _reply(message, t("afk.saved", seconds=seconds), InlineKeyboardMarkup([[_btn(t("return"), "set:afk")]]))


def _fmt_state(value):
    return t("state.on") if value else t("state.off")


def _fmt_status():
    text = t(
        "fmt.status",
        text=t("fmt.rich") if settings.get("welcome_rich") else t("fmt.normal"),
        compact=_fmt_state(settings.get("welcome_compact")),
        buttons=t("fmt.rich_buttons") if settings.get("start_btn_rich") else t("fmt.inline"),
        premium=_fmt_state(settings.get("welcome_premium")),
        btnemoji=_fmt_state(settings.get("start_btn_premium")),
    )
    if (settings.get("welcome_premium") or settings.get("start_btn_premium")) and not emoji.is_premium():
        text += "\n\n" + t("fmt.no_premium")
    return text


def _fmt_menu():
    rows = [
        [_btn(t("fmt.text_btn", state=t("fmt.rich") if settings.get("welcome_rich") else t("fmt.normal")), "set:fmt:text")],
        [_btn(t("fmt.compact_btn", state=_fmt_state(settings.get("welcome_compact"))), "set:fmt:compact")],
        [_btn(t("fmt.buttons_btn", state=t("fmt.rich_buttons") if settings.get("start_btn_rich") else t("fmt.inline")), "set:fmt:buttons")],
        [_btn(t("fmt.premium_btn", state=_fmt_state(settings.get("welcome_premium"))), "set:fmt:premium")],
        [_btn(t("fmt.btnemoji_btn", state=_fmt_state(settings.get("start_btn_premium"))), "set:fmt:btnemoji")],
        [_btn(t("preview"), "set:pm:preview")],
        [_btn(t("back"), "set:pm")],
    ]
    return InlineKeyboardMarkup(rows)


FMT_KEYS = {
    "text": "welcome_rich",
    "compact": "welcome_compact",
    "buttons": "start_btn_rich",
    "premium": "welcome_premium",
    "btnemoji": "start_btn_premium",
}


async def _fmt(callback_query, action):
    toast = None
    key = FMT_KEYS.get(action)
    if key:
        settings.put(key, not settings.get(key))
        toast = t("fmt.saved")
    await _edit(callback_query, _fmt_status(), _fmt_menu())
    return toast


def _btns_list():
    return settings.get("start_buttons")


def _btns_text():
    buttons = _btns_list()
    if not buttons:
        return t("btns.status_none", max=MAX_START_BUTTONS)
    lines = "\n".join(
        f"{i}. {BUTTON_DOTS.get(b.get('color'), '▫️')} {html.escape(b.get('emoji_alt') or DEFAULT_EMOJI_ALT) + ' ' if b.get('emoji') else ''}"
        f"{html.escape(b['text'])} → <code>{html.escape(b['url'])}</code>"
        for i, b in enumerate(buttons, 1)
    )
    return t("btns.status", count=len(buttons), max=MAX_START_BUTTONS, list=lines)


def _btns_menu():
    buttons = _btns_list()
    rows = [[_btn(t("btns.del_btn", text=b["text"][:28]), f"set:btns:del:{i}")] for i, b in enumerate(buttons)]
    if len(buttons) < MAX_START_BUTTONS:
        rows.append([_btn(t("btns.add_btn"), "set:btns:add")])
    if buttons:
        rows.append([_btn(t("btns.clear_btn"), "set:btns:clear"), _btn(t("preview"), "set:pm:preview")])
    rows.append([_btn(t("back"), "set:pm")])
    return InlineKeyboardMarkup(rows)


def _norm_url(raw):
    """Enlace válido para un botón, o None. Acepta https://, http://, tg://, t.me/... y @usuario."""
    raw = raw.strip()
    if re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{3,31}", raw):
        return "https://t.me/" + raw[1:]
    if re.match(r"(?:t|telegram)\.me/\S+$", raw, re.I):
        return "https://" + raw
    if re.fullmatch(r"https?://[^\s/]+\.[^\s/]+\S*", raw, re.I) or re.fullmatch(r"tg://\S+", raw, re.I):
        return raw
    return None


def _line_emojis(text, entities):
    """{nº de línea: (id, emoji alterno, caracteres a quitar)} para los emojis premium que abren una línea."""
    customs = {e.offset: e for e in (entities or []) if e.type == enums.MessageEntityType.CUSTOM_EMOJI}
    found, start = {}, 0  # `start`: dónde empieza la línea, en unidades UTF-16 (como cuenta Telegram)
    if not customs:
        return found
    for n, line in enumerate(text.split("\n")):
        units = line.encode("utf-16-le")
        lead = len(line) - len(line.lstrip(" "))
        entity = customs.get(start + lead)
        if entity:
            alt = units[2 * lead : 2 * (lead + entity.length)].decode("utf-16-le")
            found[n] = (str(entity.custom_emoji_id), alt, lead + len(alt))
        start += len(units) // 2 + 1
    return found


def parse_buttons(text, entities=None):
    """Líneas «Texto | enlace | color | ID de emoji» -> (botones válidos, líneas inválidas).

    El color y el ID son opcionales y van al final, en cualquier orden. El emoji premium también puede ir
    pegado al inicio de la línea (`entities` son las entidades del mensaje).
    """
    good, bad = [], []
    emojis = _line_emojis(text or "", entities)
    for n, raw in enumerate((text or "").split("\n")):
        line, emoji = raw.strip(), None
        if n in emojis:
            emoji_id, alt, cut = emojis[n]
            line, emoji = raw[cut:].strip(), (emoji_id, alt)
        if not line:
            if raw.strip():
                bad.append(raw.strip())  # solo traía el emoji
            continue
        parts = [p.strip() for p in line.split("|")]
        color, typed_id = None, False
        while len(parts) >= 3:
            tail = parts[-1].lower()
            if color is None and tail in BUTTON_COLORS:
                color = BUTTON_COLORS[parts.pop().lower()]
            elif not typed_id and EMOJI_ID.fullmatch(tail):
                value = parts.pop()
                typed_id = True
                if emoji is None:  # si ya vino el emoji pegado al inicio, ese manda
                    emoji = (value, DEFAULT_EMOJI_ALT)
            else:
                break
        label = " | ".join(parts[:-1])
        url = _norm_url(parts[-1]) if len(parts) >= 2 else None
        if not label or len(label) > MAX_BUTTON_TEXT or not url:
            bad.append(raw.strip())
        else:
            button = {"text": label, "url": url}
            if color:
                button["color"] = color
            if emoji:
                button["emoji"], button["emoji_alt"] = emoji
            good.append(button)
    return good, bad


async def _btns(callback_query, action):
    toast = None
    buttons = list(_btns_list())
    if action == "add":
        if len(buttons) >= MAX_START_BUTTONS:
            return t("btns.full", max=MAX_START_BUTTONS)
        _wait_for("btns_add")
        await _edit(
            callback_query,
            t("btns.prompt", max=MAX_START_BUTTONS, free=MAX_START_BUTTONS - len(buttons), limit=MAX_BUTTON_TEXT),
            _prompt_keyboard("set:btns"),
        )
        return None
    if action == "del":
        parts = callback_query.data.split(":")
        index = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else -1
        if 0 <= index < len(buttons):
            buttons.pop(index)
            settings.put("start_buttons", buttons)
            toast = t("btns.deleted")
    elif action == "clear":
        settings.put("start_buttons", [])
        toast = t("btns.cleared")
    await _edit(callback_query, _btns_text(), _btns_menu())
    return toast


async def _save_btns(message):
    good, bad = parse_buttons(message.text, message.entities)
    if not good:
        await message.reply_text(t("btns.err_format"))  # sigue esperando otro mensaje
        return
    buttons = list(_btns_list())
    room = MAX_START_BUTTONS - len(buttons)
    added, extra = good[:room], good[room:]
    settings.put("start_buttons", buttons + added)
    _reset_wait()
    notes = []
    if bad:
        notes.append(t("btns.skipped_bad", lines="\n".join(f"• {html.escape(x)}" for x in bad)))
    if extra:
        notes.append(t("btns.skipped_full", count=len(extra), max=MAX_START_BUTTONS))
    text = t("btns.saved", count=len(added))
    if notes:
        text += "\n\n" + "\n\n".join(notes)
    await _reply(message, text, InlineKeyboardMarkup([[_btn(t("return"), "set:btns")]]))


async def _save_pmp_expire(message):
    text = (message.text or "").strip()
    if not re.fullmatch(r"\d{1,6}", text):
        await message.reply_text(t("pmp.expire_err"))  # sigue esperando otro valor
        return
    settings.put("pmp_expire_days", int(text))
    _reset_wait()
    await _reply(message, t("pmp.expire_saved", value=_expire_label()), InlineKeyboardMarkup([[_btn(t("return"), "set:pmp")]]))


async def _check_pmf(bot, chat):
    """Comprueba el destino del reenvío (el elegido o el grupo de logs). Devuelve el aviso de error o None."""
    userbot = _ctx["userbot"]
    target = chat or await get_log_chat(userbot)
    _, error = await pmforward.check_destination(userbot, bot, target, _ctx["username"])
    return t(f"pmf.err_{error}", bot=_ctx["username"]) if error else None


async def _save_pmf_chat(client, message):
    if not message.text:
        await message.reply_text(t("send_text"))
        return
    chat = pmforward.parse_chat(message.text)
    if chat is None:
        await message.reply_text(t("pmf.err_invalid"))  # sigue esperando otro valor
        return
    userbot = _ctx["userbot"]
    chat_id, error = await pmforward.check_destination(userbot, client, chat, _ctx["username"])
    if error:
        await message.reply_text(t(f"pmf.err_{error}", bot=_ctx["username"]))  # sigue esperando
        return
    settings.put("pmf_chat", chat_id)
    _reset_wait()
    await _reply(message, t("pmf.dest_saved", chat=chat_id), InlineKeyboardMarkup([[_btn(t("return"), "set:pmp")]]))


# ---------- ajustes: PM Bot y Alive ----------


async def _pm(callback_query, action):
    toast = None
    if action == "on":
        settings.put("pm_enabled", True)
        toast = t("pm.on")
    elif action == "off":
        settings.put("pm_enabled", False)
        toast = t("pm.off")
    elif action == "mode":
        new = "log" if settings.get("pm_mode") == "bot" else "bot"
        settings.put("pm_mode", new)
        toast = t("pm.to_log") if new == "log" else t("pm.to_bot")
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
        toast = t("pm.welcome_reset")
    elif action == "media":
        _wait_for("welcome_media")
        await _edit(
            callback_query,
            _media_prompt(t("pm.media_title")),
            _prompt_keyboard("set:pm", "set:pm:media_delete", t("delete_media")),
        )
        return None
    elif action == "media_delete":
        _drop_media("welcome_media")
        toast = t("media.deleted")
    elif action == "preview":
        await _send_welcome(callback_query.message, callback_query.from_user)
        return t("preview_sent")
    await _edit(callback_query, _pm_text(), _pm_menu())
    return toast


async def _send_pmp_preview(message, user):
    template = settings.get("pmp_text") or pmpermit.default_text()
    owner = await _owner_name()
    markup = pmpermit.preview_keyboard() if pmpermit.mode() == "inline" else None  # tu cuenta no envía botones
    media = settings.get("pmp_media")
    # Con emojis premium se intenta primero como están; si Telegram los rechaza, con los emojis normales
    for custom in ([None, False] if pmpermit.uses_custom(template) else [False]):
        text = pmpermit.render(template, user.first_name, user.id, 1, settings.get("pmp_limit"), owner, custom=custom)
        try:
            if media and Path(media["path"]).exists():
                senders = {
                    "photo": message.reply_photo,
                    "video": message.reply_video,
                    "animation": message.reply_animation,
                }
                await senders[media["type"]](media["path"], caption=pmpermit._cut(text, 1000), reply_markup=markup)
            else:
                await message.reply_text(text, reply_markup=markup)
            return
        except Exception:
            if custom is False:
                raise


async def _pmp(callback_query, action):
    toast = None
    low, high = PMP_LIMIT_RANGE
    if action == "on":
        settings.put("pmp_enabled", True)
        toast = t("pmp.on")
    elif action == "off":
        settings.put("pmp_enabled", False)
        toast = t("pmp.off")
    elif action in ("dec", "inc"):
        limit = settings.get("pmp_limit") + (1 if action == "inc" else -1)
        settings.put("pmp_limit", max(low, min(high, limit)))
        toast = t("pmp.limit_toast", limit=settings.get("pmp_limit"))
    elif action == "limit":
        toast = t("pmp.limit_hint", low=low, high=high)
    elif action == "text":
        _wait_for("pmp_text")
        await _edit(
            callback_query,
            _pmp_prompt(),
            _prompt_keyboard("set:pmp", "set:pmp:text_reset"),
        )
        return None
    elif action == "text_reset":
        settings.reset("pmp_text")
        toast = t("pmp.text_reset")
    elif action == "media":
        _wait_for("pmp_media")
        await _edit(
            callback_query,
            _media_prompt(t("pmp.media_title")),
            _prompt_keyboard("set:pmp", "set:pmp:media_delete", t("delete_media")),
        )
        return None
    elif action == "media_delete":
        _drop_media("pmp_media")
        toast = t("media.deleted")
    elif action == "preview":
        await _send_pmp_preview(callback_query.message, callback_query.from_user)
        return t("preview_sent")
    elif action == "mode":
        new = "userbot" if pmpermit.mode() == "inline" else "inline"
        settings.put("pmp_mode", new)
        toast = t(f"pmp.mode_toast_{new}")
    elif action == "expire":
        _wait_for("pmp_expire")
        await _edit(
            callback_query,
            t("pmp.expire_prompt", value=_expire_label()),
            _prompt_keyboard("set:pmp", "set:pmp:expire_reset", t("pmp.expire_reset_btn")),
        )
        return None
    elif action == "expire_reset":
        settings.reset("pmp_expire_days")
        toast = t("pmp.expire_reset_toast")
    elif action == "fwd":
        if settings.get("pmf_enabled"):
            settings.put("pmf_enabled", False)
            toast = t("pmf.off")
        else:
            # Antes de activarlo se comprueba el destino, para avisar ya si algo falta
            error = await _check_pmf(callback_query._client, settings.get("pmf_chat"))
            if error:
                await callback_query.answer(error, show_alert=True)
                return None
            settings.put("pmf_enabled", True)
            toast = t("pmf.on")
    elif action == "gfwd":
        if settings.get("gmf_enabled"):
            settings.put("gmf_enabled", False)
            toast = t("gmf.off")
        else:
            error = await _check_pmf(callback_query._client, settings.get("pmf_chat"))
            if error:
                await callback_query.answer(error, show_alert=True)
                return None
            settings.put("gmf_enabled", True)
            toast = t("gmf.on")
    elif action == "dest":
        _wait_for("pmf_chat")
        await _edit(
            callback_query,
            t("pmf.dest_prompt", where=_pmf_where()),
            _prompt_keyboard("set:pmp", "set:pmp:dest_reset", t("pmf.use_log_btn")),
        )
        return None
    elif action == "dest_reset":
        settings.reset("pmf_chat")
        toast = t("pmf.dest_reset")
    await _edit(callback_query, _pmp_text(), _pmp_menu())
    return toast


async def _help(callback_query, action):
    toast = None
    if action == "media":
        _wait_for("help_media")
        await _edit(
            callback_query,
            _media_prompt(t("help.media_title")),
            _prompt_keyboard("set:help", "set:help:delmedia", t("delete_media")),
        )
        return None
    if action == "delmedia":
        _drop_media("help_media")
        toast = t("media.deleted")
    elif action == "eph":
        on = not settings.get("ephemeral_enabled")
        settings.put("ephemeral_enabled", on)
        toast = t("eph.on") if on else t("eph.off")
    await _edit(callback_query, _help_status(), _help_menu())
    return toast


def _emoji_menu():
    buttons = []
    for name, label in emoji.INFO_LABELS.items():
        char, premium_id = emoji.current(name)
        mark = " 💎" if premium_id else ""
        buttons.append(_btn(f"{char} {t(label)}{mark}", f"set:emoji:{name}"))
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([_btn(t("emoji.reset_all_btn"), "set:emoji:reset_all")])
    rows.append([_btn(t("back"), "set:home")])
    return InlineKeyboardMarkup(rows)


def _emoji_status_text():
    return t("emoji.status", count=emoji.custom_count())


def _emoji_label(name):
    char, premium_id = emoji.current(name)
    kind = t("emoji.kind_premium") if premium_id else t("emoji.kind_normal")
    return f"{char} ({kind})"


async def _emoji(callback_query, action):
    toast = None
    if action in emoji.INFO_LABELS:
        _wait_for(f"emoji:{action}")
        await _edit(
            callback_query,
            t("emoji.prompt", section=t(emoji.INFO_LABELS[action]), current=_emoji_label(action)),
            _prompt_keyboard("set:emoji", f"set:emoji:r_{action}", t("emoji.default_btn")),
        )
        return None
    if action and action.startswith("r_") and action[2:] in emoji.INFO_LABELS:
        emoji.reset(action[2:])
        toast = t("emoji.reset_toast")
    elif action == "reset_all":
        emoji.reset_all()
        toast = t("emoji.reset_all_toast")
    await _edit(callback_query, _emoji_status_text(), _emoji_menu())
    return toast


def _utf16_slice(text, offset, length):
    """Los desplazamientos de las entidades de Telegram van en unidades UTF-16."""
    raw = text.encode("utf-16-le")
    return raw[offset * 2 : (offset + length) * 2].decode("utf-16-le")


def _pick_emoji(message):
    """(emoji, ID premium) del mensaje del dueño, o None si no hay un emoji válido."""
    text = message.text or ""
    for entity in message.entities or []:
        premium_id = getattr(entity, "custom_emoji_id", None)
        if premium_id:
            char = _utf16_slice(text, entity.offset, entity.length).strip()
            return (char or "⭐", str(premium_id))
    value = text.strip()
    if value and len(value) <= 12 and not value.isascii() and not any(c.isspace() for c in value):
        return (value, "")
    return None


async def _save_emoji(message, name):
    if name not in emoji.INFO_LABELS:
        _reset_wait()
        return
    picked = _pick_emoji(message)
    if picked is None:
        await message.reply_text(t("emoji.invalid"))  # sigue esperando
        return
    emoji.set_custom(name, *picked)
    _reset_wait()
    await _reply(
        message,
        t("emoji.saved", section=t(emoji.INFO_LABELS[name]), emoji=_emoji_label(name)),
        InlineKeyboardMarkup([[_btn(t("return"), "set:emoji")]]),
    )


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
        toast = t("text_reset")
    elif action == "media":
        _wait_for("alive_media")
        await _edit(
            callback_query,
            _media_prompt(t("alive.media_title")),
            _prompt_keyboard("set:alive", "set:alive:delmedia", t("delete_media")),
        )
        return None
    elif action == "delmedia":
        _drop_media("alive_media")
        toast = t("media.deleted")
    await _edit(callback_query, _alive_status(), _alive_menu())
    return toast

def _script(code):
    return t(f"script.{code}")


def _spam_text():
    on = settings.get("spam_enabled")
    active = settings.get("spam_scripts")
    names = ", ".join(_script(c) for c in antispam.CODES if c in active) or t("spam.none_names")
    custom = t("custom") if settings.get("spam_text") else t("default")
    warning = t("spam.warning") if on and not active else ""
    return t(
        "spam.status",
        state=t("state.on") if on else t("state.off"),
        names=names,
        custom=custom,
        warning=warning,
    )


def _spam_menu():
    active = settings.get("spam_scripts")

    def mark(code):
        return f"{'✅' if code in active else '⬜'} {_script(code)}"

    return InlineKeyboardMarkup(
        [
            [_btn(t("activate"), "set:spam:on"), _btn(t("deactivate"), "set:spam:off")],
            [_btn(mark(code), f"set:spam:{code}") for code in antispam.CODES],
            [_btn(t("spam.text_btn"), "set:spam:text"), _btn(t("preview"), "set:spam:preview")],
            [_btn(t("back"), "set:pm")],
        ]
    )


def _spam_prompt():
    example = re.sub(r"</?(b|code)>", "", t("spam.default"))
    return t("spam.prompt", example=html.escape(example))


async def _render_spam(user, label):
    template = settings.get("spam_text") or t("spam.default")
    return await _fill(template, user, motivo=label, reason=label)


async def _spam(callback_query, action):
    toast = None
    if action == "on":
        settings.put("spam_enabled", True)
        toast = t("spam.on")
    elif action == "off":
        settings.put("spam_enabled", False)
        toast = t("spam.off")
    elif action in antispam.CODES:
        active = set(settings.get("spam_scripts"))
        active.symmetric_difference_update({action})
        settings.put("spam_scripts", sorted(active))
        state_text = t("spam.blocked") if action in active else t("spam.allowed")
        toast = t("spam.toast", name=_script(action), state=state_text)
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
        toast = t("spam.text_reset")
    elif action == "preview":
        text = await _render_spam(callback_query.from_user, _script("ru"))
        await callback_query.message.reply_text(text)
        return t("preview_sent")
    await _edit(callback_query, _spam_text(), _spam_menu())
    return toast


# ---------- ajustes: modo administrador ----------


def _admin_text():
    who = t("adminset.who_admins") if settings.get("admin_members") else t("adminset.who_owner")
    state_text = t("state.on") if settings.get("admin_bot") else t("state.off")
    return t("adminset.status", state=state_text, who=who)


def _admin_menu():
    members = t("yes") if settings.get("admin_members") else t("no")
    return InlineKeyboardMarkup(
        [
            [_btn(t("activate"), "set:admin:on"), _btn(t("deactivate"), "set:admin:off")],
            [_btn(t("adminset.members_btn", state=members), "set:admin:members")],
            [_btn(t("back"), "set:home")],
        ]
    )


async def _admin(callback_query, action):
    toast = None
    if action == "on":
        settings.put("admin_bot", True)
        toast = t("adminset.on")
    elif action == "off":
        settings.put("admin_bot", False)
        toast = t("adminset.off")
    elif action == "members":
        new = not settings.get("admin_members")
        settings.put("admin_members", new)
        toast = t("adminset.members_on" if new else "adminset.members_off")
    await _edit(callback_query, _admin_text(), _admin_menu())
    return toast


# ---------- ajustes: avisos de sanciones ----------


def _sanc_text():
    state = t("state.on") if settings.get("sanc_enabled") else t("state.off")
    return t("sancset.status", state=state)


def _sanc_menu():
    return InlineKeyboardMarkup(
        [
            [_btn(t("activate"), "set:sanc:on"), _btn(t("deactivate"), "set:sanc:off")],
            [_btn(t("back"), "set:home")],
        ]
    )


async def _sanc(callback_query, action):
    toast = None
    if action == "on":
        settings.put("sanc_enabled", True)
        toast = t("sancset.on")
    elif action == "off":
        settings.put("sanc_enabled", False)
        toast = t("sancset.off")
    await _edit(callback_query, _sanc_text(), _sanc_menu())
    return toast


# ---------- ajustes: textos del PM Bot ----------


def _notice_title(key):
    return f"{NOTICES[key]} {t('texts.' + key)}"


def _texts_status():
    items = "\n".join(
        f"• {_notice_title(key)}: {t('custom') if settings.get(key) else t('default')}"
        for key in NOTICES
    )
    return t("texts.status", items=items)


def _texts_menu():
    rows = [[_btn(_notice_title(key), f"set:texts:{key}")] for key in NOTICES]
    rows.append([_btn(t("back"), "set:pm")])
    return InlineKeyboardMarkup(rows)


def _notice_prompt(key):
    example = re.sub(r"</?(b|code)>", "", t(f"notice.{key}"))
    return t("texts.prompt", title=_notice_title(key), example=html.escape(example))


async def _texts(callback_query, action):
    toast = None
    if action in NOTICES:
        _wait_for(action)
        await _edit(
            callback_query,
            _notice_prompt(action),
            _prompt_keyboard("set:texts", f"set:texts:{action}_reset"),
        )
        return None
    if action and action.endswith("_reset") and action[: -len("_reset")] in NOTICES:
        settings.reset(action[: -len("_reset")])
        toast = t("text_reset")
    await _edit(callback_query, _texts_status(), _texts_menu())
    return toast


@safe("ajustes del asistente", reply="alert")
@_flows.bound
async def _on_settings(client, callback_query):
    if not own_private(callback_query) or not _is_admin(callback_query.from_user):
        await callback_query.answer(t("private"), show_alert=True)
        return
    parts = callback_query.data.split(":")[1:]
    section = parts[0]
    if section in _OWNER_SECTIONS and not _is_owner(callback_query.from_user):
        await callback_query.answer(t("security.owner_only"), show_alert=True)
        return
    action = parts[1] if len(parts) > 1 else None
    _reset_wait()  # moverse por los menús cancela cualquier espera pendiente
    toast = None
    if section == "sudo":
        if not _is_owner(callback_query.from_user):  # solo el dueño: un fullsudo no gestiona sudos
            await callback_query.answer(t("sp.owner_only"), show_alert=True)
            return
        toast = await sudopanel.handle(callback_query, parts[1:], edit=_edit, wait_for=_wait_for)
    elif section == "db":
        if not _is_owner(callback_query.from_user):  # solo el dueño: cambia tu base y tu .env
            await callback_query.answer(t("dbp.owner_only"), show_alert=True)
            return
        toast = await dbpanel.handle(callback_query, parts[1:], edit=_edit, wait_for=_wait_for, userbot=_ctx["userbot"])
    elif section == "autodel":
        if not _is_owner(callback_query.from_user):
            await callback_query.answer(t("autodel.owner_only"), show_alert=True)
            return
        toast = await _autodel(callback_query, action)
    elif section == "prefix":
        if not _is_owner(callback_query.from_user):
            await callback_query.answer(t("prefix.owner_only"), show_alert=True)
            return
        toast = await _prefix(callback_query, action)
    elif section == "bk":
        toast = await autobackup.handle(callback_query, action, userbot=_ctx["userbot"], edit=_edit)
    elif section == "home":
        await _edit(callback_query, t("settings.title"), _settings_menu(callback_query.from_user))
    elif section == "pm":
        toast = await _pm(callback_query, action)
    elif section == "pmp":
        toast = await _pmp(callback_query, action)
    elif section == "btns":
        toast = await _btns(callback_query, action)
    elif section == "fmt":
        toast = await _fmt(callback_query, action)
    elif section == "help":
        toast = await _help(callback_query, action)
    elif section == "afk":
        toast = await _afk(callback_query, action)
    elif section == "emoji":
        toast = await _emoji(callback_query, action)
    elif section == "alive":
        toast = await _alive(callback_query, action)
    elif section == "spam":
        toast = await _spam(callback_query, action)
    elif section == "texts":
        toast = await _texts(callback_query, action)
    elif section == "admin":
        toast = await _admin(callback_query, action)
    elif section == "sanc":
        toast = await _sanc(callback_query, action)
    if toast is not autobackup.ANSWERED:  # el panel de copias ya contestó (subir la copia puede tardar)
        await callback_query.answer(toast)


async def _save_text(message, mode):
    if not message.text:
        await message.reply_text(t("send_text"))
        return
    settings.put(mode, message.text.html)
    _reset_wait()
    await _reply(message, t("saved"), InlineKeyboardMarkup([[_btn(t("return"), TEXT_BACK[mode])]]))


async def _save_media(message, mode):
    media_type = next((kind for kind in MEDIA_TYPES if getattr(message, kind, None)), None)
    if media_type is None:
        await message.reply_text(t("media.send"))
        return
    media = getattr(message, media_type)
    if (getattr(media, "file_size", 0) or 0) > MAX_MEDIA:
        await message.reply_text(t("media.too_big"))
        return
    key = mode  # welcome_media, alive_media o pmp_media: el modo se llama como el ajuste
    status = await message.reply_text(t("media.saving"))
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    _drop_media(key)
    target = (MEDIA_DIR / f"{key}{MEDIA_EXT[media_type]}").resolve()
    path = await message.download(file_name=str(target))
    settings.put(key, {"type": media_type, "path": str(path or target)})
    _reset_wait()
    back = {"welcome_media": "set:pm", "alive_media": "set:alive", "pmp_media": "set:pmp", "help_media": "set:help"}[mode]
    await _edit_message(
        status,
        t("media.saved", kind=t(f"media.{media_type}")),
        InlineKeyboardMarkup([[_btn(t("return"), back)]]),
    )


# ---------- cambio de foto del bot ----------


@safe("cambio de foto", reply="alert")
@_flows.bound
async def _on_avatar(client, callback_query):
    if not own_private(callback_query) or not _is_admin(callback_query.from_user):
        await callback_query.answer(t("private"), show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "change":
        _wait_for("avatar")
        await _edit(callback_query, t("avatar.prompt"), _cancel("avatar:cancel"))
    else:
        _reset_wait()
        await _edit(callback_query, t("welcome"), _menu())
    await callback_query.answer()


async def _apply_photo(message):
    _reset_wait()
    status = await message.reply_text(t("avatar.processing"))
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
        t("avatar.ok") if ok else t("avatar.fail")
    )


# ---------- broadcast ----------


async def _ask_broadcast(callback_query):
    if _ctx["running"]:
        await callback_query.answer(t("bc.running"), show_alert=True)
        return
    total = await users.count()
    if total == 0:
        await callback_query.answer(t("bc.no_users"), show_alert=True)
        return
    _wait_for("broadcast")
    await _edit(callback_query, t("bc.prompt", total=total), _cancel("bc:cancel"))
    await callback_query.answer()


async def _confirm_broadcast(message):
    nonce = secrets.token_hex(8)
    _flows.reset()
    _flows.current().update(bc_msg=message.id, nonce=nonce, until=time.time() + WAIT_SECONDS)
    await _reply(
        message,
        t("bc.confirm", total=await users.count()),
        InlineKeyboardMarkup([[_btn(t("bc.send_btn"), f"bc:go:{nonce}"), _btn(t("cancel"), "bc:cancel")]]),
    )


async def _run_broadcast(bot, status, message_id):
    async def progress(done, total, sent, blocked, failed):
        try:
            await _edit_message(
                status,
                t("bc.progress", done=done, total=total, sent=sent, blocked=blocked, failed=failed),
                _stop(),
            )
        except Exception:
            pass

    try:
        sent, blocked, failed, stopped = await broadcast.run(
            bot, status.chat.id, message_id, progress
        )
        title = t("bc.title_stopped") if stopped else t("bc.title_done")
        text = t("bc.result", title=title, sent=sent, blocked=blocked, failed=failed)
        log.info(
            "Broadcast: %d enviados, %d bloqueados, %d fallidos", sent, blocked, failed
        )
    except Exception as e:
        report(e, "broadcast")
        text = t("bc.failed")
    finally:
        _ctx["running"] = False
        _ctx["broadcast_actor"] = None
    try:
        await _edit_message(status, text, _menu())
    except Exception as e:
        report(e, "resultado del broadcast", notify=False)


@safe("broadcast", reply="alert")
@_flows.bound
async def _on_broadcast(client, callback_query):
    if not own_private(callback_query) or not _is_admin(callback_query.from_user):
        await callback_query.answer(t("private"), show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action.startswith("go:"):
        pending = _flows.current()
        message_id = pending.get("bc_msg")
        if _ctx["running"] or not message_id or action[3:] != pending.get("nonce"):
            await callback_query.answer(t("bc.no_pending"), show_alert=True)
            return
        _flows.reset()
        _ctx.update(running=True, broadcast_actor=callback_query.from_user.id)
        try:
            await _edit(callback_query, t("bc.sending"), _stop())
            _ctx["task"] = asyncio.create_task(
                _run_broadcast(client, callback_query.message, message_id)
            )
        except BaseException:
            _ctx.update(running=False, broadcast_actor=None)
            raise
        await callback_query.answer()
    elif action == "stop":
        if not _is_owner(callback_query.from_user) and callback_query.from_user.id != _ctx.get("broadcast_actor"):
            await callback_query.answer(t("private"), show_alert=True)
            return
        broadcast.request_stop()
        await callback_query.answer(t("bc.stopping"))
    else:
        _reset_wait()
        await _edit(callback_query, t("welcome"), _menu())
        await callback_query.answer()


# ---------- mensajes privados ----------


@safe("mensaje privado", reply="reply")
@_flows.bound
async def _on_private(client, message):
    """Mensajes del dueño en el chat del bot, según lo que esté esperando."""
    if not own_private(message) or not _is_admin(message.from_user):
        return
    mode = _mode()
    if mode == "broadcast":
        await _confirm_broadcast(message)
    elif mode == "avatar":
        if message.photo:
            await _apply_photo(message)
        elif message.document:
            await message.reply_text(t("avatar.as_photo"))
    elif mode == "timezone":
        await _save_timezone(message)
    elif mode == "pmf_chat":
        await _save_pmf_chat(client, message)
    elif mode == "afk_cooldown":
        await _save_afk_cooldown(message)
    elif mode == "prefix":
        await _save_prefix(message)
    elif mode == "pmp_expire":
        await _save_pmp_expire(message)
    elif mode == "btns_add":
        await _save_btns(message)
    elif mode and mode.startswith("sudo_add:"):
        if _is_owner(message.from_user):  # solo el dueño
            await sudopanel.save_add(
                message,
                mode.split(":", 1)[1],
                userbot=_ctx["userbot"],
                owner_id=_ctx["owner_id"],
                reset_wait=_reset_wait,
            )
    elif mode and mode.startswith("db_uri:"):
        if _is_owner(message.from_user):  # solo el dueño
            await dbpanel.save_uri(message, mode.split(":", 1)[1], reset_wait=_reset_wait)
    elif mode and mode.startswith("emoji:"):
        await _save_emoji(message, mode.split(":", 1)[1])
    elif mode in TEXT_BACK:
        await _save_text(message, mode)
    elif mode in ("welcome_media", "alive_media", "pmp_media", "help_media"):
        await _save_media(message, mode)
    elif message.photo:
        await message.reply_text(t("avatar.hint"))


# ---------- PM Bot ----------


async def _pm_destination():
    if settings.get("pm_mode") == "log":
        return await get_log_chat(_ctx["userbot"])
    return _ctx["owner_id"]

async def _ban_spam(message, user, code, text):
    """Bloquea a quien escribe en un alfabeto prohibido, le explica el motivo y avisa en el log."""
    await users.add(user)
    await users.set_banned(user.id, True)
    label = antispam.label(code)  # el log al grupo se queda en español
    try:
        await message.reply_text(await _render_spam(user, _script(code)))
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
    if user.is_bot or message.outgoing or await users.is_banned(user.id):
        return
    if settings.get("spam_enabled"):
        text = message.text or message.caption or ""
        code = antispam.detect(text, settings.get("spam_scripts"))
        if code:
            await _ban_spam(message, user, code, text)
            return
    if not settings.get("pm_enabled"):
        if _should_ack(user.id):
            await message.reply_text(await _notice(user, "pm_off_text"))
        return
    rate = _rate_state(user.id)
    if rate == "ignore":
        return
    token, _ = await get_assistant(_ctx["userbot"])
    destination = await _pm_destination()
    if rate == "limit":
        await message.reply_text(await _notice(user, "pm_limit_text"))
        name = html.escape(user.first_name or t("someone"))
        await bot_send(
            token,
            destination,
            t("pm.flood_alert", name=name, id=user.id),
        )
        return
    await users.add(user)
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
        await message.reply_text(t("guest.send_failed"))
        return
    await users.link_pm(destination, result["result"]["message_id"], user.id)
    await message.reply_text(await _notice(user, "pm_sent_text"))


async def _is_pm_reply(_, __, message):
    try:
        reply = message.reply_to_message
        return (
            reply is not None
            and _is_owner(message.from_user)
            and await users.find_pm(message.chat.id, reply.id) is not None
        )
    except Exception as e:
        report(e, "filtro de respuestas", notify=False)
        return False


@safe("respuesta al usuario", reply="reply")
async def _on_pm_reply(client, message):
    """El dueño responde a un mensaje reenviado: se entrega a quien lo escribió."""
    user_id = await users.find_pm(message.chat.id, message.reply_to_message.id)
    command = (message.text or "").strip().lower()
    if command in ("/ban", "/unban"):
        banned = command == "/ban"
        await users.set_banned(user_id, banned)
        await message.reply_text(t("pm.banned") if banned else t("pm.unbanned"))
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
            await users.mark_blocked(user_id)
        report(e, "entrega de tu respuesta", notify=False)
        await message.reply_text(t("pm.deliver_failed", error=html.escape(explain_user(e))))
        return
    await message.reply_text(t("pm.delivered"))

@safe("desbloquear usuario", reply="reply")
async def _on_unban(client, message):
    """/unban ID: el dueño desbloquea a un usuario, en el chat del bot o en el grupo de logs."""
    if not _is_owner(message.from_user):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.reply_text(t("unban.usage"))
        return
    user_id = int(parts[1])
    if not await users.is_banned(user_id):
        await message.reply_text(t("unban.not_banned", id=user_id))
        return
    await users.set_banned(user_id, False)
    await message.reply_text(t("unban.done", id=user_id))

def register(bot, userbot, owner_id, username):
    _flows.entries.clear()
    _ctx.update(
        userbot=userbot,
        owner_id=owner_id,
        username=username,
        owner_name=None,
        started=time.time(),
        running=False,
    )
    owner = filters.create(lambda _, __, m: _is_admin(m.from_user))
    guest = filters.create(
        lambda _, __, m: (
            m.from_user is not None
            and not m.from_user.is_bot
            and not m.outgoing
            and not _is_admin(m.from_user)
        )
    )
    pm_reply = filters.create(_is_pm_reply)

    # Primero: los comandos de admin en grupos (el resto de manejadores no tocan los grupos)
    adminbot.register(bot, owner_id)
    bot.add_handler(MessageHandler(_on_start, filters.command("start") & filters.private))
    bot.add_handler(MessageHandler(_on_pm_reply, pm_reply))
    mentions.register(bot, userbot, owner_id)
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
    bot.add_handler(CallbackQueryHandler(_on_tz, filters.regex(r"^tz:")))
    bot.add_handler(CallbackQueryHandler(_on_settings, filters.regex(r"^set:")))
    bot.add_handler(CallbackQueryHandler(_on_broadcast, filters.regex(r"^bc:")))
