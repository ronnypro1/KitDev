# kitdev/core/client.py

from pyrogram import Client

from kitdev import __version__
from kitdev.config import API_HASH, API_ID, SESSION_STRING
from kitdev.core.logs import log, send_log


class KitClient(Client):
    async def start(self, *args, **kwargs):
        await super().start(*args, **kwargs)
        me = await self.get_me()
        log.info("KitDev v%s iniciado como %s", __version__, me.first_name)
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