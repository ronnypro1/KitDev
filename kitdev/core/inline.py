# kitdev/core/inline.py

import asyncio
import html
import logging
import re
import secrets
import time
from pathlib import Path

from pyrogram import Client, enums, filters, raw
from pyrogram.handlers import CallbackQueryHandler, InlineQueryHandler
from pyrogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQueryResultArticle,
    InlineQueryResultCachedAnimation,
    InlineQueryResultCachedPhoto,
    InlineQueryResultCachedVideo,
    InputTextMessageContent,
    EphemeralMessageParameters,
    InputMediaAnimation,
    InputMediaDocument,
    InputMediaPhoto,
    InputMediaVideo,
    InputRichMessage,
    InputRichMessageContent,
    InputRichMessageMedia,
    LinkPreviewOptions,
)

from kitdev import plugins as plugins_package
from kitdev.config import API_HASH, API_ID
from kitdev.core import cmdprefix
from kitdev.core import loader, pmpermit, settings, state, stickerpacks, sudo, updater, whisper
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
from kitdev.core.logs import get_log_chat, send_log
from kitdev.core.welcome import SETTINGS_PAYLOAD
from kitdev.core.welcome import register as register_welcome

log = logging.getLogger("kitdev")

PER_PAGE = 8
CAPTION_LIMIT = 1000  # Telegram admite 1024 en el pie de foto; las etiquetas HTML cuentan de más aquí
RICH_LIMIT = 3000  # el mensaje rico admite mucho más texto que un pie de foto

# Menú de ayuda como mensaje rico (Kurigram ≥ 2.2.25 / Bot API 10.3): imagen arriba, tablas y botones de color.
HELP_RICH = True  # False = vuelve a foto + pie de foto de siempre
HELP_BOTONES_EN_MENSAJE = True  # True = botones dentro del mensaje rico; False = teclado debajo
HELP_ANCHO_FILA = 30  # ancho objetivo de cada fila de botones (se rellena con espacios Braille invisibles)
CONFIRM_QUERY = "confirm"
RICH_QUERY = "rich"  # "rich <código>": el asistente entrega un mensaje rico (por ejemplo, una tabla) armado por un comando
_rich_pending = {}  # código -> {"html", "at"}
LINKS_QUERY = "links"  # "links <código>": el asistente entrega un mensaje con botones de enlace armado por un addon o comando
_links_pending = {}  # código -> {"text", "rows", "at"}
CONFIRM_TTL = 300  # segundos que una confirmación pendiente sigue vigente
GROUP_TYPES = (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP, enums.ChatType.FORUM)
_confirms = {}  # código -> confirmación pendiente
_rich_ok = True  # se apaga solo si Telegram rechaza el mensaje rico (se usa foto + pie de foto)

_bot = None
_userbot = None
_owner_id = None
_bot_username = None
_photo = {}  # media del menú en uso: {"kind": ..., "file_id": ..., "avatar": ...}
_documents = {}
_RICH_MEDIA_ID = "menu"
INVALID_MEDIA = {"PHOTO_INVALID", "DOCUMENT_INVALID", "MEDIA_INVALID", "FILE_ID_INVALID", "WEBDOCUMENT_INVALID"}


# ---------- menús ----------


RED = enums.ButtonStyle.DANGER
GREEN = enums.ButtonStyle.SUCCESS
BLUE = enums.ButtonStyle.PRIMARY


def _button(text, data, style=enums.ButtonStyle.DEFAULT):
    return InlineKeyboardButton(text, callback_data=data, style=style)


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
    if _bot_username:
        lines += ["", t("help.secret_tip", bot=_bot_username)]
    if loader.FAILED:
        lines += ["", t("help.errors_line", count=len(loader.FAILED))]
    last = []
    if _bot_username:
        last.append(InlineKeyboardButton(t("menu.settings"), url=f"https://t.me/{_bot_username}?start={SETTINGS_PAYLOAD}", style=GREEN))
    last.append(_button(t("help.close_btn"), "help:close", RED))
    rows = [
        [_button("📦 Plugins", "help:list:plugin:0", GREEN), _button("🧩 Addons", "help:list:addon:0", GREEN)],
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
        text = t("help.empty", title=title, prefix=cmdprefix.current())
    chunk = names[page * PER_PAGE : (page + 1) * PER_PAGE]
    rows = []
    for i in range(0, len(chunk), 2):
        rows.append([_button(f"✘ {n} ✘", f"help:plug:{kind}:{n}", GREEN) for n in chunk[i : i + 2]])
    if pages > 1:
        rows.append(
            [
                _button(t("help.prev"), f"help:list:{kind}:{page - 1}", BLUE),
                _button(t("help.back"), "help:home", BLUE),
                _button(t("help.next"), f"help:list:{kind}:{page + 1}", BLUE),
            ]
        )
    else:
        rows.append([_button(t("help.back"), "help:home", BLUE)])
    return text, InlineKeyboardMarkup(rows)


def _detail(kind, name, sent=False):
    info = PLUGINS.get(name)
    if not info or info["kind"] != kind:
        return (
            t("help.gone_addon" if kind == "addon" else "help.gone"),
            InlineKeyboardMarkup([[_button(t("help.back"), f"help:list:{kind}:0", BLUE)]]),
        )
    limit = _limit()
    commands = sorted(info["commands"].items())
    icon = "📄" if sent else "📦"
    header = t("help.header", icon=icon, name=html.escape(name), count=len(commands)) + "\n"
    lines = [header]
    used = len(header)
    # Los plugins incluidos pueden traer explicación y descripciones traducidas (plugin.* y cmd.*)
    note = loader.help_note(name, kind, cmdprefix.current())
    if note:
        lines.append(note + "\n")
        used += len(note) + 2
    credit = loader.help_credit(name, kind)
    if credit:
        used += len(credit) + 3  # se deja sitio para la firma del addon al final
    groups = loader.command_groups(kind, commands, cmdprefix.current())  # alias con la misma descripción, juntos
    codes = [[f"<code>{cmdprefix.current()}{html.escape(c)}</code>" for c in names] for names, _ in groups]
    items = [" ".join(group) for group in codes]
    described = 0
    for index, (names, desc) in enumerate(groups):
        line = f"• {' / '.join(codes[index])} — {html.escape(desc)}"
        # Se deja sitio para que los comandos que ya no caben con descripción salgan al menos con su nombre
        rest = " ".join(items[index + 1 :])
        reserve = len(rest) + 1 if rest else 0
        if used + len(line) + reserve > limit:
            break
        lines.append(line)
        used += len(line) + 1
        described += 1
    names, shown, budget = items[described:], [], used
    for item in names:
        if budget + len(item) + 1 > limit:
            break
        shown.append(item)
        budget += len(item) + 1
    if shown:
        lines.append(" ".join(shown))
    if len(names) > len(shown):
        lines.append(t("help.more", count=len(names) - len(shown)))
    if sent:
        lines.append(t("help.install_hint", prefix=cmdprefix.current()))
    if credit:
        lines += ["", credit]
    if sent:
        rows = [[_button(t("help.back"), f"help:unsend:{kind}:{name}", BLUE)]]
    else:
        page = _names(kind).index(name) // PER_PAGE
        rows = [
            [_button(t("help.send_addon_btn" if kind == "addon" else "help.send_btn"), f"help:send:{kind}:{name}", GREEN)],
            [_button(t("help.back"), f"help:list:{kind}:{page}", BLUE)],
        ]
    return "\n".join(lines), InlineKeyboardMarkup(rows)


# ---------- mensaje rico (tablas, imagen y botones de color) ----------

# "• <code>.cmd</code> — descripción"  →  fila de tabla [comando | descripción]
_RE_FILA_CMD = re.compile(r"^• (<code>.+?</code>) — (.+)$")
# "Plugins ~ 12"  →  fila de tabla [etiqueta | valor]
_RE_FILA_DATO = re.compile(r"^([^<>~•]+?) ~ (.+)$")

def _limit():
    return RICH_LIMIT if HELP_RICH and _rich_ok else CAPTION_LIMIT


def _tabla_html(filas, alineacion, compact=True):
    izq, der = alineacion
    celdas = "".join(
        f'<tr><td align="{izq}" valign="middle">{a}</td><td align="{der}" valign="middle">{b}</td></tr>'
        for a, b in filas
    )
    return f"<table bordered{' compact' if compact else ''}>{celdas}</table>"


def _to_rich_html(text, compact=True):
    """HTML clásico de Telegram → HTML de mensaje rico.

    En el HTML rico un '\n' suelto no es salto de línea: cada bloque va en <p> y cada línea con <br>.
    Las líneas '• <code>cmd</code> — descripción' y 'Etiqueta ~ valor' se agrupan en tablas.
    """
    partes, parrafo, filas, modo = [], [], [], None

    def cerrar_parrafo():
        if parrafo:
            partes.append("<p>" + "<br>".join(parrafo) + "</p>")
            parrafo.clear()

    def cerrar_tabla():
        if filas:
            partes.append(_tabla_html(filas, ("left", "left") if modo == "cmd" else ("left", "right"), compact))
            filas.clear()

    for linea in (text or "").strip("\n").split("\n"):
        if linea.startswith("<blockquote>") and linea.endswith("</blockquote>"):
            cerrar_tabla()
            cerrar_parrafo()
            partes.append(f"<blockquote><p>{linea[12:-13]}</p></blockquote>")  # la cita es un bloque propio
            continue
        m_cmd, m_dato = _RE_FILA_CMD.match(linea), _RE_FILA_DATO.match(linea)
        nuevo = "cmd" if m_cmd else "dato" if m_dato else None
        if nuevo:
            if modo != nuevo:
                cerrar_tabla()
            cerrar_parrafo()
            modo = nuevo
            m = m_cmd or m_dato
            filas.append((m.group(1), m.group(2)))
        elif not linea.strip():
            cerrar_tabla()
            cerrar_parrafo()
        else:
            cerrar_tabla()
            parrafo.append(linea)
    cerrar_tabla()
    cerrar_parrafo()
    return "".join(partes)


def _rellenar(texto, ancho):
    """La API no tiene campo de ancho: se centra el texto con espacios Braille en blanco (U+2800)."""
    falta = max(0, ancho - len(texto))
    return "\u2800" * (falta // 2) + texto + "\u2800" * (falta - falta // 2)


def _botones_html(markup):
    """InlineKeyboardMarkup → filas <tg-button-row>. Devuelve (html, True), o ("", False) si hay un botón
    que no es de callback ni de URL (entonces el teclado va debajo del mensaje)."""
    if not markup or not getattr(markup, "inline_keyboard", None):
        return "", True
    filas = []
    for fila in markup.inline_keyboard:
        botones = []
        for btn in fila:
            data = btn.callback_data
            if isinstance(data, bytes):
                data = data.decode(errors="ignore")
            estilo = btn.style.name.lower() if btn.style != enums.ButtonStyle.DEFAULT else None
            attr = f' style="{estilo}"' if estilo else ""
            texto = html.escape(_rellenar(btn.text, HELP_ANCHO_FILA // len(fila)), quote=False)
            icono = getattr(btn, "icon_custom_emoji_id", None)
            if icono:  # emoji premium delante del texto (en el botón rico va dentro del texto)
                alterno = html.escape(getattr(btn, "emoji_alt", None) or "⭐", quote=False)
                texto = f'<tg-emoji emoji-id="{html.escape(str(icono), quote=True)}">{alterno}</tg-emoji> {texto}'
            if data:
                botones.append(
                    f'<tg-button type="callback_data"{attr} data="{html.escape(data, quote=True)}">{texto}</tg-button>'
                )
            elif btn.url:
                botones.append(
                    f'<tg-button type="url"{attr} url="{html.escape(btn.url, quote=True)}">{texto}</tg-button>'
                )
            else:
                return "", False
        filas.append('<tg-button-row align="center">' + "".join(botones) + "</tg-button-row>")
    return "".join(filas), True


def _rich(text, markup, media=None, inside=None, compact=True):
    """(InputRichMessage, teclado_debajo): imagen/video arriba, texto con tablas y botones dentro del mensaje."""
    arriba, archivos = "", None
    if media and media[1]:
        kind, file_id = media
        if kind == "video":
            arriba = f'<video src="tg://video?id={_RICH_MEDIA_ID}"/>'
            item = InputMediaVideo(file_id)
        elif kind == "animation":
            arriba = f'<video src="tg://video?id={_RICH_MEDIA_ID}"/>'
            item = InputMediaAnimation(file_id)
        else:
            arriba = f'<img src="tg://photo?id={_RICH_MEDIA_ID}"/>'
            item = InputMediaPhoto(file_id)
        archivos = [InputRichMessageMedia(id=_RICH_MEDIA_ID, media=item)]
    cuerpo = arriba + _to_rich_html(text, compact)
    debajo = markup
    if HELP_BOTONES_EN_MENSAJE if inside is None else inside:
        botones, ok = _botones_html(markup)
        if ok:
            cuerpo += botones
            debajo = None
    return InputRichMessage(html=cuerpo, media=archivos), debajo


def rich_message(text, markup, media=None, inside=None, compact=True):
    """Para otros módulos: (InputRichMessage, teclado_debajo). `media` = (tipo, archivo o file_id)."""
    return _rich(text, markup, media, inside, compact)


def rich_available():
    """¿Se pueden enviar mensajes ricos? (se apaga solo si Telegram los rechaza)."""
    return HELP_RICH and _rich_ok


def rich_html(body, markup, inside=True):
    """Para otros módulos: (InputRichMessage, teclado_debajo) con el HTML rico ya armado.

    Los botones con color van dentro del mensaje si todos son de callback o de enlace.
    """
    debajo = markup
    if inside:
        botones, ok = _botones_html(markup)
        if ok:
            body += botones
            debajo = None
    return InputRichMessage(html=body), debajo


def _menu_result_rich(text, markup, media):
    rich, debajo = _rich(text, markup, media)
    return InlineQueryResultArticle(
        title="KitDev",
        id="help",
        description=t("help.title").replace("<b>", "").replace("</b>", ""),
        input_message_content=InputRichMessageContent(rich),
        reply_markup=debajo,
    )


def _ephemeral_id(callback_query):
    """Id del mensaje efímero del que viene el botón, o None si es un mensaje normal o inline."""
    message = getattr(callback_query, "message", None)
    return getattr(message, "ephemeral_message_id", None) if message else None


async def _send_ephemeral(message, text, markup, media=None):
    """Envía un mensaje que solo ve el dueño, en el mismo grupo. False si no se pudo (p. ej. el bot no es admin)."""
    if not (_bot and settings.get("ephemeral_enabled") and message.chat.type in GROUP_TYPES):
        return False  # apagado en Ajustes → Help, o chat que no es un grupo
    try:
        rich, below = _rich(text, markup, media)
        await _bot.send_rich_message(
            message.chat.id,
            rich,
            message_thread_id=getattr(message, "message_thread_id", None),
            ephemeral_message_parameters=EphemeralMessageParameters(receiver_user_id=_owner_id),
            reply_markup=below,
        )
        return True
    except Exception as e:
        log.info("No se pudo enviar el mensaje efímero en %s, se usa el mensaje normal: %s", message.chat.id, e)
        return False


async def _edit_rich(callback_query, rich, markup):
    """Edita el mensaje de un botón: efímero o inline, ambos con contenido rico."""
    eph = _ephemeral_id(callback_query)
    if eph:
        await _bot.edit_ephemeral_message_text(
            chat_id=callback_query.message.chat.id,
            receiver_user_id=callback_query.from_user.id,
            ephemeral_message_id=eph,
            rich_message=rich,
            reply_markup=markup,
        )
    else:
        await callback_query.edit_message_text(rich_message=rich, reply_markup=markup)


async def _edit_any(callback_query, text, markup):
    """Pone `text` (HTML clásico) en el mensaje del botón; rico si se puede y, si no, texto normal."""
    try:
        rich, below = _rich(text, markup)
        await _edit_rich(callback_query, rich, below)
        return
    except Exception as e:
        if getattr(e, "ID", "") == "MESSAGE_NOT_MODIFIED":
            return
    eph = _ephemeral_id(callback_query)
    if eph:
        await _bot.edit_ephemeral_message_text(
            chat_id=callback_query.message.chat.id,
            receiver_user_id=callback_query.from_user.id,
            ephemeral_message_id=eph,
            text=text,
            reply_markup=markup,
        )
    else:
        await callback_query.edit_message_text(text, reply_markup=markup)


_edit_error_sent = False


async def _report_edit_failure(error):
    """Avisa una vez (por arranque) en el grupo de logs por qué el menú cayó al modo clásico."""
    global _edit_error_sent
    log.warning("Edición rica del menú falló, se usa el menú clásico: %s: %s", type(error).__name__, error)
    if _edit_error_sent or _userbot is None:
        return
    _edit_error_sent = True
    detail = html.escape(f"{type(error).__name__}: {getattr(error, 'ID', '') or error}"[:300])
    await send_log(
        _userbot,
        "⚠️ <b>El menú de ayuda no se pudo editar como mensaje rico</b>\n"
        f"<code>{detail}</code>\nSe usa el menú clásico (foto + botones).",
        html_text=True,
    )


async def _edit_menu(callback_query, text, markup, with_media=True):
    """Edita el menú: como mensaje rico si se puede; si no, como pie de foto (menú clásico).

    Primero se intenta rico con la imagen; si Telegram lo rechaza, rico sin imagen (así al menos
    siguen las tablas y los botones de color); y solo al final el menú clásico.
    """
    if HELP_RICH and _rich_ok:
        media, error = None, None
        if with_media:
            try:
                token, _ = await get_assistant(_userbot)
                media = await _current_media(token) if token else None
            except Exception as e:
                error = e
        for attempt in ([media, None] if media else [None]):
            try:
                rich, debajo = _rich(text, markup, attempt)
                await _edit_rich(callback_query, rich, debajo)
                return
            except Exception as e:
                if getattr(e, "ID", "") == "MESSAGE_NOT_MODIFIED":
                    return
                error = e
        await _report_edit_failure(error)
    if _ephemeral_id(callback_query):
        await _edit_any(callback_query, text, markup)
        return
    await _edit_caption(callback_query, text, markup)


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


async def _send_plugin_pm(kind, name):
    """Manda el .py al chat del dueño con el bot asistente. Devuelve un texto (aviso o error)."""
    token, _ = await get_assistant(_userbot)
    path = _plugin_path(kind, name)
    if not token or not path.exists():
        return t("help.file_fail")
    file_id = await _document_id(token, kind, name, path)
    text, _ = _detail(kind, name, sent=True)
    try:
        await _bot.send_document(_owner_id, file_id, caption=text)
    except Exception as e:
        report(e, "enviar plugin por el asistente", notify=False)
        return t("help.file_fail")
    return t("help.sent_pm", name=name, bot=_bot_username)


async def _unsend_plugin(callback_query, kind, name):
    """Vuelve de la vista de archivo a la de foto. Devuelve un texto de error o None."""
    token, _ = await get_assistant(_userbot)
    media = await _current_media(token) if token else None
    if not media or not media[1]:
        return t("help.photo_fail", prefix=cmdprefix.current())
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
    if inline_query.query.strip().startswith(CONFIRM_QUERY + " "):
        await _answer_confirm(inline_query)
        return
    if inline_query.query.strip().startswith(RICH_QUERY + " "):
        await _answer_rich(inline_query)
        return
    if inline_query.query.strip().startswith(LINKS_QUERY + " "):
        await _answer_links(inline_query)
        return
    secret = whisper.parse(inline_query.query)
    if secret:
        try:
            await _answer_whisper(inline_query, *secret)
        except Exception as exc:
            # Telegram/DB errors can embed the inline query itself. Never report it.
            log.warning("Whisper creation failed: %s", type(exc).__name__)
            try:
                await inline_query.answer([], cache_time=0, is_personal=True)
            except Exception:
                pass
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
    await _answer_menu(inline_query, _photo.get("kind", "photo"), file_id, text, markup)


async def _answer_menu(inline_query, kind, file_id, text, markup, retried=False):
    """Responde con el menú: mensaje rico si se puede; si no, foto + pie de foto de siempre."""
    global _rich_ok
    if HELP_RICH and _rich_ok:
        try:
            result = _menu_result_rich(text, markup, (kind, file_id))
            await inline_query.answer([result], cache_time=0, is_personal=True)
            return
        except Exception as e:
            if getattr(e, "ID", "") not in INVALID_MEDIA:
                _rich_ok = False
                log.warning("Telegram rechazó el menú rico, se usa foto + pie de foto (reinicia para reintentar): %s", e)
    try:
        result = _menu_result(kind, file_id, text, markup)
        await inline_query.answer([result], cache_time=0, is_personal=True)
    except Exception as e:
        if getattr(e, "ID", "") in INVALID_MEDIA and not retried:
            # El file_id guardado ya no sirve (otro bot, archivo viejo): se sube de nuevo y se reintenta
            try:
                token, _ = await get_assistant(_userbot)
                new_kind, new_id = await _help_file(_userbot, token, force=True)
                _photo.update(kind=new_kind, file_id=new_id)
                await _answer_menu(inline_query, new_kind, new_id, text, markup, retried=True)
                return
            except Exception as retry_error:
                e = retry_error
        report(e, "menú con foto", notify=False)
        await inline_query.answer([], cache_time=0)


# ---------- mensajes secretos ----------


def _target_html(target):
    if target.startswith("@"):
        return html.escape(target)
    return f'<a href="tg://user?id={target}">{target}</a>'


def _whisper_markup(token):
    return InlineKeyboardMarkup(
        [[_button(t("whisper.view_btn"), f"wh:view:{token}", BLUE), _button(t("whisper.del_btn"), f"wh:del:{token}", RED)]]
    )


async def _answer_whisper(inline_query, target, text):
    if inline_query.from_user.id != _owner_id:
        await inline_query.answer([], cache_time=0)
        return
    plain = html.escape(target)
    if len(text) > whisper.MAX_TEXT:
        warning = t("whisper.too_long", max=whisper.MAX_TEXT, count=len(text))
        result = InlineQueryResultArticle(
            title=warning,
            id="whisper-long",
            input_message_content=InputTextMessageContent(warning, parse_mode=enums.ParseMode.HTML),
        )
        await inline_query.answer([result], cache_time=0, is_personal=True)
        return
    recipient = await whisper.resolve(_userbot, target)
    if recipient is None:
        warning = t("whisper.invalid_target")
        result = InlineQueryResultArticle(
            title=warning, id="whisper-invalid",
            input_message_content=InputTextMessageContent(warning, parse_mode=enums.ParseMode.HTML),
        )
        await inline_query.answer([result], cache_time=0, is_personal=True)
        return
    token = await whisper.create(recipient, text)
    body, markup = t("whisper.message", target=_target_html(recipient)), _whisper_markup(token)
    title, description = t("whisper.title", target=plain), t("whisper.desc", target=plain)
    if HELP_RICH and _rich_ok:
        try:
            rich, below = _rich(body, markup)
            result = InlineQueryResultArticle(
                title=title,
                id=token,
                description=description,
                input_message_content=InputRichMessageContent(rich),
                reply_markup=below,
            )
            await inline_query.answer([result], cache_time=0, is_personal=True)
            return
        except Exception as e:
            log.warning("El mensaje secreto rico falló, se usa texto normal: %s", type(e).__name__)
    result = InlineQueryResultArticle(
        title=title,
        id=token,
        description=description,
        input_message_content=InputTextMessageContent(body, parse_mode=enums.ParseMode.HTML),
        reply_markup=markup,
    )
    await inline_query.answer([result], cache_time=0, is_personal=True)


async def _on_whisper(client, callback_query):
    try:
        await _handle_whisper(callback_query)
    except Exception as exc:
        # Do not forward exceptions containing a secret or callback token.
        log.warning("Whisper callback failed: %s", type(exc).__name__)
        try:
            await callback_query.answer(t("whisper.gone"), show_alert=True)
        except Exception:
            pass


async def _handle_whisper(callback_query):
    parts = (callback_query.data or "").split(":", 2)
    if len(parts) != 3 or parts[1] not in ("view", "del") or callback_query.from_user is None:
        await callback_query.answer(t("whisper.gone"), show_alert=True)
        return
    _, action, token = parts
    row = await whisper.get(token)
    if not row:
        await callback_query.answer(t("whisper.gone"), show_alert=True)
        return
    target, text, read_at = row
    user = callback_query.from_user
    is_owner = user.id == _owner_id
    if action == "del":
        if not is_owner:
            await callback_query.answer(t("help.not_yours"), show_alert=True)
            return
        await whisper.delete(token)
        await callback_query.answer()
        await _edit_any(callback_query, t("whisper.deleted"), None)
        return
    if not (is_owner or whisper.allowed(target, user)):
        await callback_query.answer(t("whisper.not_for_you"), show_alert=True)
        return
    await callback_query.answer(text, show_alert=True)  # la ventana emergente: solo la ve quien pulsó
    if not is_owner and await whisper.mark_read(token):
        body = t("whisper.message", target=_target_html(target)) + "\n" + t("whisper.read", target=_target_html(target))
        await _edit_any(callback_query, body, _whisper_markup(token))


# ---------- mensajes ricos armados por comandos (tablas, listas) ----------


async def send_rich_html(client, message, html_text):
    """Envía en el chat de `message` un mensaje rico (HTML de mensaje rico) a través del asistente.

    Devuelve True si se envió (y borra el comando) o False si no se pudo: sin asistente, sin mensajes ricos
    o rechazado por Telegram; quien llama debe responder con texto normal.
    """
    token, username = await get_assistant(client)
    if not (_bot and token and username and HELP_RICH and _rich_ok):
        return False
    limit = time.time() - CONFIRM_TTL
    for old in [c for c, entry in _rich_pending.items() if entry["at"] < limit]:
        _rich_pending.pop(old, None)
    code = secrets.token_hex(4)
    _rich_pending[code] = {"html": html_text, "at": time.time()}
    try:
        results = await client.get_inline_bot_results(username, f"{RICH_QUERY} {code}")
        if not results.results:
            return False
        await client.send_inline_bot_result(message.chat.id, results.query_id, results.results[0].id)
        try:
            await message.delete()
        except Exception:
            # Delivery succeeded; do not send a duplicate fallback if cleanup fails.
            log.debug("No se pudo borrar el comando del mensaje rico")
        return True
    except Exception as e:
        log.warning("No pude enviar el mensaje rico: %s", e)
        return False
    finally:
        _rich_pending.pop(code, None)


async def _answer_rich(inline_query):
    parts = inline_query.query.strip().split(maxsplit=1)
    entry = _rich_pending.get(parts[1]) if len(parts) == 2 else None
    if inline_query.from_user.id != _owner_id or not entry:
        await inline_query.answer([], cache_time=0)
        return
    try:
        result = InlineQueryResultArticle(
            title="KitDev",
            id="rich",
            input_message_content=InputRichMessageContent(InputRichMessage(html=entry["html"])),
        )
        await inline_query.answer([result], cache_time=0, is_personal=True)
    except Exception as e:
        log.warning("Telegram rechazó el mensaje rico: %s", e)
        await inline_query.answer([], cache_time=0)


# ---------- mensajes con botones de enlace armados por addons o comandos ----------


async def send_link_buttons(client, message, text, rows, *, delete=True):
    """Envía en el chat de `message`, a través del asistente («vía @tu_bot»), un texto con botones de enlace.

    `text` es HTML de Telegram y `rows` una lista de filas de pares (texto del botón, URL), por ejemplo
    `[[("SpaceBin", url), ("Raw", raw_url)]]`. Los botones de enlace los puede enviar el asistente, no tu cuenta.
    Devuelve True si se envió (y, con `delete`, borra el comando) o False si no se pudo: sin asistente o rechazado
    por Telegram. Quien llama debe responder entonces con el texto y los enlaces a mano.
    """
    token, username = await get_assistant(client)
    if not (_bot and token and username):
        return False
    clean = [[(str(label), str(url)) for label, url in row if label and url] for row in rows]
    clean = [row for row in clean if row]
    if not clean:
        return False
    limit = time.time() - CONFIRM_TTL
    for old in [c for c, entry in _links_pending.items() if entry["at"] < limit]:
        _links_pending.pop(old, None)
    code = secrets.token_hex(4)
    _links_pending[code] = {"text": text, "rows": clean, "at": time.time()}
    try:
        results = await client.get_inline_bot_results(username, f"{LINKS_QUERY} {code}")
        if not results.results:
            return False
        await client.send_inline_bot_result(message.chat.id, results.query_id, results.results[0].id)
        if delete:
            await message.delete()
        return True
    except Exception as e:
        log.warning("No pude enviar el mensaje con botones: %s", e)
        return False
    finally:
        _links_pending.pop(code, None)


async def _answer_links(inline_query):
    parts = inline_query.query.strip().split(maxsplit=1)
    entry = _links_pending.get(parts[1]) if len(parts) == 2 else None
    if inline_query.from_user.id != _owner_id or not entry:
        await inline_query.answer([], cache_time=0)
        return
    try:
        markup = InlineKeyboardMarkup([[InlineKeyboardButton(label, url=url) for label, url in row] for row in entry["rows"]])
        result = InlineQueryResultArticle(
            title="KitDev",
            id="links",
            input_message_content=InputTextMessageContent(
                entry["text"], parse_mode=enums.ParseMode.HTML, link_preview_options=LinkPreviewOptions(is_disabled=True)
            ),
            reply_markup=markup,
        )
        await inline_query.answer([result], cache_time=0, is_personal=True)
    except Exception as e:
        log.warning("Telegram rechazó el mensaje con botones: %s", e)
        await inline_query.answer([], cache_time=0)


# ---------- confirmaciones con botones ----------


def _prune_confirms():
    limit = time.time() - CONFIRM_TTL
    for code in [c for c, entry in _confirms.items() if entry["at"] < limit]:
        _confirms.pop(code, None)


async def ask_confirm(client, message, text, on_yes, *, yes_label, no_label, cancelled_text, working_text):
    """Pregunta Sí/No con botones antes de hacer algo. Devuelve False si no hay asistente (sin botones).

    Si el bot es admin del grupo, la pregunta es un mensaje efímero (solo la ves tú); si no, es un mensaje
    normal del bot. `on_yes(update)` se ejecuta solo si pulsas Sí; devuelve el texto final y puede llamar a
    `await update(texto)` para mostrar el progreso. Se borra el mensaje con tu comando.
    """
    token, username = await get_assistant(client)
    if not (_bot and token and username):
        return False
    _prune_confirms()
    from kitdev.core.access import actor_id, chat_id
    actor = actor_id(message)
    command = (getattr(message, "command", None) or [""])[0].lower()
    if actor is None or (actor != _owner_id and not sudo.may_execute(actor, command)):
        return False
    code = secrets.token_hex(16)
    markup = InlineKeyboardMarkup(
        [[_button(yes_label, f"ok:yes:{code}", GREEN), _button(no_label, f"ok:no:{code}", RED)]]
    )
    _confirms[code] = {
        "text": text,
        "markup": markup,
        "on_yes": on_yes,
        "actor": actor,
        "chat": chat_id(message),
        "command": command,
        "cancelled": cancelled_text,
        "working": working_text,
        "at": time.time(),
    }
    try:
        if getattr(message, "sudo_level", None) or not await _send_ephemeral(message, text, markup):
            results = await client.get_inline_bot_results(username, f"{CONFIRM_QUERY} {code}")
            if not results.results:
                raise RuntimeError("el asistente no devolvió la confirmación")
            await client.send_inline_bot_result(message.chat.id, results.query_id, results.results[0].id)
        await message.delete()
        return True
    except Exception as e:
        _confirms.pop(code, None)
        report(e, "confirmación con botones", notify=False)
        return False


async def _answer_confirm(inline_query):
    parts = inline_query.query.strip().split(maxsplit=1)
    entry = _confirms.get(parts[1]) if len(parts) == 2 else None
    if inline_query.from_user.id != _owner_id or not entry:
        await inline_query.answer([], cache_time=0)
        return
    result = None
    if HELP_RICH and _rich_ok:
        try:
            rich, below = _rich(entry["text"], entry["markup"])
            result = InlineQueryResultArticle(
                title="KitDev",
                id="confirm",
                input_message_content=InputRichMessageContent(rich),
                reply_markup=below,
            )
            await inline_query.answer([result], cache_time=0, is_personal=True)
            return
        except Exception as e:
            log.warning("La confirmación rica falló, se usa texto normal: %s", e)
    result = InlineQueryResultArticle(
        title="KitDev",
        id="confirm",
        input_message_content=InputTextMessageContent(entry["text"], parse_mode=enums.ParseMode.HTML),
        reply_markup=entry["markup"],
    )
    await inline_query.answer([result], cache_time=0, is_personal=True)


@safe("confirmación", reply="alert")
async def _on_confirm(client, callback_query):
    from kitdev.core.access import actor_id, chat_id, confirmation_status
    _, action, code = callback_query.data.split(":", 2)
    entry = _confirms.get(code)
    actor = actor_id(callback_query)
    entitled = actor == _owner_id or bool(entry and sudo.may_execute(actor, entry["command"]))
    status = confirmation_status(entry, actor, chat_id(callback_query.message), action, entitled, CONFIRM_TTL)
    if status != "ok":
        await callback_query.answer(t("confirm.expired" if status == "expired" else "help.not_yours"), show_alert=True)
        return
    _confirms.pop(code)
    log.info("confirmation audit: actor=%s command=%s action=%s", actor, entry["command"], action)
    await callback_query.answer()
    if action != "yes":
        await _edit_any(callback_query, entry["cancelled"], None)
        return
    await _edit_any(callback_query, entry["working"], None)

    async def update(text):
        try:
            await _edit_any(callback_query, text, None)
        except Exception as e:
            log.debug("No pude actualizar el progreso: %s", e)

    if actor != _owner_id and not sudo.may_execute(actor, entry["command"]):
        await _edit_any(callback_query, t("help.not_yours"), None)
        return
    try:
        result = await entry["on_yes"](update)
    except Exception as e:
        report(e, "acción confirmada", notify=False)
        result = t("confirm.error")
    await _edit_any(callback_query, result, None)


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

    rich = HELP_RICH and _rich_ok
    if action == "close":
        eph = _ephemeral_id(callback_query)
        if eph:  # el menú efímero simplemente desaparece
            await _bot.delete_ephemeral_message(callback_query.message.chat.id, callback_query.from_user.id, eph)
        else:
            await _edit_menu(callback_query, t("help.closed"), None, with_media=False)
    elif action == "home":
        await _edit_menu(callback_query, *_home())
    elif action == "list" and kind in ("plugin", "addon"):
        await _edit_menu(callback_query, *_list(kind, int(arg or 0)))
    elif action == "plug" and _valid(kind, arg):
        await _edit_menu(callback_query, *_detail(kind, arg))
    elif action == "send" and _valid(kind, arg):
        # Un mensaje rico no puede convertirse en archivo: el .py llega al chat del dueño con el asistente
        alert = await (_send_plugin_pm(kind, arg) if rich else _send_plugin(callback_query, kind, arg))
    elif action == "unsend" and _valid(kind, arg) and not rich:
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
        if await _send_ephemeral(message, *_home(), media=(kind, file_id)):
            await message.delete()
            return True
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
    if _bot is not None:
        return True
    token, username = await get_assistant(client)
    if not (token and username):
        return False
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
    bot.add_handler(CallbackQueryHandler(_on_confirm, filters.regex(r"^ok:")))
    bot.add_handler(CallbackQueryHandler(_on_whisper, filters.regex(r"^wh:")))
    register_welcome(bot, client, _owner_id, username)
    pmpermit.register(bot, client, _owner_id, username)
    stickerpacks.register(bot, client, _owner_id, username)
    updater.register(bot, client, _owner_id)
    try:
        await bot.start()
    except (Exception, asyncio.CancelledError) as e:
        # A partially started client must not be left connected when a
        # recovery attempt creates a replacement.
        try:
            if getattr(bot, "is_initialized", False):
                await bot.stop()
            elif getattr(bot, "is_connected", False):
                await bot.disconnect()
        except Exception as cleanup_error:
            report(cleanup_error, "limpieza del asistente", notify=False)
        if isinstance(e, asyncio.CancelledError):
            raise
        report(e, "iniciar el bot asistente", notify=False)
        return False
    _bot = bot
    log.info("Bot asistente en línea: @%s", username)
    return True


async def stop_bot():
    global _bot
    if _bot:
        try:
            await _bot.stop()
        except Exception as e:
            report(e, "detener el bot asistente", notify=False)
        _bot = None
