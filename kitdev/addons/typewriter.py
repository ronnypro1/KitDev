# kitdev/addons/typewriter.py

"""Addon oficial de KitDev: .type

Escribe un texto como una máquina de escribir: edita tu mensaje y va agregando una letra cada
cierto tiempo. Uso: .type hola
La velocidad por defecto es de 3 segundos por letra; se cambia con .setdb type_delay 0.5
"""

import asyncio

from pyrogram.enums import ParseMode
from pyrogram.errors import FloodWait, MessageIdInvalid, MessageNotModified

from kitdev.config import PREFIX
from kitdev.core import db, settings
from kitdev.core.decorators import cmd

CURSOR = "▒"
DEFAULT_DELAY = 3.0  # segundos entre letra y letra
MIN_DELAY, MAX_DELAY = 0.5, 10.0  # por debajo de 0.5 s Telegram limita las ediciones
MAX_CHARS = 200

TEXTS = {
    "es": {
        "usage": f"Escribe el texto que quieres animar. Ejemplo: <code>{PREFIX}type hola</code>",
        "too_long": f"El texto es muy largo: máximo {MAX_CHARS} caracteres.",
    },
    "en": {
        "usage": f"Write the text you want to animate. Example: <code>{PREFIX}type hello</code>",
        "too_long": f"The text is too long: {MAX_CHARS} characters at most.",
    },
}


def _text(key):
    return TEXTS.get(settings.get("lang"), TEXTS["es"])[key]


def _delay():
    """Segundos entre letras: `.setdb type_delay 0.5` o 3 por defecto."""
    try:
        value = float(db.get_key("type_delay", DEFAULT_DELAY))
    except (TypeError, ValueError):
        return DEFAULT_DELAY
    return max(MIN_DELAY, min(MAX_DELAY, value))


async def _edit(message, text):
    """Edita el mensaje. Devuelve False si ya no se puede seguir (por ejemplo, lo borraste)."""
    for _ in range(2):
        try:
            await message.edit_text(text, parse_mode=ParseMode.DISABLED)
            return True
        except MessageNotModified:
            return True
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
        except MessageIdInvalid:
            return False
    return True


@cmd("type", "Escribe un texto letra por letra, como una máquina de escribir")
async def type_cmd(client, message):
    parts = (message.text or "").split(None, 1)
    text = parts[1].strip() if len(parts) > 1 else ""
    if not text:
        await message.edit_text(_text("usage"))
        return
    if len(text) > MAX_CHARS:
        await message.edit_text(_text("too_long"))
        return
    delay = _delay()
    for i in range(1, len(text) + 1):
        if not await _edit(message, text[:i] + CURSOR):
            return
        await asyncio.sleep(delay)
    await _edit(message, text)  # al final, sin el cursor
