# kitdev/plugins/help.py

from kitdev.config import PREFIX
from kitdev.core.decorators import cmd, HELP


@cmd("help", "Lista los comandos disponibles")
async def help_cmd(client, message):
    lines = [f"`{PREFIX}{name}` - {desc}" for name, desc in sorted(HELP.items())]
    await message.edit_text("**Comandos de KitDev**\n\n" + "\n".join(lines))