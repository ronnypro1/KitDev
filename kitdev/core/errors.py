# kitdev/core/errors.py

"""Manejo central de errores de KitDev.

El resto del código llama a estas funciones en vez de repetir bloques try/except:

- explain(error): texto claro en español (para consola y logs).
- explain_user(error): el mismo texto, en el idioma elegido (para lo que ves en tus chats).
- report(error, donde): registra el error y manda un reporte al grupo de logs si es inesperado.
- safe(donde, reply): decorador para comandos y botones.
- safe_call(donde, algo): ejecuta algo sin que su fallo detenga el resto.
- retry_flood(funcion, ...): reintenta una vez si Telegram pide esperar.
"""

import asyncio
import functools
import html
import json
import logging
import platform
import re
import time
import traceback
import urllib.error

import pyrogram
from pyrogram.errors import FloodWait, RPCError

from kitdev import __version__, config
from kitdev.core.i18n import lookup, t

log = logging.getLogger("kitdev")

SESSION_HINT = "Genera una nueva con: python3 gen_session.py"
NOTIFY_EVERY = 60  # segundos mínimos entre reportes del mismo error
NOTIFY_EXPECTED = False  # True: también reporta los errores de Telegram y de red
MAX_INLINE = 3500  # si el reporte es más largo, se envía como archivo .txt

KNOWN = {
    "API_ID_INVALID": "API_ID o API_HASH incorrectos: no corresponden a una app de my.telegram.org",
    "AUTH_KEY_UNREGISTERED": f"La SESSION_STRING ya no es válida (se cerró o se copió mal). {SESSION_HINT}",
    "AUTH_KEY_INVALID": f"La SESSION_STRING no es válida. {SESSION_HINT}",
    "SESSION_REVOKED": f"La sesión se cerró desde Telegram. {SESSION_HINT}",
    "SESSION_EXPIRED": f"La sesión expiró. {SESSION_HINT}",
    "AUTH_KEY_DUPLICATED": f"La misma sesión se usa en dos lugares a la vez. Usa una sesión por instalación. {SESSION_HINT}",
    "USER_DEACTIVATED": "La cuenta de Telegram está desactivada",
    "USER_DEACTIVATED_BAN": "Telegram baneó esta cuenta",
    "MESSAGE_NOT_MODIFIED": "El mensaje ya tenía ese contenido",
    "MESSAGE_ID_INVALID": "El mensaje ya no existe",
    "CHAT_WRITE_FORBIDDEN": "No tengo permiso para escribir en ese chat",
    "USER_IS_BLOCKED": "El usuario bloqueó al bot",
    "PEER_ID_INVALID": "Telegram no reconoce ese chat o usuario",
    "CHANNEL_INVALID": "Ese grupo o canal ya no existe o no es accesible",
    "BOT_RESPONSE_TIMEOUT": "El bot no respondió a tiempo",
}

HTTP_KNOWN = (
    ("bot was blocked by the user", "El usuario bloqueó al bot"),
    ("user is deactivated", "La cuenta del usuario está eliminada"),
    ("chat not found", "Chat no encontrado, o el bot no está en él"),
    ("not a member", "El bot no es miembro de ese chat"),
    ("message to forward not found", "El mensaje a reenviar ya no existe"),
    ("message to copy not found", "El mensaje a copiar ya no existe"),
    ("message is too long", "El mensaje es demasiado largo"),
    ("can't parse entities", "El formato del mensaje no es válido"),
)


def _http_info(error):
    """Respuesta JSON de la API de bots. Solo se puede leer una vez, así que se guarda en el error."""
    if not hasattr(error, "_kit_info"):
        try:
            error._kit_info = json.loads(error.read())
        except Exception:
            error._kit_info = {}
    return error._kit_info


def _retry_after(error):
    """Segundos que pide esperar Telegram (Kurigram o API de bots), o None."""
    if isinstance(error, FloodWait):
        return getattr(error, "value", 5)
    if isinstance(error, urllib.error.HTTPError) and error.code == 429:
        return (_http_info(error).get("parameters") or {}).get("retry_after", 5)
    return None

TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")
LONG_RE = re.compile(r"[A-Za-z0-9_=-]{150,}")

_notifier = None
_last_notice = {}
_suppressed = {}
_tasks = set()


# ---------- texto ----------


def _explain(error, tr):
    """Texto claro para cualquier error. tr(clave, texto_en_español, **datos) elige el idioma."""
    if isinstance(error, FloodWait):
        seconds = getattr(error, "value", "?")
        return tr("err.flood", f"Telegram pide esperar {seconds} segundos", seconds=seconds)
    if isinstance(error, urllib.error.HTTPError):
        info = _http_info(error)
        retry = (info.get("parameters") or {}).get("retry_after")
        if retry:
            return tr("err.flood", f"Telegram pide esperar {retry} segundos", seconds=retry)
        description = info.get("description", "")
        for index, (fragment, text) in enumerate(HTTP_KNOWN):
            if fragment in description.lower():
                return tr(f"err.http.{index}", text)
        detail = description or error.reason
        return tr("err.http_generic", f"API de bots ({error.code}): {detail}", code=error.code, detail=detail)
    code = getattr(error, "ID", "")
    if code in KNOWN:
        return tr(f"err.{code}", KNOWN[code])
    if isinstance(error, (OSError, asyncio.TimeoutError)):
        kind = type(error).__name__
        return tr("err.connection", f"Problema de conexión ({kind})", kind=kind)
    if code:
        return f"{code}: {error}"
    return f"{type(error).__name__}: {error}"


def explain(error):
    """Texto claro en español (consola y logs)."""
    return _explain(error, lambda key, spanish, **data: spanish)


def explain_user(error):
    """Texto claro en el idioma elegido en el asistente (lo que ves en tus chats)."""
    return _explain(error, lambda key, spanish, **data: lookup(key, spanish, **data))


def _is_translated(error):
    return (
        getattr(error, "ID", "") in KNOWN
        or isinstance(error, (FloodWait, OSError, asyncio.TimeoutError))
    )


def _redact(text):
    """Tapa secretos conocidos y cadenas que parecen tokens o sesiones."""
    for name in ("API_HASH", "SESSION_STRING", "BOT_TOKEN", "DEV_KEY"):
        secret = getattr(config, name, "")
        if secret and len(secret) >= 6:
            text = text.replace(secret, "***")
    text = TOKEN_RE.sub("***", text)
    return LONG_RE.sub("***", text)


# ---------- origen del error ----------


def _origin(update):
    """Dónde ocurrió: chat, usuario y qué se escribió o pulsó (sin argumentos)."""
    origin = {}
    try:
        callback = getattr(update, "data", None)
        message = getattr(update, "message", None) if callback is not None else update
        chat = getattr(message, "chat", None)
        user = getattr(update, "from_user", None)
        if chat is not None:
            origin["chat_id"] = chat.id
            origin["chat"] = (
                getattr(chat, "title", None) or getattr(chat, "first_name", None) or "privado"
            )
            origin["chat_type"] = str(getattr(chat, "type", "")).split(".")[-1].lower()
        if user is not None:
            origin["user_id"] = user.id
        if callback is not None:
            data = callback.decode() if isinstance(callback, bytes) else str(callback)
            origin["action"] = f"botón {data}"
        elif getattr(update, "text", None):
            # Solo el comando: los argumentos pueden contener claves o datos privados
            origin["action"] = update.text.split()[0][:60]
    except Exception:
        pass
    return origin


# ---------- reporte ----------


def _build_report(where, error, origin, repeats):
    """Devuelve (texto_html, documento). El documento es (nombre, bytes) o None."""
    origin = origin or {}
    raw = _redact(f"{type(error).__name__}: {error}")
    trace = _redact("".join(traceback.format_exception(type(error), error, error.__traceback__)))

    pairs = []  # (etiqueta, valor_plano, valor_html)

    def add(label, value, code=True):
        value = str(value)
        shown = f"<code>{html.escape(value)}</code>" if code else html.escape(value)
        pairs.append((label, value, shown))

    add("Dónde", where[:80])
    add("Error", raw[:300])
    if _is_translated(error):
        add("Significa", explain(error)[:200], code=False)
    if "chat_id" in origin:
        name = origin["chat"][:60]
        plain = f"{name} ({origin['chat_id']}, {origin['chat_type']})"
        shown = (
            f"{html.escape(name)} (<code>{origin['chat_id']}</code>, "
            f"{html.escape(origin['chat_type'])})"
        )
        pairs.append(("Chat", plain, shown))
    if "user_id" in origin:
        add("Usuario", origin["user_id"])
    if "action" in origin:
        add("Acción", origin["action"][:100])
    add("Hora", time.strftime("%Y-%m-%d %H:%M:%S"), code=False)
    add(
        "Versión",
        f"KitDev {__version__} · Kurigram {pyrogram.__version__} · Python {platform.python_version()}",
        code=False,
    )
    if repeats:
        add("Repeticiones", f"{repeats} desde el último reporte", code=False)

    header = "⚠️ <b>Reporte de error</b>\n\n" + "\n".join(
        f"<b>{label}:</b> {shown}" for label, _, shown in pairs
    )
    full = f"{header}\n\n<pre>{html.escape(trace)}</pre>"
    if len(full) <= MAX_INLINE:
        return full, None

    caption = f"{header}\n\n📎 Traceback completo en el archivo."
    if len(caption) > 1000:
        caption = (
            "⚠️ <b>Reporte de error</b>\n"
            f"<code>{html.escape(where[:80])}</code>\n\n"
            "📎 Detalles y traceback en el archivo."
        )
    plain = "REPORTE DE ERROR\n\n" + "\n".join(f"{label}: {value}" for label, value, _ in pairs)
    filename = f"error-{time.strftime('%Y%m%d-%H%M%S')}.txt"
    return caption, (filename, f"{plain}\n\n{trace}".encode("utf-8"))


def set_notifier(func):
    """Registra la función async func(texto_html, documento) que envía el reporte al grupo de logs."""
    global _notifier
    _notifier = func


async def _send_notice(text, document):
    try:
        await _notifier(text, document)
    except Exception:
        pass


def _notify(where, error, origin):
    if _notifier is None:
        return
    key = (where, type(error).__name__)
    now = time.time()
    if now - _last_notice.get(key, 0) < NOTIFY_EVERY:
        _suppressed[key] = _suppressed.get(key, 0) + 1
        return
    repeats = _suppressed.pop(key, 0)
    _last_notice[key] = now
    try:
        text, document = _build_report(where, error, origin, repeats)
        task = asyncio.get_running_loop().create_task(_send_notice(text, document))
    except Exception:
        return
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def report(error, where, notify=None, origin=None):
    """Registra un error. Los inesperados (bugs) muestran el traceback y se reportan al grupo de logs."""
    expected = isinstance(error, (RPCError, OSError, asyncio.TimeoutError))
    if expected:
        log.warning("%s: %s", where, explain(error))
    else:
        log.error("%s: %s", where, explain(error), exc_info=error)
    if notify is None:
        notify = (not expected) or NOTIFY_EXPECTED
    if notify:
        _notify(where, error, origin)


# ---------- decoradores y ayudas ----------


async def _tell_user(update, where, error, mode):
    meaning = explain_user(error)
    text = html.escape(meaning[:300])
    title = html.escape(where)
    try:
        if mode == "alert":
            await update.answer(f"⚠️ {where}: {meaning}"[:190], show_alert=True)
        elif mode == "reply":
            await update.reply_text(t("err.title", where=title, text=text))
        else:
            await update.edit_text(t("err.title", where=title, text=text))
    except Exception:
        pass


def safe(where, reply="edit"):
    """Protege un manejador (comando o botón).

    reply: "edit" edita tu mensaje, "reply" responde, "alert" muestra un aviso, None solo registra.
    """

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(client, update, *args, **kwargs):
            try:
                return await func(client, update, *args, **kwargs)
            except Exception as e:
                if getattr(e, "ID", "") == "MESSAGE_NOT_MODIFIED":
                    return None
                report(e, where, origin=_origin(update))
                await _tell_user(update, where, e, reply)
                return None

        return wrapper

    return decorator


async def safe_call(where, awaitable, default=None, notify=None):
    """Ejecuta algo sin que su fallo detenga el resto. Devuelve `default` si falla."""
    try:
        return await awaitable
    except Exception as e:
        report(e, where, notify)
        return default


async def retry_flood(func, *args, tries=2, **kwargs):
    """Llama a `func`; si Telegram pide esperar (Kurigram o API de bots), espera y reintenta."""
    for attempt in range(tries):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            wait = _retry_after(e)
            if wait is None or attempt == tries - 1:
                raise
            await asyncio.sleep(wait + 1)