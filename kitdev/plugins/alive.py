# kitdev/plugins/alive.py

import platform
import time

from pyrogram import __version__

from kitdev.core.decorators import cmd
from kitdev.core.emoji import e

START = time.time()


def fmt(seconds):
    d, r = divmod(int(seconds), 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    return f"{d}d {h}h {m}m {s}s"


@cmd("alive", "Muestra el estado del userbot")
async def alive(client, message):
    await message.edit_text(
        f"{e('alive')} <b>KitDev está vivo</b>\n\n"
        f"{e('uptime')} Uptime: <code>{fmt(time.time() - START)}</code>\n"
        f"{e('python')} Python: <code>{platform.python_version()}</code>\n"
        f"{e('kurigram')} Kurigram: <code>{__version__}</code>"
    )