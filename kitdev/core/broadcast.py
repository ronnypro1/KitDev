# kitdev/core/broadcast.py

import asyncio
import logging
import time

from pyrogram.errors import RPCError

from kitdev.core import users
from kitdev.core.errors import report, retry_flood

log = logging.getLogger("kitdev")

DELAY = 0.05  # pausa entre mensajes, por debajo del límite de Telegram
UPDATE_EVERY = 5  # segundos entre cada actualización del progreso

# Errores que significan que el usuario ya no puede recibir mensajes
UNREACHABLE = {
    "USER_IS_BLOCKED",
    "INPUT_USER_DEACTIVATED",
    "USER_DEACTIVATED",
    "PEER_ID_INVALID",
}

_stop = False


def request_stop():
    global _stop
    _stop = True


async def _copy(bot, user_id, from_chat_id, message_id):
    await retry_flood(bot.copy_message, user_id, from_chat_id, message_id)


async def run(bot, from_chat_id, message_id, on_progress):
    """Copia un mensaje a todos los usuarios activos.

    Devuelve (enviados, bloqueados, fallidos, detenido).
    """
    global _stop
    _stop = False
    total = await users.count()
    sent = blocked = failed = 0
    last_update = time.time()

    async for user_id in users.iter_ids():
        if _stop:
            break
        try:
            await _copy(bot, user_id, from_chat_id, message_id)
            sent += 1
        except RPCError as e:
            if getattr(e, "ID", "") in UNREACHABLE:
                await users.mark_blocked(user_id)
                blocked += 1
            else:
                failed += 1
                if failed <= 3:
                    report(e, f"broadcast a {user_id}")
        except Exception as e:
            failed += 1
            if failed <= 3:
                report(e, f"broadcast a {user_id}")

        if time.time() - last_update >= UPDATE_EVERY:
            await on_progress(sent + blocked + failed, total, sent, blocked, failed)
            last_update = time.time()
        await asyncio.sleep(DELAY)

    return sent, blocked, failed, _stop