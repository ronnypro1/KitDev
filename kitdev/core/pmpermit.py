# kitdev/core/pmpermit.py

import html
import logging
import re
import sqlite3
import time
from pathlib import Path

from pyrogram.handlers import CallbackQueryHandler
from pyrogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQueryResultArticle,
    InlineQueryResultCachedAnimation,
    InlineQueryResultCachedPhoto,
    InlineQueryResultCachedVideo,
    InputTextMessageContent,
)
from pyrogram import filters

from kitdev.core import settings, state
from kitdev.core.assistant import get_assistant, upload_media
from kitdev.core.errors import report, safe
from kitdev.core.i18n import t
from kitdev.core.logs import get_log_chat, send_log
from kitdev.core.users import DB_FILE

log = logging.getLogger("kitdev")

CAPTION_LIMIT = 1000
CUSTOM_EMOJI = re.compile(r'<emoji id="\d+">(.*?)</emoji>', re.S)
QUERY = "pmp"  # consulta inline: "pmp <id>"

_ctx = {"userbot": None, "owner_id": None, "username": None}
PENDING = {}  # id de usuario -> datos para armar el mensaje inline
_conn = None


# ---------- base de datos ----------


def _db():
    global _conn
    if _conn is None:
        DB_FILE.parent.mkdir(exist_ok=True)
        _conn = sqlite3.connect(DB_FILE)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS pmp ("
            "user_id INTEGER PRIMARY KEY, "
            "status TEXT NOT NULL DEFAULT 'pending', "  # pending | approved | rejected
            "warns INTEGER NOT NULL DEFAULT 0, "
            "updated_at INTEGER NOT NULL)"
        )
        try:
            _conn.execute("ALTER TABLE pmp ADD COLUMN manual INTEGER NOT NULL DEFAULT 0")
        except sqlite3.OperationalError:
            pass  # la columna ya existe
        _conn.commit()
    return _conn


def get(user_id):
    """Devuelve (estado, avisos enviados) de un usuario."""
    row = _db().execute(
        "SELECT status, warns FROM pmp WHERE user_id = ?", (user_id,)
    ).fetchone()
    return row if row else ("pending", 0)


def _set(user_id, status, warns, manual=0):
    db = _db()
    db.execute(
        "INSERT OR REPLACE INTO pmp (user_id, status, warns, updated_at, manual) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, status, warns, int(time.time()), manual),
    )
    db.commit()


def is_manual(user_id):
    """True si lo desaprobaste tú: escribirle ya no lo acepta solo, solo .aprobar o el botón."""
    row = _db().execute("SELECT manual FROM pmp WHERE user_id = ?", (user_id,)).fetchone()
    return bool(row and row[0])


def is_approved(user_id):
    return get(user_id)[0] == "approved"


def approve(user_id):
    _set(user_id, "approved", 0)


def reject(user_id):
    _set(user_id, "rejected", get(user_id)[1], int(is_manual(user_id)))


def reset(user_id):
    """Quita la aprobación: avisos a cero y deja de aceptarse solo al escribirle."""
    existed = _db().execute("SELECT 1 FROM pmp WHERE user_id = ?", (user_id,)).fetchone()
    _set(user_id, "pending", 0, manual=1)
    return existed is not None


def add_warn(user_id):
    status, warns = get(user_id)
    _set(user_id, status, warns + 1, int(is_manual(user_id)))
    return warns + 1


# ---------- texto y botones ----------


def _media():
    media = settings.get("pmp_media")
    if media and Path(media["path"]).exists():
        return media
    return None


def default_text():
    return t("pmp.default_text")


def render(template, first_name, user_id, warns, limit, owner_name):
    guest = html.escape(first_name or t("friend"))
    values = {
        "me": html.escape(owner_name or t("owner_fallback")),
        "mention": f'<a href="tg://user?id={user_id}">{guest}</a>',
        "warns": str(warns),
        "limit": str(limit),
        "left": str(max(limit - warns, 0)),
    }
    text = CUSTOM_EMOJI.sub(r"\1", template)  # el bot no envía emojis premium
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text


def _keyboard(user_id, has_media, preview=False):
    flag = 1 if has_media else 0

    def data(action):
        return f"pmp:{'pv' if preview else action}:{user_id}:{flag}"

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(t("pmp.accept_btn"), callback_data=data("ok")),
                InlineKeyboardButton(t("pmp.reject_btn"), callback_data=data("no")),
            ],
            [InlineKeyboardButton(t("pmp.block_btn"), callback_data=data("block"))],
        ]
    )


def preview_keyboard():
    """Los mismos botones, pero sin efecto (para la vista previa del asistente)."""
    return _keyboard(0, False, preview=True)


async def _file_id(token, media):
    """file_id de la media subida con el bot (se guarda para no subirla cada vez)."""
    path = Path(media["path"])
    info = path.stat()
    key = f"{media['type']}:{info.st_mtime_ns}:{info.st_size}"
    data = state.load()
    cache = data.setdefault("pmp_file_ids", {})
    if key not in cache:
        chat_id = await get_log_chat(_ctx["userbot"])
        cache.clear()  # solo interesa la media actual
        cache[key] = await upload_media(token, chat_id, media["type"], path)
        state.save(data)
    return cache[key]


async def build_result(user_id):
    """Resultado inline con el mensaje de PM Permit para ese usuario, o None."""
    info = PENDING.get(user_id)
    if not info:
        return None
    text = render(
        settings.get("pmp_text") or default_text(),
        info["first_name"],
        user_id,
        info["warns"],
        info["limit"],
        info["owner_name"],
    )
    media = _media()
    token, _ = await get_assistant(_ctx["userbot"])
    markup = _keyboard(user_id, bool(media and token))
    if media and token:
        try:
            file_id = await _file_id(token, media)
            caption = text if len(text) <= CAPTION_LIMIT else text[:CAPTION_LIMIT]
            kind = media["type"]
            if kind == "photo":
                return InlineQueryResultCachedPhoto(
                    photo_file_id=file_id, id=QUERY, caption=caption, reply_markup=markup
                )
            if kind == "animation":
                return InlineQueryResultCachedAnimation(
                    animation_file_id=file_id, id=QUERY, caption=caption, reply_markup=markup
                )
            return InlineQueryResultCachedVideo(
                video_file_id=file_id, title="PM Permit", id=QUERY, caption=caption, reply_markup=markup
            )
        except Exception as e:
            report(e, "media de PM Permit", notify=False)
            markup = _keyboard(user_id, False)
    return InlineQueryResultArticle(
        title="PM Permit",
        id=QUERY,
        input_message_content=InputTextMessageContent(text),
        reply_markup=markup,
    )


async def on_inline(inline_query):
    """Responde a la consulta inline "pmp <id>" que hace el propio userbot."""
    if inline_query.from_user.id != _ctx["owner_id"]:
        await inline_query.answer([], cache_time=0)
        return
    match = re.fullmatch(rf"{QUERY} (\d+)", inline_query.query.strip())
    result = await build_result(int(match.group(1))) if match else None
    await inline_query.answer([result] if result else [], cache_time=0, is_personal=True)


# ---------- botones del dueño ----------


async def _edit(callback_query, text, has_media):
    try:
        if has_media:
            await callback_query.edit_message_caption(text, reply_markup=None)
        else:
            await callback_query.edit_message_text(text, reply_markup=None)
    except Exception as e:
        if getattr(e, "ID", "") != "MESSAGE_NOT_MODIFIED":
            raise


@safe("botones de PM Permit", reply="alert")
async def _on_button(client, callback_query):
    if callback_query.from_user.id != _ctx["owner_id"]:
        # El mensaje está en el chat de otra persona: solo el dueño puede usar los botones
        await callback_query.answer(t("pmp.not_yours"), show_alert=True)
        return
    _, action, raw_id, flag = callback_query.data.split(":")
    user_id, has_media = int(raw_id), flag == "1"
    userbot = _ctx["userbot"]
    if action == "pv":
        await callback_query.answer(t("pmp.preview_toast"), show_alert=True)
    elif action == "ok":
        approve(user_id)
        await _edit(callback_query, t("pmp.accepted"), has_media)
        await callback_query.answer(t("pmp.accepted_toast"))
    elif action == "no":
        reject(user_id)
        await _edit(callback_query, t("pmp.rejected"), has_media)
        await callback_query.answer(t("pmp.rejected_toast"))
    elif action == "block":
        await _edit(callback_query, t("pmp.blocked"), has_media)
        await block(userbot, user_id, "botón Bloquear")
        await callback_query.answer(t("pmp.blocked_toast"))
    else:
        await callback_query.answer()


async def block(userbot, user_id, reason):
    """Bloquea al usuario en Telegram y avisa en el grupo de logs (en español)."""
    reject(user_id)
    await userbot.block_user(user_id)
    await send_log(
        userbot,
        "🚫 <b>PM Permit: usuario bloqueado</b>\n\n"
        f"<b>ID:</b> <code>{user_id}</code>\n<b>Motivo:</b> {html.escape(reason)}",
        html_text=True,
    )


def register(bot, userbot, owner_id, username):
    _ctx.update(userbot=userbot, owner_id=owner_id, username=username)
    bot.add_handler(CallbackQueryHandler(_on_button, filters.regex(r"^pmp:")))
