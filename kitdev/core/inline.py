# kitdev/core/inline.py

import html
import logging

from pyrogram import Client, filters
from pyrogram.handlers import CallbackQueryHandler, InlineQueryHandler
from pyrogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQueryResultCachedPhoto,
)

from kitdev.config import API_HASH, API_ID, PREFIX
from kitdev.core import state
from kitdev.core.assistant import (
    enable_inline,
    get_assistant,
    pick_avatar,
    upload_photo,
)
from kitdev.core.decorators import HELP
from kitdev.core.logs import get_log_chat
from kitdev.core.welcome import register as register_welcome
from kitdev.core.errors import report, safe

log = logging.getLogger("kitdev")

PAGE_SIZE = 4

_bot = None
_owner_id = None
_photo = {}


def build_page(page):
    entries = sorted(HELP.items())
    pages = max(1, -(-len(entries) // PAGE_SIZE))
    page %= pages
    chunk = entries[page * PAGE_SIZE : (page + 1) * PAGE_SIZE]
    lines = [f"<code>{PREFIX}{name}</code> - {html.escape(desc)}" for name, desc in chunk]
    text = f"<b>Comandos de KitDev</b> ({page + 1}/{pages})\n\n" + "\n".join(lines)
    markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("◀ Anterior", callback_data=f"help:{(page - 1) % pages}"),
                InlineKeyboardButton(f"{page + 1}/{pages}", callback_data="help:noop"),
                InlineKeyboardButton("Siguiente ▶", callback_data=f"help:{(page + 1) % pages}"),
            ]
        ]
    )
    return text, markup


@safe("menú inline", reply=None)
async def _on_inline(client, inline_query):
    allowed = (
        inline_query.from_user.id == _owner_id
        and inline_query.query.strip() == "help"
    )
    file_id = _photo.get("file_id")
    if not allowed or not file_id:
        await inline_query.answer([], cache_time=0)
        return
    text, markup = build_page(0)
    try:
        result = InlineQueryResultCachedPhoto(
            photo_file_id=file_id, id="help", caption=text, reply_markup=markup
        )
        await inline_query.answer([result], cache_time=0, is_personal=True)
    except Exception as e:
        log.warning(
            "No se pudo preparar el menú con foto (¿Kurigram desactualizado? "
            "Prueba: pip install -r requirements.txt): %s",
            e,
        )
        await inline_query.answer([], cache_time=0)

@safe("menú de ayuda", reply="alert")
async def _on_callback(client, callback_query):
    if callback_query.from_user.id != _owner_id:
        await callback_query.answer("Este menú no es tuyo.", show_alert=True)
        return
    value = callback_query.data.split(":", 1)[1]
    if value != "noop":
        text, markup = build_page(int(value))
        try:
            await callback_query.edit_message_caption(text, reply_markup=markup)
        except Exception as e:
            log.debug("No se pudo editar el menú: %s", e)
    await callback_query.answer()


async def _avatar_file_id(client, token):
    avatar = pick_avatar()
    if not avatar:
        return None
    data = state.load()
    cache = data.setdefault("avatar_file_ids", {})
    if avatar.name not in cache:
        chat_id = await get_log_chat(client)
        cache[avatar.name] = await upload_photo(token, chat_id, avatar)
        state.save(data)
    return cache[avatar.name]


async def send_help(client, message):
    """Envía el menú de ayuda con foto y botones a través del bot asistente."""
    token, username = await get_assistant(client)
    if not (_bot and token and username):
        return False
    try:
        file_id = await _avatar_file_id(client, token)
        if not file_id:
            return False
        _photo["file_id"] = file_id
        results = await client.get_inline_bot_results(username, "help")
        await client.send_inline_bot_result(
            message.chat.id, results.query_id, results.results[0].id
        )
        await message.delete()
        return True
    except Exception as e:
        report(e, "ayuda con botones", notify=False)
        return False


async def start_bot(client):
    global _bot, _owner_id
    token, username = await get_assistant(client)
    if not token:
        return
    data = state.load()
    if not data.get("inline_enabled"):
        if await enable_inline(client, username):
            data["inline_enabled"] = True
            state.save(data)
            log.info("Modo inline activado en @%s", username)
    _owner_id = (await client.get_me()).id
    bot = Client(
        "kitdev-bot",
        api_id=API_ID,
        api_hash=API_HASH,
        bot_token=token,
        in_memory=True,
    )
    bot.add_handler(InlineQueryHandler(_on_inline))
    bot.add_handler(CallbackQueryHandler(_on_callback, filters.regex(r"^help:")))
    register_welcome(bot, client, _owner_id, username)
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