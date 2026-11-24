# kitdev/core/autobackup.py

"""Copias automáticas de data/ al grupo de logs, y restauración al arrancar con el disco vacío.

- Cada CHECK_EVERY segundos se mira si los datos cambiaron (por tamaño y fecha de los archivos, sin leerlos).
  Si cambiaron y pasó el tiempo mínimo elegido en el panel, se envía una copia al grupo de logs.
  Otra copia se envía al cerrarse, aunque no haya pasado ese tiempo. Se conservan las últimas KEEP.
- Al arrancar, si no hay datos (por ejemplo en Heroku, donde el disco se borra al reiniciar) y LOG_CHAT_ID
  está fijado, se busca la última copia automática en ese grupo y se restaura antes de cargar nada.

Las copias llevan la marca MARKER en el texto y las envía tu propia cuenta: así se encuentran con la
búsqueda de Telegram y no se confunden con las de otra persona.
"""

import asyncio
import hashlib
import json
import logging
import os
import shutil
import tempfile
import time
from contextlib import aclosing
from pathlib import Path

from pyrogram import Client, enums
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from kitdev import __version__
from kitdev.config import API_HASH, API_ID, AUTO_RESTORE, LOG_CHAT_ID, SESSION_STRING
from kitdev.core import backup, settings, store
from kitdev.core.i18n import t
from kitdev.core.logs import get_log_chat

log = logging.getLogger("kitdev")

MARKER = "#kitdev_backup"
CHECK_EVERY = 300  # cada cuánto se mira si cambiaron los datos (segundos)
START_DELAY = 120  # espera tras arrancar, para no competir con el arranque
KEEP = 5  # copias automáticas que se conservan en el grupo
SHUTDOWN_TIMEOUT = 20  # Heroku da unos 30 s entre SIGTERM y el cierre forzado
INTERVALS = (30, 60, 360, 1440)  # minutos entre copias que se pueden elegir en el panel
INFO = backup.DATA / "autobackup.json"  # cuándo y con qué datos se envió la última copia
ANSWERED = object()  # el panel ya contestó al botón: que _on_settings no conteste otra vez

_task = None
_lock = asyncio.Lock()


def remote():
    """Con una base remota (MongoDB o PostgreSQL) los datos no están en data/: no hay nada que copiar ni restaurar."""
    return store.is_remote()


def enabled():
    return settings.get("autobackup") and not remote()


def minutes():
    return settings.get("autobackup_minutes")


def size_text(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def signature():
    """Huella de los datos que entrarían en la copia: nombre, tamaño y fecha de cada archivo (no su contenido)."""
    digest = hashlib.sha1()
    if backup.DATA.is_dir():
        for item in sorted(backup.DATA.rglob("*")):
            if not item.is_file() or item == INFO:
                continue
            rel = item.relative_to(backup.DATA)
            if rel.parts[0] in backup.SKIP_DIRS:
                continue
            if item.name.endswith(backup.SKIP_SUFFIXES) and not item.name.endswith("-wal"):
                continue  # el -wal sí: ahí están las últimas escrituras de la base
            stat = item.stat()
            digest.update(f"{rel.as_posix()}|{stat.st_size}|{stat.st_mtime_ns}\n".encode())
    return digest.hexdigest()


def last_info():
    try:
        data = json.loads(INFO.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_info(info):
    INFO.parent.mkdir(exist_ok=True)
    tmp = INFO.with_suffix(".tmp")
    tmp.write_text(json.dumps(info))
    os.replace(tmp, INFO)


def _mine(message):
    """¿Es una copia automática enviada por tu cuenta?"""
    sender = message.from_user
    return bool(message.document and sender and sender.is_self and MARKER in (message.caption or ""))


async def _prune(client, chat_id):
    """Borra las copias automáticas más viejas y deja las últimas KEEP."""
    try:
        found = [
            m
            async for m in client.search_messages(
                chat_id, query=MARKER, filter=enums.MessagesFilter.DOCUMENT, limit=KEEP * 4
            )
            if _mine(m)
        ]
        old = sorted(found, key=lambda m: m.id, reverse=True)[KEEP:]
        if old:
            await client.delete_messages(chat_id, [m.id for m in old])
    except Exception as e:
        log.debug("No se pudieron borrar copias antiguas: %s", e)


async def send(client, *, force=False, shutdown=False):
    """Envía una copia al grupo de logs si toca. Devuelve off, same, wait, empty, fail o sent.

    force: la manda aunque no haya cambios (botón «Enviar ahora»). shutdown: ignora el tiempo mínimo.
    """
    if remote() or not (force or enabled()):
        return "off"
    async with _lock:
        sig = await asyncio.to_thread(signature)
        info = last_info()
        if not force and sig == info.get("sig"):
            return "same"
        if not (force or shutdown) and time.time() - info.get("time", 0) < minutes() * 60:
            return "wait"
        path = None
        try:
            chat_id = await get_log_chat(client)
            path, files, size = await asyncio.to_thread(backup.create_backup)
            if not files:
                return "empty"
            caption = t("ab.caption", marker=MARKER, version=__version__, files=files, size=size_text(size))
            await client.send_document(chat_id, str(path), caption=caption)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning("No se pudo enviar la copia automática: %s", e)
            return "fail"
        finally:
            if path:
                path.unlink(missing_ok=True)
        _write_info({"time": time.time(), "sig": sig, "files": files, "size": size})
        log.info("Copia automática enviada al grupo de logs (%s archivos, %s)", files, size_text(size))
        await _prune(client, chat_id)
        return "sent"


async def _loop(client):
    await asyncio.sleep(START_DELAY)
    while True:
        try:
            await send(client)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning("Falló la copia automática: %s", e)
        await asyncio.sleep(CHECK_EVERY)


def start_auto(client):
    global _task
    if _task is None or _task.done():
        _task = asyncio.create_task(_loop(client))
    return _task


def stop_auto():
    if _task is not None and not _task.done():
        _task.cancel()


async def on_stop(client):
    """Última copia al cerrar (si hay cambios). Tiene tiempo limitado: Heroku cierra a los ~30 s."""
    if not enabled():
        return
    try:
        await asyncio.wait_for(send(client, shutdown=True), SHUTDOWN_TIMEOUT)
    except Exception as e:
        log.warning("No se pudo guardar la copia final: %r", e)


# ---------- restaurar al arrancar con el disco vacío ----------


def _fresh():
    """¿No hay datos? (disco nuevo o borrado) Si hay una restauración pendiente, tampoco se busca."""
    has_data = any((backup.DATA / name).exists() for name in ("kitdev.sqlite3", "state.json"))
    return not has_data and not backup.PENDING.exists()


async def _fetch(target):
    """Descarga la última copia automática válida del grupo de logs. Devuelve (ruta, mensaje) o None."""
    client = Client(
        "kitdev-restore",
        api_id=API_ID,
        api_hash=API_HASH,
        session_string=SESSION_STRING,
        in_memory=True,
        no_updates=True,
    )
    await client.start()
    try:
        try:
            await client.get_chat(LOG_CHAT_ID)
        except Exception:
            async for _ in client.get_dialogs(limit=100):  # la sesión no guarda caché de chats
                pass
        results = client.search_messages(LOG_CHAT_ID, query=MARKER, filter=enums.MessagesFilter.DOCUMENT, limit=20)
        async with aclosing(results) as found:  # de la más nueva a la más vieja; se cierra aunque salgamos antes
            async for message in found:
                if not _mine(message):
                    continue
                if (message.document.file_size or 0) > backup.MAX_UNPACKED:
                    continue
                path = await client.download_media(message, file_name=str(target))
                if not path:
                    continue
                try:
                    backup.inspect(path)
                except backup.BackupError:
                    Path(path).unlink(missing_ok=True)
                    continue
                return Path(path), message
    finally:
        await client.stop()
    return None


def restore_if_empty():
    """Si no hay datos y LOG_CHAT_ID está fijado, restaura la última copia automática. Devuelve True si lo hizo."""
    if remote() or not (AUTO_RESTORE and LOG_CHAT_ID and _fresh()):
        return False
    log.info("No hay datos: buscando la última copia automática en el grupo de logs...")
    target = Path(tempfile.gettempdir()) / f"kitdev-autorestore-{int(time.time())}.tar.gz"
    loop = asyncio.new_event_loop()  # bucle propio y sin dejarlo como actual: después arranca el de Kurigram
    try:
        found = loop.run_until_complete(_fetch(target))
    except Exception as e:
        log.warning("No se pudo buscar una copia automática: %s", e)
        return False
    finally:
        loop.close()
    if not found:
        log.info("No hay copias automáticas en el grupo de logs: se empieza de cero")
        return False
    path, message = found
    shutil.move(path, backup.PENDING)
    backup.apply_pending()
    log.info("Datos restaurados desde la copia automática del %s", message.date.strftime("%Y-%m-%d %H:%M"))
    return True


# ---------- panel del asistente: ajustes → 💾 Copias ----------


def _ago(timestamp):
    seconds = max(0, time.time() - timestamp)
    if seconds < 60:
        return t("ab.ago_now")
    if seconds < 3600:
        return t("ab.ago_min", n=int(seconds // 60))
    if seconds < 86400:
        return t("ab.ago_h", n=int(seconds // 3600))
    return t("ab.ago_d", n=int(seconds // 86400))


def screen(note=None):
    """(texto, teclado) del panel."""
    if remote():
        back = InlineKeyboardMarkup([[InlineKeyboardButton(t("back"), callback_data="set:home")]])
        return t("ab.remote"), back
    on = enabled()
    info = last_info()
    last = t("ab.last", ago=_ago(info["time"]), size=size_text(info.get("size", 0))) if info.get("time") else t("ab.last_none")
    interval = t(f"ab.int_{minutes()}") if minutes() in INTERVALS else f"{minutes()} min"
    text = t("ab.screen", state=t("ab.on" if on else "ab.off"), interval=interval, keep=KEEP, last=last)
    if note:
        text += f"\n\n{note}"
    style = enums.ButtonStyle
    markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    t("ab.btn_off" if on else "ab.btn_on"),
                    callback_data="set:bk:toggle",
                    style=style.DANGER if on else style.SUCCESS,
                )
            ],
            [
                InlineKeyboardButton(t("ab.btn_interval", interval=interval), callback_data="set:bk:cycle", style=style.PRIMARY),
                InlineKeyboardButton(t("ab.btn_now"), callback_data="set:bk:now", style=style.PRIMARY),
            ],
            [InlineKeyboardButton(t("back"), callback_data="set:home")],
        ]
    )
    return text, markup


async def handle(callback_query, action, *, userbot, edit):
    """Botones `set:bk[:acción]`. Devuelve el aviso corto, None o ANSWERED."""
    note = None
    if remote():
        action = None  # nada que cambiar: solo se muestra el aviso
    if action == "toggle":
        settings.put("autobackup", not enabled())
    elif action == "cycle":
        current = minutes()
        nxt = INTERVALS[(INTERVALS.index(current) + 1) % len(INTERVALS)] if current in INTERVALS else INTERVALS[0]
        settings.put("autobackup_minutes", nxt)
    elif action == "now":
        await callback_query.answer(t("ab.toast_sending"))  # subir el archivo puede tardar: se contesta ya
        result = await send(userbot, force=True)
        note = t({"sent": "ab.result_sent", "empty": "ab.result_empty"}.get(result, "ab.result_fail"))
        text, markup = screen(note)
        await edit(callback_query, text, markup)
        return ANSWERED
    text, markup = screen(note)
    await edit(callback_query, text, markup)
    return None
