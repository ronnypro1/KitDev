# kitdev/core/assistant.py

import asyncio
import json
import logging
import random
import re
import secrets
import urllib.parse
import urllib.request
from pathlib import Path

from kitdev.config import BOT_TOKEN
from kitdev.core import state

log = logging.getLogger("kitdev")

BOT_NAME = "KitDev Assistant"
TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")
AVATARS_DIR = Path(__file__).resolve().parents[2] / "assets" / "avatars"
IMAGE_EXTS = {".png", ".jpg", ".jpeg"}

_cache = {}


def _request(token, method, params):
    data = urllib.parse.urlencode(params).encode()
    url = f"https://api.telegram.org/bot{token}/{method}"
    with urllib.request.urlopen(url, data=data, timeout=15) as response:
        return json.load(response)


async def _api(token, method, **params):
    return await asyncio.to_thread(_request, token, method, params)


async def bot_send(token, chat_id, text):
    await _api(token, "sendMessage", chat_id=chat_id, text=text, parse_mode="HTML")


async def _ask(client, text=None, photo=None, timeout=20):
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


def _pick_avatar():
    if not AVATARS_DIR.is_dir():
        return None
    images = [p for p in AVATARS_DIR.iterdir() if p.suffix.lower() in IMAGE_EXTS]
    return random.choice(images) if images else None


async def set_avatar(client, username):
    """Pone al bot una foto al azar de assets/avatars. Devuelve True si funcionó."""
    avatar = _pick_avatar()
    if not avatar:
        log.info("No hay imágenes en assets/avatars, el bot queda sin foto")
        return False
    try:
        await _ask(client, "/setuserpic")
        await _ask(client, f"@{username}")
        reply = await _ask(client, photo=avatar)
        if "success" not in reply.lower():
            raise RuntimeError(f"BotFather respondió: {reply[:150]}")
    except Exception as e:
        log.warning("No se pudo poner la foto del bot: %s", e)
        return False
    log.info("Foto del bot asistente: %s", avatar.name)
    return True


async def _create_bot(client):
    reply = await _ask(client, "/newbot")
    if "name" not in reply.lower():
        raise RuntimeError(f"BotFather respondió: {reply[:150]}")
    await _ask(client, BOT_NAME)
    for _ in range(5):
        username = f"kitdev_{secrets.token_hex(3)}_bot"
        reply = await _ask(client, username)
        match = TOKEN_RE.search(reply)
        if match:
            return match.group(0), username
        if "taken" not in reply.lower():
            raise RuntimeError(f"BotFather respondió: {reply[:150]}")
    raise RuntimeError("No se encontró un username libre")


async def get_assistant(client):
    """Devuelve (token, username) del bot asistente, o (None, None) si falla."""
    if _cache:
        return _cache["token"], _cache["username"]
    try:
        if BOT_TOKEN:
            token = BOT_TOKEN
            username = (await _api(token, "getMe"))["result"]["username"]
        else:
            data = state.load()
            token = data.get("bot_token")
            username = data.get("bot_username")
            if not token:
                log.info("Creando el bot asistente con BotFather...")
                token, username = await _create_bot(client)
                data.update(bot_token=token, bot_username=username)
                state.save(data)
                log.info("Bot asistente creado: @%s", username)
                await set_avatar(client, username)
    except Exception as e:
        log.warning("No se pudo preparar el bot asistente: %s", e)
        _cache.update(token=None, username=None)
        return None, None
    _cache.update(token=token, username=username)
    return token, username


async def add_bot_to_chat(client, chat_id, username):
    try:
        await client.add_chat_members(chat_id, username)
        log.info("Bot asistente @%s añadido al grupo de logs", username)
    except Exception as e:
        log.warning("No se pudo añadir el bot al grupo: %s", e)