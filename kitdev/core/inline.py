# kitdev/core/inline.py

import html
import logging
import re
from pathlib import Path

from pyrogram import Client, filters, raw
from pyrogram.handlers import CallbackQueryHandler, InlineQueryHandler
from pyrogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQueryResultCachedAnimation,
    InlineQueryResultCachedPhoto,
    InlineQueryResultCachedVideo,
    InputMediaAnimation,
    InputMediaDocument,
    InputMediaPhoto,
    InputMediaVideo,
)

from kitdev import plugins as plugins_package
from kitdev.config import API_HASH, API_ID, PREFIX
from kitdev.core import loader, pmpermit, settings, state, stickerpacks
from kitdev.core.assistant import (
    enable_inline,
    get_assistant,
    pick_avatar,
    upload_document,
    upload_media,
    upload_photo,
)
from kitdev.core.decorators import HELP, PLUGINS
from kitdev.core.errors import report, safe
from kitdev.core.i18n import lookup, t
from kitdev.core.logs import get_log_chat
from kitdev.core.welcome import register as register_welcome

log = logging.getLogger("kitdev")

PER_PAGE = 8
CAPTION_LIMIT = 1000  # Telegram admite 1024 en el pie de foto; las etiquetas HTML cuentan de más aquí

_bot = None
_userbot = None
_owner_id = None
_bot_username = None
_photo = {}  # media del menú en uso: {"kind": ..., "file_id": ..., "avatar": ...}
_documents = {}
INVALID_MEDIA = {"PHOTO_INVALID", "DOCUMENT_INVALID", "MEDIA_INVALID", "FILE_ID_INVALID", "WEBDOCUMENT_INVALID"}


# ---------- menús ----------


def _button(text, data):
    return InlineKeyboardButton(text, callback_data=data)


def _names(kind):
    return sorted(name for name, info in PLUGINS.items() if info["kind"] == kind)


def _valid(kind, name):
    return kind in ("plugin", "addon") and re.fullmatch(r"[a-z0-9_]{1,32}", name or "") is not None


def _home():
    lines = [
        t("help.title"),
        "",
        f"Plugins ~ {len(_names('plugin'))}",
        f"Addons ~ {len(_names('addon'))}",
        t("help.commands_line", count=len(HELP)),
    ]
    if loader.FAILED:
        lines += ["", t("help.errors_line", count=len(loader.FAILED))]
    last = []
    if _bot_username:
        last.append(InlineKeyboardButton(t("menu.settings"), url=f"https://t.me/{_bot_username}"))
    last.append(_button(t("help.close_btn"), "help:close"))
    rows = [
        [_button("📦 Plugins", "help:list:plugin:0"), _button("🧩 Addons", "help:list:addon:0")],
        last,
    ]
    return "\n".join(lines), InlineKeyboardMarkup(rows)


def _list(kind, page):
    names = _names(kind)
    pages = max(1, -(-len(names) // PER_PAGE))
    page %= pages
    title = "Plugins" if kind == "plugin" else "Addons"
    if names:
        text = t("help.list", title=title, page=page + 1, pages=pages)
    else:
        text = t("help.empty", title=title, prefix=PREFIX)
    chunk = names[page * PER_PAGE : (page + 1) * PER_PAGE]
    rows = []
    for i in range(0, len(chunk), 2):
        rows.append([_button(f"✘ {n} ✘", f"help:plug:{kind}:{n}") for n in chunk[i : i + 2]])
    if pages > 1:
        rows.append(
            [
                _button(t("help.prev"), f"help:list:{kind}:{page - 1}"),
                _button(t("help.back"), "help:home"),
                _button(t("help.next"), f"help:list:{kind}:{page + 1}"),
            ]
        )
    else:
        rows.append([_button(t("help.back"), "help:home")])
    return text, InlineKeyboardMarkup(rows)


def _detail(kind, name, sent=False):
    info = PLUGINS.get(name)
    if not info or info["kind"] != kind:
        return (
            t("help.gone_addon" if kind == "addon" else "help.gone"),
            InlineKeyboardMarkup([[_button(t("help.back"), f"help:list:{kind}:0")]]),
        )
    commands = sorted(info["commands"].items())
    icon = "📄" if sent else "📦"
    header = t("help.header", icon=icon, name=html.escape(name), count=len(commands)) + "\n"
    lines = [header]
    used = len(header)
    # Los plugins incluidos pueden traer explicación y descripciones traducidas (plugin.* y cmd.*)
    note = loader.help_note(name, kind, PREFIX)
    if note:
        lines.append(note + "\n")
        used += len(note) + 2
    credit = loader.help_credit(name, kind)
    if credit:
        used += len(credit) + 3  # se deja sitio para la firma del addon al final
    items = [f"<code>{PREFIX}{html.escape(short)}</code>" for short, _ in commands]
    described = 0
    for index, (command, desc) in enumerate(commands):
        if kind == "plugin":
            desc = lookup(f"cmd.{command}", desc, prefix=PREFIX)
        line = f"• <code>{PREFIX}{html.escape(command)}</code> — {html.escape(desc)}"
        # Se deja sitio para que los comandos que ya no caben con descripción salgan al menos con su nombre
        rest = " ".join(items[index + 1 :])
        reserve = len(rest) + 1 if rest else 0
        if used + len(line) + reserve > CAPTION_LIMIT:
            break
        lines.append(line)
        used += len(line) + 1
        described += 1
    names, shown, budget = items[described:], [], used
    for item in names:
        if budget + len(item) + 1 > CAPTION_LIMIT:
            break
        shown.append(item)
        budget += len(item) + 1
    if shown:
        lines.append(" ".join(shown))
    if len(names) > len(shown):
        lines.append(t("help.more", count=len(names) - len(shown)))
    if sent:
        lines.append(t("help.install_hint", prefix=PREFIX))
    if credit:
        lines += ["", credit]
    if sent:
        rows = [[_button(t("help.back"), f"help:unsend:{kind}:{name}")]]
    else:
        page = _names(kind).index(name) // PER_PAGE
        rows = [
            [_button(t("help.send_addon_btn" if kind == "addon" else "help.send_btn"), f"help:send:{kind}:{name}")],
            [_button(t("help.back"), f"help:list:{kind}:{page}")],
        ]
    return "\n".join(lines), InlineKeyboardMarkup(rows)


# ---------- archivos y fotos ----------


def _plugin_path(kind, name):
    if kind == "addon":
        return loader.ADDONS_DIR / f"{name}.py"
    return Path(plugins_package.__file__).parent / f"{name}.py"


async def _avatar_file_id(client, token, avatar=None, force=False):
    """file_id de un avatar subido con el bot. Los file_id solo sirven para el bot que los creó."""
    avatar = avatar or pick_avatar()
    if not avatar:
        return None
    _photo["avatar"] = avatar
    bot_id = token.split(":")[0]
    key = f"{bot_id}/{avatar.name}"
    data = state.load()
    cache = data.setdefault("avatar_file_ids", {})
    if force:
        cache.pop(key, None)
    if key not in cache:
        for old in [k for k in cache if not k.startswith(f"{bot_id}/")]:
            cache.pop(old)  # ids de otro bot (o de versiones anteriores): dan PHOTO_INVALID
        chat_id = await get_log_chat(client)
        cache[key] = await upload_photo(token, chat_id, avatar)
        state.save(data)
    return cache[key]


def _help_media():
    media = settings.get("help_media")
    if media and Path(media["path"]).exists():
        return media
    return None


async def _help_file(client, token, force=False):
    """(tipo, file_id) de la media del menú: la que elegiste en Ajustes o un avatar al azar."""
    media = _help_media()
    if not media:
        avatar = _photo.get("avatar") if force else None
        return "photo", await _avatar_file_id(client, token, avatar, force)
    info = Path(media["path"]).stat()
    key = f"{token.split(':')[0]}/{media['type']}:{info.st_mtime_ns}:{info.st_size}"
    data = state.load()
    cache = data.setdefault("help_file_ids", {})
    if force:
        cache.pop(key, None)
    if key not in cache:
        cache.clear()  # solo interesa la media actual
        chat_id = await get_log_chat(client)
        cache[key] = await upload_media(token, chat_id, media["type"], Path(media["path"]))
        state.save(data)
    return media["type"], cache[key]


def _menu_result(kind, file_id, text, markup):
    if kind == "video":
        return InlineQueryResultCachedVideo(
            video_file_id=file_id, title="KitDev", id="help", caption=text, reply_markup=markup
        )
    if kind == "animation":
        return InlineQueryResultCachedAnimation(
            animation_file_id=file_id, id="help", caption=text, reply_markup=markup
        )
    return InlineQueryResultCachedPhoto(
        photo_file_id=file_id, id="help", caption=text, reply_markup=markup
    )


def _input_media(kind, file_id, caption):
    media = {"video": InputMediaVideo, "animation": InputMediaAnimation}.get(kind, InputMediaPhoto)
    return media(file_id, caption=caption)


async def _current_media(token):
    if not _photo.get("file_id"):
        kind, file_id = await _help_file(_userbot, token)
        _photo.update(kind=kind, file_id=file_id)
    return _photo.get("kind", "photo"), _photo["file_id"]


async def _document_id(token, kind, name, path):
    info = path.stat()
    stamp = (kind, name, info.st_mtime_ns, info.st_size)
    if stamp not in _documents:
        chat_id = await get_log_chat(_userbot)
        _documents[stamp] = await upload_document(
            token, chat_id, f"{name}.py", path.read_bytes()
        )
    return _documents[stamp]


async def _edit_caption(callback_query, text, markup):
    try:
        await callback_query.edit_message_caption(text, reply_markup=markup)
    except Exception as e:
        if getattr(e, "ID", "") != "MESSAGE_NOT_MODIFIED":
            raise


async def _send_plugin(callback_query, kind, name):
    """Convierte el mensaje en el archivo .py. Devuelve un texto de error o None."""
    token, _ = await get_assistant(_userbot)
    path = _plugin_path(kind, name)
    if not token or not path.exists():
        return t("help.file_fail")
    file_id = await _document_id(token, kind, name, path)
    text, markup = _detail(kind, name, sent=True)
    await callback_query.edit_message_media(
        InputMediaDocument(file_id, caption=text), reply_markup=markup
    )
    return None


async def _unsend_plugin(callback_query, kind, name):
    """Vuelve de la vista de archivo a la de foto. Devuelve un texto de error o None."""
    token, _ = await get_assistant(_userbot)
    media = await _current_media(token) if token else None
    if not media or not media[1]:
        return t("help.photo_fail", prefix=PREFIX)
    text, markup = _detail(kind, name)
    await callback_query.edit_message_media(
        _input_media(media[0], media[1], text), reply_markup=markup
    )
    return None


# ---------- manejadores ----------


@safe("menú inline", reply=None)
async def _on_inline(client, inline_query):
    if inline_query.query.strip().startswith(pmpermit.QUERY + " "):
        await pmpermit.on_inline(inline_query)
        return
    if inline_query.query.strip().startswith(stickerpacks.QUERY + " "):
        await stickerpacks.on_inline(inline_query)
        return
    allowed = (
        inline_query.from_user.id == _owner_id
        and inline_query.query.strip() == "help"
    )
    file_id = _photo.get("file_id")
    if not allowed or not file_id:
        await inline_query.answer([], cache_time=0)
        return
    text, markup = _home()
    try:
        result = _menu_result(_photo.get("kind", "photo"), file_id, text, markup)
        await inline_query.answer([result], cache_time=0, is_personal=True)
    except Exception as e:
        if getattr(e, "ID", "") in INVALID_MEDIA:
            # El file_id guardado ya no sirve (otro bot, archivo viejo): se sube de nuevo y se reintenta
            try:
                token, _ = await get_assistant(_userbot)
                kind, new_id = await _help_file(_userbot, token, force=True)
                _photo.update(kind=kind, file_id=new_id)
                result = _menu_result(kind, new_id, text, markup)
                await inline_query.answer([result], cache_time=0, is_personal=True)
                return
            except Exception as retry_error:
                e = retry_error
        report(e, "menú con foto", notify=False)
        await inline_query.answer([], cache_time=0)


@safe("menú de ayuda", reply="alert")
async def _on_help(client, callback_query):
    if callback_query.from_user.id != _owner_id:
        await callback_query.answer(t("help.not_yours"), show_alert=True)
        return
    parts = callback_query.data.split(":")[1:]
    action = parts[0]
    kind = parts[1] if len(parts) > 1 else ""
    arg = parts[2] if len(parts) > 2 else ""
    alert = None

    if action == "close":
        await _edit_caption(callback_query, t("help.closed"), None)
    elif action == "home":
        await _edit_caption(callback_query, *_home())
    elif action == "list" and kind in ("plugin", "addon"):
        await _edit_caption(callback_query, *_list(kind, int(arg or 0)))
    elif action == "plug" and _valid(kind, arg):
        await _edit_caption(callback_query, *_detail(kind, arg))
    elif action == "send" and _valid(kind, arg):
        alert = await _send_plugin(callback_query, kind, arg)
    elif action == "unsend" and _valid(kind, arg):
        alert = await _unsend_plugin(callback_query, kind, arg)

    if alert:
        await callback_query.answer(alert, show_alert=True)
    else:
        await callback_query.answer()


async def send_help(client, message):
    """Envía el menú de ayuda con foto y botones a través del bot asistente."""
    token, username = await get_assistant(client)
    if not (_bot and token and username):
        return False
    try:
        kind, file_id = await _help_file(client, token)
        if not file_id:
            return False
        _photo.update(kind=kind, file_id=file_id)
        results = await client.get_inline_bot_results(username, "help")
        if not results.results:
            log.warning("El bot asistente no devolvió el menú; se muestra la ayuda en texto")
            return False
        await client.send_inline_bot_result(
            message.chat.id, results.query_id, results.results[0].id
        )
        await message.delete()
        return True
    except Exception as e:
        report(e, "ayuda con botones", notify=False)
        return False


async def send_pm_permit(client, chat_id, user_id):
    """Envía el mensaje de PM Permit con el bot asistente.

    Devuelve el id del mensaje enviado (o True si no se pudo saber) y False si falló.
    """
    token, username = await get_assistant(client)
    if not (_bot and token and username):
        return False
    try:
        results = await client.get_inline_bot_results(username, f"{pmpermit.QUERY} {user_id}")
        if not results.results:
            return False
        sent = await client.send_inline_bot_result(
            chat_id, results.query_id, results.results[0].id
        )
        for update in getattr(sent, "updates", None) or []:
            if isinstance(update, raw.types.UpdateMessageID):
                return update.id
        return True
    except Exception as e:
        report(e, "mensaje de PM Permit", notify=False)
        return False


async def start_bot(client):
    global _bot, _userbot, _owner_id, _bot_username
    token, username = await get_assistant(client)
    if not token:
        return
    data = state.load()
    if not data.get("inline_enabled"):
        if await enable_inline(client, username):
            data["inline_enabled"] = True
            state.save(data)
            log.info("Modo inline activado en @%s", username)
    _userbot = client
    _bot_username = username
    _owner_id = (await client.get_me()).id
    bot = Client(
        "kitdev-bot",
        api_id=API_ID,
        api_hash=API_HASH,
        bot_token=token,
        in_memory=True,
    )
    bot.add_handler(InlineQueryHandler(_on_inline))
    bot.add_handler(CallbackQueryHandler(_on_help, filters.regex(r"^help:")))
    register_welcome(bot, client, _owner_id, username)
    pmpermit.register(bot, client, _owner_id, username)
    stickerpacks.register(bot, client, _owner_id, username)
    try:
        await bot.start()
    except Exception as e:
        report(e, "iniciar el bot asistente", notify=False)
        return
    _bot = bot
    log.info("Bot asistente en línea: @%s", username)


async def stop_bot():
    global _bot
    if _bot:
        try:
            await _bot.stop()
        except Exception as e:
            report(e, "detener el bot asistente", notify=False)
        _bot = None