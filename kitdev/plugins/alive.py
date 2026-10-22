# kitdev/plugins/alive.py

import platform
import time

from pyrogram import __version__
from kitdev.core.decorators import cmd

START = time.time()


def fmt(seconds):
    d, r = divmod(int(seconds), 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    return f"{d}d {h}h {m}m {s}s"


@cmd("alive", "Muestra el estado del userbot")
async def alive(client, message):
    await message.edit_text(
        "**KitDev está vivo**\n\n"
        f"Uptime: `{fmt(time.time() - START)}`\n"
        f"Python: `{platform.python_version()}`\n"
        f"Kurigram: `{__version__}`"
    )