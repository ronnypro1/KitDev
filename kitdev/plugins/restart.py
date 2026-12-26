# kitdev/plugins/restart.py

from kitdev.core.decorators import cmd
from kitdev.core.i18n import t
from kitdev.core.logs import log
from kitdev.core.runtime_lock import restart_image


@cmd("restart", "Reinicia el userbot")
async def restart(client, message):
    await message.edit_text(t("restart.restarting"))
    log.info("Reiniciando por comando .restart")
    await client.stop(block=False)
    restart_image()