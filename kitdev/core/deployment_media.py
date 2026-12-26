"""Persistent, bot-scoped Telegram file IDs for the deployment animation and photo."""
import asyncio
import hashlib
import json
import logging
import os
import tempfile
import threading
from pathlib import Path
from urllib.error import HTTPError

log = logging.getLogger("kitdev")
CACHE_PATH = Path("data/cache/deployment-file-ids.json")
MAX_ENTRIES = 16
_lock = threading.Lock()


def _key(token, kind, data):
    # A file_id belongs to the bot that uploaded it. Never store the token itself.
    bot_id, sep, _ = token.partition(":")
    if not sep or not bot_id.isdecimal() or kind not in ("animation", "photo"):
        return None
    return f"{bot_id}:{kind}:{hashlib.sha256(data).hexdigest()}"


def _read():
    try:
        result = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        return {k: v for k, v in result.items() if isinstance(v, str) and v} if isinstance(result, dict) else {}
    except (OSError, ValueError):
        return {}


def _get(key):
    with _lock:
        return _read().get(key)


def _set(key, file_id):
    with _lock:
        entries = _read()
        entries.pop(key, None)
        if file_id:
            entries[key] = file_id
        path = None
        try:
            CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=CACHE_PATH.parent, delete=False) as temp:
                path = Path(temp.name)
                json.dump(dict(list(entries.items())[-MAX_ENTRIES:]), temp)
            os.replace(path, CACHE_PATH)
        except OSError:
            log.debug("No se pudo guardar la caché del aviso de despliegue")
        finally:
            if path:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass


def _response_file_id(response, kind):
    try:
        message = response["result"]
        media = message[kind]
        return media[-1]["file_id"] if kind == "photo" else media["file_id"]
    except (KeyError, IndexError, TypeError):
        return None


async def send_cached(token, kind, data, send_id, upload):
    """Use a known ID or upload once, always with the current caption/buttons.

    Only a definite HTTP 400 rejection invalidates an ID. Uncertain sends are
    propagated without retrying, so a timeout cannot cause a duplicate upload.
    """
    key = _key(token, kind, data)
    if not key:
        return await upload()
    file_id = await asyncio.to_thread(_get, key)
    if file_id:
        try:
            result = await send_id(file_id)
        except HTTPError as exc:
            if exc.code != 400:
                raise
            await asyncio.to_thread(_set, key, None)
            log.info("Telegram rechazó el file_id del despliegue; se subirá de nuevo")
        else:
            log.info("Aviso de despliegue: %s reutilizada por file_id", kind)
            return result
    result = await upload()
    file_id = _response_file_id(result, kind)
    if file_id:
        await asyncio.to_thread(_set, key, file_id)
        log.info("Aviso de despliegue: file_id de %s guardado", kind)
    return result
