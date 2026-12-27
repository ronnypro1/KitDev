# kitdev/core/assistant.py

import asyncio
import json
import logging
import random
import re
import secrets
import time
import urllib.error
import mimetypes
import urllib.parse
import urllib.request
from pathlib import Path

from kitdev.config import BOT_TOKEN
from kitdev.core import state
from kitdev.core.errors import report

log = logging.getLogger("kitdev")

BOT_NAME = "KitDev Assistant"
TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")
AVATARS_DIR = Path(__file__).resolve().parents[2] / "assets" / "avatars"
IMAGE_EXTS = {".png", ".jpg", ".jpeg"}

_cache = {}
_lookup_lock = asyncio.Lock()
_next_lookup = 0.0
_creation_failed = False


def _request(token, method, params):
    data = urllib.parse.urlencode(params).encode()
    url = f"https://api.telegram.org/bot{token}/{method}"
    with urllib.request.urlopen(url, data=data, timeout=5 if method == "getMe" else 15) as response:
        return json.load(response)


async def _api(token, method, **params):
    return await asyncio.to_thread(_request, token, method, params)


async def bot_send(token, chat_id, text, reply_markup=None, disable_web_page_preview=False):
    params = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if disable_web_page_preview:
        params["link_preview_options"] = json.dumps({"is_disabled": True})
    if reply_markup:
        params["reply_markup"] = json.dumps(reply_markup)
    return await _api(token, "sendMessage", **params)


async def bot_send_rich(token, chat_id, body):
    """Bot API 10.3: envío rico real, sin convertir la tabla en texto preformateado."""
    await _api(token, "sendRichMessage", chat_id=chat_id,
               rich_message=json.dumps({"html": body, "skip_entity_detection": True}))


async def ask(client, text=None, photo=None, timeout=20):
    """Envía un mensaje o una foto a BotFather y devuelve su siguiente respuesta."""
    last = [m async for m in client.get_chat_history("BotFather", limit=1)]
    last_id = last[0].id if last else 0
    if photo:
        await client.send_photo("BotFather", str(photo))
    else:
        await client.send_message("BotFather", text)
    for _ in range(timeout * 2):
        await asyncio.sleep(0.5)
        async for m in client.get_chat_history("BotFather", limit=1):
            if m.id > last_id and not m.outgoing:
                return m.text or ""
    raise TimeoutError("BotFather no respondió")


def pick_avatar():
    if not AVATARS_DIR.is_dir():
        return None
    images = [p for p in AVATARS_DIR.iterdir() if p.suffix.lower() in IMAGE_EXTS]
    return random.choice(images) if images else None


async def set_avatar(client, username, avatar=None):
    """Pone al bot una foto al azar de assets/avatars. Devuelve True si funcionó."""
    avatar = avatar or pick_avatar()
    if not avatar:
        log.info("No hay imágenes en assets/avatars, el bot queda sin foto")
        return False
    try:
        await ask(client, "/setuserpic")
        await ask(client, f"@{username}")
        reply = await ask(client, photo=avatar)
        if "success" not in reply.lower():
            raise RuntimeError(f"BotFather respondió: {reply[:150]}")
    except Exception as e:
        report(e, "foto del bot", notify=False)
        return False
    log.info("Foto del bot asistente: %s", avatar.name)
    return True


async def _create_bot(client):
    reply = await ask(client, "/newbot")
    if "name" not in reply.lower():
        raise RuntimeError(f"BotFather respondió: {reply[:150]}")
    await ask(client, BOT_NAME)
    for _ in range(5):
        username = f"kitdev_{secrets.token_hex(3)}_bot"
        reply = await ask(client, username)
        match = TOKEN_RE.search(reply)
        if match:
            return match.group(0), username
        if "taken" not in reply.lower():
            raise RuntimeError(f"BotFather respondió: {reply[:150]}")
    raise RuntimeError("No se encontró un username libre")


async def _lookup_username(token):
    """getMe is read-only: a transient failure is safe to retry once."""
    for attempt in range(2):
        try:
            return (await _api(token, "getMe"))["result"]["username"]
        except urllib.error.HTTPError as exc:
            if attempt or not 500 <= exc.code < 600:
                raise
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt:
                raise
        await asyncio.sleep(0.5)


async def get_assistant(client):
    """Cache successful lookups only; concurrent calls share one lookup."""
    global _next_lookup, _creation_failed
    if _cache.get("token") and _cache.get("username"):
        return _cache["token"], _cache["username"]
    async with _lookup_lock:
        if _cache.get("token") and _cache.get("username"):
            return _cache["token"], _cache["username"]
        if _creation_failed or time.monotonic() < _next_lookup:
            return None, None
        creating = False
        try:
            if BOT_TOKEN:
                token = BOT_TOKEN
                username = await _lookup_username(token)
            else:
                data = state.load()
                token = data.get("bot_token")
                username = data.get("bot_username")
                if not token:
                    creating = True
                    log.info("Creando el bot asistente con BotFather...")
                    token, username = await _create_bot(client)
                    data.update(bot_token=token, bot_username=username)
                    state.save(data)
                    creating = False
                    log.info("Bot asistente creado: @%s", username)
                    await set_avatar(client, username)
                elif not username:
                    username = await _lookup_username(token)
            if not (token and username):
                raise RuntimeError("El asistente no devolvió una identidad válida")
        except Exception as e:
            # BotFather creation is not idempotent. Never create another bot
            # automatically in this process after an uncertain creation.
            if creating:
                _creation_failed = True
            # Avoid hammering getMe when several notifications arrive together.
            _next_lookup = time.monotonic() + 2
            if isinstance(e, urllib.error.HTTPError):
                if e.code in (400, 401, 403):
                    _next_lookup = time.monotonic() + 60
                elif e.code == 429:
                    try:
                        delay = float(e.headers.get("Retry-After", 30))
                    except (ValueError, TypeError, AttributeError):
                        delay = 30
                    _next_lookup = time.monotonic() + max(30, delay)
            report(e, "bot asistente", notify=False)
            return None, None
        except asyncio.CancelledError:
            if creating:
                _creation_failed = True
            raise
        _cache.update(token=token, username=username)
        _next_lookup = 0.0
        return token, username


async def add_bot_to_chat(client, chat_id, username):
    try:
        await client.add_chat_members(chat_id, username)
        log.info("Bot asistente @%s añadido al grupo de logs", username)
    except Exception as e:
        report(e, "añadir el bot al grupo", notify=False)

async def enable_inline(client, username):
    """Activa el modo inline del bot con BotFather. Devuelve True si funcionó."""
    try:
        await ask(client, "/setinline")
        await ask(client, f"@{username}")
        reply = await ask(client, "help")
        if "success" not in reply.lower():
            raise RuntimeError(f"BotFather respondió: {reply[:150]}")
    except Exception as e:
        report(e, "modo inline", notify=False)
        return False
    return True


def _multipart_photo(token, chat_id, path):
    boundary = secrets.token_hex(16)
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    body = b"".join(
        [
            f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'.encode(),
            f'--{boundary}\r\nContent-Disposition: form-data; name="disable_notification"\r\n\r\ntrue\r\n'.encode(),
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; '
                f'filename="{path.name}"\r\nContent-Type: {mime}\r\n\r\n'
            ).encode(),
            path.read_bytes(),
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendPhoto",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


async def upload_photo(token, chat_id, path):
    """Sube una foto con el bot, devuelve su file_id y borra el mensaje."""
    result = (await asyncio.to_thread(_multipart_photo, token, chat_id, path))["result"]
    file_id = result["photo"][-1]["file_id"]
    try:
        await _api(token, "deleteMessage", chat_id=chat_id, message_id=result["message_id"])
    except Exception:
        pass
    return file_id

def _send_document_request(token, chat_id, filename, data, caption):
    boundary = secrets.token_hex(16)

    def field(name, value):
        return (
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
        ).encode()

    body = field("chat_id", chat_id)
    if caption:
        body += field("caption", caption)
        body += field("parse_mode", "HTML")
    body += (
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; '
        f'filename="{filename}"\r\nContent-Type: text/plain\r\n\r\n'
    ).encode()
    body += data + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendDocument",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def _send_file_request(token, method, field_name, mime, chat_id, filename, data, caption, reply_markup):
    boundary = secrets.token_hex(16)

    def field(name, value):
        return f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()

    body = field("chat_id", chat_id)
    if caption:
        body += field("caption", caption) + field("parse_mode", "HTML")
    if reply_markup:
        body += field("reply_markup", json.dumps(reply_markup))
    body += (
        f'--{boundary}\r\nContent-Disposition: form-data; name="{field_name}"; '
        f'filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n'
    ).encode()
    body += data + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


async def bot_send_photo(token, chat_id, filename, data, caption=None, reply_markup=None):
    return await asyncio.to_thread(
        _send_file_request, token, "sendPhoto", "photo", "image/png", chat_id, filename, data, caption, reply_markup
    )


def _rich_photo_payload(body, media):
    return {"html": body, "skip_entity_detection": True,
            "media": [{"id": "carbon", "media": {"type": "photo", "media": media}}]}


def _send_rich_photo_request(token, chat_id, data, body):
    """One multipart request: rich HTML, native buttons and an embedded PNG."""
    boundary = secrets.token_hex(16)

    def field(name, value):
        return f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()

    payload = field("chat_id", chat_id)
    payload += field("rich_message", json.dumps(_rich_photo_payload(body, "attach://carbon")))
    payload += (f'--{boundary}\r\nContent-Disposition: form-data; name="carbon"; '
                'filename="kitdev-update.png"\r\nContent-Type: image/png\r\n\r\n').encode()
    payload += data + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendRichMessage", data=payload,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


async def bot_send_rich_photo(token, chat_id, data, body):
    return await asyncio.to_thread(_send_rich_photo_request, token, chat_id, data, body)


async def bot_edit_rich_notice(token, chat_id, message_id, body, photo_id=None):
    """Edit the same rich message, reusing Telegram's existing photo file_id."""
    rich = (_rich_photo_payload(body, photo_id) if photo_id else
            {"html": body, "skip_entity_detection": True})
    return await _api(token, "editMessageText", chat_id=chat_id, message_id=message_id,
                      rich_message=json.dumps(rich))


async def bot_send_animation(token, chat_id, filename, data, caption=None, reply_markup=None):
    """GIF o MP4 sin sonido (Telegram lo muestra como animación en bucle)."""
    mime = "video/mp4" if filename.lower().endswith(".mp4") else "image/gif"
    return await asyncio.to_thread(
        _send_file_request, token, "sendAnimation", "animation", mime, chat_id, filename, data, caption, reply_markup
    )


async def bot_send_document(token, chat_id, filename, data, caption=None):
    return await asyncio.to_thread(_send_document_request, token, chat_id, filename, data, caption)

bot_api = _api

_MEDIA_METHODS = {"photo": "sendPhoto", "video": "sendVideo", "animation": "sendAnimation"}


def _upload_media_request(token, chat_id, kind, path):
    boundary = secrets.token_hex(16)
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    body = b"".join(
        [
            f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'.encode(),
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{kind}"; '
                f'filename="{path.name}"\r\nContent-Type: {mime}\r\n\r\n'
            ).encode(),
            path.read_bytes(),
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{_MEDIA_METHODS[kind]}",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)


async def upload_media(token, chat_id, kind, path):
    """Sube una foto, un video o un GIF con el bot, devuelve su file_id y borra el mensaje."""
    result = (await asyncio.to_thread(_upload_media_request, token, chat_id, kind, path))["result"]
    if kind == "photo":
        file_id = result["photo"][-1]["file_id"]
    else:
        # un GIF llega como "animation" (y a veces también como "document")
        file_id = (result.get(kind) or result.get("animation") or result["document"])["file_id"]
    try:
        await _api(token, "deleteMessage", chat_id=chat_id, message_id=result["message_id"])
    except Exception:
        pass
    return file_id

async def upload_document(token, chat_id, filename, data):
    """Sube un archivo con el bot, devuelve su file_id y borra el mensaje."""
    result = (
        await asyncio.to_thread(_send_document_request, token, chat_id, filename, data, None)
    )["result"]
    file_id = result["document"]["file_id"]
    try:
        await _api(token, "deleteMessage", chat_id=chat_id, message_id=result["message_id"])
    except Exception:
        pass
    return file_id