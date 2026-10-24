# kitdev/core/client.py

import unicodedata

from pyrogram import Client

from kitdev import __version__
from kitdev.config import API_HASH, API_ID, SESSION_STRING
from kitdev.core.logs import log, send_log
from kitdev.core.emoji import set_premium

# Caracteres que parecen espacios pero no se ven (relleno de Hangul, braille vacío)
INVISIBLE = {"\u3164", "\u115f", "\u1160", "\uffa0", "\u2800"}


def _visible(text):
    chars = (
        c
        for c in (text or "")
        if c not in INVISIBLE and unicodedata.category(c) != "Cf"
    )
    return "".join(chars).strip()


def _describe(me):
    raw = " ".join(filter(None, [me.first_name, me.last_name]))
    name = _visible(raw)
    if not name:
        name = f"nombre invisible {ascii(raw)}" if raw else "sin nombre"
    username = f"@{me.username}" if me.username else "sin username"
    return f"{name} ({username}, id {me.id})"


class KitClient(Client):
    async def start(self, *args, **kwargs):
        await super().start(*args, **kwargs)
        me = await self.get_me()
        log.info("KitDev v%s iniciado como %s", __version__, _describe(me))
        set_premium(me.is_premium)
        log.info(
            "Emojis premium: %s",
            "activados" if me.is_premium else "desactivados (la cuenta no tiene Premium)",
        )
        await send_log(self, f"✅ **KitDev v{__version__} iniciado**")
        from kitdev.core.inline import start_bot

        await start_bot(self)
        return self

    async def stop(self, *args, **kwargs):
        from kitdev.core.inline import stop_bot

        log.info("Deteniendo KitDev...")
        await send_log(self, "🛑 **KitDev detenido**")
        await stop_bot()
        return await super().stop(*args, **kwargs)


app = KitClient(
    "kitdev",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
    in_memory=True,
)