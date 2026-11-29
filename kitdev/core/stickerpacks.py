# kitdev/core/stickerpacks.py

"""Paquetes de stickers: datos de Telegram y tarjetas con botones del bot asistente."""

import logging
import secrets

from pyrogram import filters, raw
from pyrogram.handlers import CallbackQueryHandler
from pyrogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQueryResultArticle,
    InputTextMessageContent,
)

from kitdev.core import cmdprefix
from kitdev.core import sudo
from kitdev.core.assistant import get_assistant
from kitdev.core.errors import report, safe
from kitdev.core.i18n import t

log = logging.getLogger("kitdev")

QUERY = "stk"  # consulta inline: "stk <clave>"
GROUPS = ("static", "animated", "video", "emoji")
MAX_LIST = 30  # paquetes que se muestran por sección
LINK = "https://t.me/addstickers/{}"

_ctx = {"bot": None, "userbot": None, "owner_id": None}
CARDS = {}  # clave -> (texto, filas de botones): para la consulta inline que sigue


# ---------- datos de Telegram ----------


def group_of(sticker_set, document=None):
    """Sección de un paquete: emoji / animado / video / estático (se deduce del archivo de la portada)."""
    if getattr(sticker_set, "emojis", False):
        return "emoji"
    mime = getattr(document, "mime_type", "") or ""
    if mime == "application/x-tgsticker":
        return "animated"
    if mime == "video/webm":
        return "video"
    return "static"


def _cover(item):
    cover = getattr(item, "cover", None)
    if cover is None:
        covers = getattr(item, "covers", None) or getattr(item, "documents", None) or []
        cover = covers[0] if covers else None
    return cover


def _summary(sticker_set, document):
    return {
        "title": sticker_set.title,
        "short": sticker_set.short_name,
        "count": sticker_set.count,
        "group": group_of(sticker_set, document),
        "official": bool(getattr(sticker_set, "official", False)),
        "creator": bool(getattr(sticker_set, "creator", False)),
    }


async def my_sets(client):
    """Los paquetes que creaste tú."""
    result = await client.invoke(raw.functions.messages.GetMyStickers(offset_id=0, limit=100))
    return [_summary(item.set, _cover(item)) for item in result.sets]


async def get_set(client, short_name):
    """Datos de un paquete por su nombre corto. Falla si no existe."""
    result = await client.invoke(
        raw.functions.messages.GetStickerSet(
            stickerset=raw.types.InputStickerSetShortName(short_name=short_name), hash=0
        )
    )
    documents = getattr(result, "documents", None) or []
    return _summary(result.set, documents[0] if documents else None)


def short_name_from(text):
    """Nombre corto a partir de un nombre o de un enlace (t.me/addstickers/..., t.me/addemoji/...)."""
    text = text.strip().rstrip("/")
    for marker in ("/addstickers/", "/addemoji/"):
        if marker in text:
            return text.split(marker, 1)[1].split("?")[0]
    return text


# ---------- textos y botones ----------


def pack_text(info):
    return t(
        "stk.pack_info",
        title=_esc(info["title"]),
        type=t(f"stk.t_{info['group']}"),
        count=info["count"],
        short=info["short"],
        mine=t("yes") if info["creator"] else t("no"),
    )


def _esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def menu_card(sets):
    """Texto y botones del menú principal: una sección por tipo de paquete."""
    if not sets:
        return t("stk.no_packs", prefix=cmdprefix.current()), []
    buttons = []
    for group in GROUPS:
        found = [s for s in sets if s["group"] == group]
        if found:
            buttons.append({"text": f"{t('stk.g_' + group)} ({len(found)})", "data": f"stk:g:{group}"})
    return t("stk.menu", total=len(sets)), [buttons[i : i + 2] for i in range(0, len(buttons), 2)]


def group_card(sets, group):
    found = [s for s in sets if s["group"] == group]
    if not found:
        return None
    rows = [
        [{"text": f"{_plain(s['title'])} ({s['count']})", "data": f"stk:p:{group}:{i}"}]
        for i, s in enumerate(found[:MAX_LIST])
    ]
    rows.append([{"text": t("stk.back"), "data": "stk:menu"}])
    return t("stk.group", label=t(f"stk.g_{group}"), count=len(found)), rows


def pack_card(info, back=None):
    rows = [[{"text": t("stk.open"), "url": LINK.format(info["short"])}]]
    if back:
        rows.append([{"text": t("stk.back"), "data": back}])
    return pack_text(info), rows


def _plain(text):
    return str(text)[:40]


def _markup(rows):
    keyboard = []
    for row in rows:
        keyboard.append(
            [
                InlineKeyboardButton(b["text"], url=b["url"]) if "url" in b
                else InlineKeyboardButton(b["text"], callback_data=b["data"])
                for b in row
            ]
        )
    return InlineKeyboardMarkup(keyboard) if keyboard else None


# ---------- tarjetas con botones (bot asistente) ----------


def available():
    return _ctx["bot"] is not None


async def send_card(userbot, chat_id, text, rows):
    """Envía una tarjeta con botones usando el bot asistente (modo inline). False si no se pudo."""
    if not available():
        return False
    _, username = await get_assistant(userbot)
    if not username:
        return False
    key = secrets.token_hex(4)
    CARDS[key] = (text, rows)
    try:
        results = await userbot.get_inline_bot_results(username, f"{QUERY} {key}")
        if not results.results:
            return False
        await userbot.send_inline_bot_result(chat_id, results.query_id, results.results[0].id)
        return True
    except Exception as e:
        report(e, "tarjeta de stickers", notify=False)
        return False
    finally:
        CARDS.pop(key, None)


async def on_inline(inline_query):
    """Responde a la consulta inline "stk <clave>" que hace el propio userbot."""
    if inline_query.from_user.id != _ctx["owner_id"]:
        await inline_query.answer([], cache_time=0)
        return
    key = inline_query.query.strip().split(" ", 1)[-1]
    card = CARDS.get(key)
    if not card:
        await inline_query.answer([], cache_time=0)
        return
    text, rows = card
    result = InlineQueryResultArticle(
        title="Stickers",
        id=QUERY,
        input_message_content=InputTextMessageContent(text),
        reply_markup=_markup(rows),
    )
    await inline_query.answer([result], cache_time=0, is_personal=True)


async def _edit(callback_query, text, rows):
    try:
        await callback_query.edit_message_text(text, reply_markup=_markup(rows))
    except Exception as e:
        if getattr(e, "ID", "") != "MESSAGE_NOT_MODIFIED":
            raise


@safe("botones de stickers", reply="alert")
async def _on_button(client, callback_query):
    if callback_query.from_user.id != _ctx["owner_id"] and not sudo.is_full(callback_query.from_user.id):
        await callback_query.answer(t("stk.not_yours_buttons"), show_alert=True)
        return
    parts = callback_query.data.split(":")
    userbot = _ctx["userbot"]
    sets = await my_sets(userbot)
    if parts[1] == "menu":
        text, rows = menu_card(sets)
    elif parts[1] == "g":
        card = group_card(sets, parts[2])
        text, rows = card if card else menu_card(sets)
    elif parts[1] == "p":
        found = [s for s in sets if s["group"] == parts[2]]
        index = int(parts[3])
        if index >= len(found):
            await callback_query.answer(t("stk.stale", prefix=cmdprefix.current()), show_alert=True)
            return
        text, rows = pack_card(found[index], back=f"stk:g:{parts[2]}")
    else:
        await callback_query.answer()
        return
    await _edit(callback_query, text, rows)
    await callback_query.answer()


def register(bot, userbot, owner_id, username):
    _ctx.update(bot=bot, userbot=userbot, owner_id=owner_id)
    bot.add_handler(CallbackQueryHandler(_on_button, filters.regex(r"^stk:")))
