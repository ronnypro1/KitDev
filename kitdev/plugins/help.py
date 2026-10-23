# kitdev/plugins/help.py

import html

from kitdev.config import PREFIX
from kitdev.core.decorators import HELP, cmd
from kitdev.core.inline import send_help


@cmd("help", "Muestra el menú de ayuda con foto y botones")
async def help_cmd(client, message):
    if await send_help(client, message):
        return
    lines = [
        f"<code>{PREFIX}{name}</code> - {html.escape(desc)}"
        for name, desc in sorted(HELP.items())
    ]
    await message.edit_text("<b>Comandos de KitDev</b>\n\n" + "\n".join(lines))