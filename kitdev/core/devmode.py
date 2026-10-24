# kitdev/core/devmode.py

import functools
import hmac
import logging
import time

from kitdev.config import DEV_KEY, DEV_MODE, PREFIX

log = logging.getLogger("kitdev")

UNLOCK_SECONDS = 600
MAX_FAILS = 3
LOCKOUT_SECONDS = 300

_state = {"until": 0.0, "fails": 0, "blocked_until": 0.0}


def enabled():
    return DEV_MODE and bool(DEV_KEY)


def is_unlocked():
    
    return enabled() and time.time() < _state["until"]


def remaining():
    return max(0, int(_state["until"] - time.time()))


def blocked_seconds():
    return max(0, int(_state["blocked_until"] - time.time()))


def lock():
    _state["until"] = 0.0


def try_unlock(key):
    """Intenta activar el modo dev. Devuelve 'ok', 'wrong', 'blocked' o 'disabled'."""
    now = time.time()
    if not enabled():
        return "disabled"
    if now < _state["blocked_until"]:
        return "blocked"
    if hmac.compare_digest(key.encode(), DEV_KEY.encode()):
        _state.update(until=now + UNLOCK_SECONDS, fails=0)
        log.info("Modo dev activado por %d minutos", UNLOCK_SECONDS // 60)
        return "ok"
    _state["fails"] += 1
    log.warning(
        "Intento fallido de activar el modo dev (%d/%d)", _state["fails"], MAX_FAILS
    )
    if _state["fails"] >= MAX_FAILS:
        _state.update(blocked_until=now + LOCKOUT_SECONDS, fails=0)
        log.warning("Modo dev bloqueado %d minutos", LOCKOUT_SECONDS // 60)
        return "blocked"
    return "wrong"


def locked_text():
    if not DEV_MODE:
        return (
            "🔒 <b>Modo dev desactivado</b>\n"
            "Pon <code>DEV_MODE=true</code> en el <code>.env</code> y reinicia."
        )
    if not DEV_KEY:
        return (
            "🔒 <b>Falta la clave del modo dev</b>\n"
            "Define <code>DEV_KEY</code> en el <code>.env</code> y reinicia."
        )
    return (
        "🔒 <b>Modo dev bloqueado</b>\n"
        f"Actívalo con <code>{PREFIX}dev clave</code>"
    )


def dev_only(func):
    """Solo ejecuta el comando si el modo dev está activo."""

    @functools.wraps(func)
    async def wrapper(client, message):
        if not is_unlocked():
            await message.edit_text(locked_text())
            return
        await func(client, message)

    return wrapper