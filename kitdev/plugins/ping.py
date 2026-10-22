# kitdev/plugins/ping.py

import time
from kitdev.core.decorators import cmd


@cmd("ping", "Muestra la latencia")
async def ping(client, message):
    start = time.perf_counter()
    await message.edit_text("Pong...")
    ms = (time.perf_counter() - start) * 1000
    await message.edit_text(f"Pong! `{ms:.0f} ms`")