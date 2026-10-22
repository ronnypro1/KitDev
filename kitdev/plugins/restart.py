# kitdev/plugins/restart.py

import os
import sys

from kitdev.core.decorators import cmd
from kitdev.core.logs import log


@cmd("restart", "Reinicia el userbot")
async def restart(client, message):
    await message.edit_text("Reiniciando...")
    log.info("Reiniciando por comando .restart")
    await client.stop(block=False)
    os.execv(sys.executable, [sys.executable, "-m", "kitdev"])